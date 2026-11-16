"""Offline: the playbook notes, their rules, the index and hybrid retrieval (HashEmbedder only)."""

import shutil
from dataclasses import dataclass

import pytest

from scoutiq import config
from scoutiq.llm import db, playbook
from scoutiq.llm.embedder import FASTEMBED_MODEL, HashEmbedder, get_embedder
from scoutiq.llm.playbook import DISCLAIMER, Note, PlaybookError

REAL_PLAYBOOK = config.PLAYBOOK_DIR


@dataclass
class F:
    """Just enough of a finding for retrieval."""
    id: str
    title: str = "Attacks down the left"
    implication: str = "Double up on your right side."


class CountingEmbedder(HashEmbedder):
    def __init__(self, name="hash-32"):
        self.name = name
        self.passage_calls = self.query_calls = 0

    def embed_passages(self, texts):
        self.passage_calls += 1
        return super().embed_passages(texts)

    def embed_query(self, text):
        self.query_calls += 1
        return super().embed_query(text)


def body(words: int) -> str:
    return " ".join(["press"] * (words - len(DISCLAIMER.split()))) + " " + DISCLAIMER


def note(note_id="P01", text=None, applies_to=("F01",)) -> Note:
    return Note(note_id, "A title", tuple(applies_to), body(80) if text is None else text, "sha")


@pytest.fixture
def own_playbook(tmp_path, monkeypatch):
    """A copy of the real notes that a test may edit."""
    target = tmp_path / "playbook"
    shutil.copytree(REAL_PLAYBOOK, target)
    monkeypatch.setattr(config, "PLAYBOOK_DIR", target)
    return target


# --- the notes ------------------------------------------------------------------------------------


def test_the_eighteen_notes_load_and_pass_lint():
    notes = playbook.load()
    assert [n.id for n in notes] == [f"P{i:02d}" for i in range(1, 19)]
    assert playbook.lint(notes) == []
    assert all(n.body.endswith(DISCLAIMER) and DISCLAIMER not in n.advice for n in notes)
    p08 = playbook.get("P08")
    assert (p08.title, p08.applies_to, p08.rowid) == ("Protecting the flank they overload", ("F07",), 8)
    assert playbook.get("P99") is None
    # every finding the engine can produce has advice attached
    assert {i for n in notes for i in n.applies_to} == playbook.FINDING_IDS


def test_lint_rejects_what_the_rules_forbid():
    assert playbook.lint([note()]) == []
    assert "digit" in playbook.lint([note(text=body(79).replace("press", "5-3-2", 1))])[0]
    assert playbook.lint([note(), note()]) == ["P01: duplicate id"]
    assert "30 words" in playbook.lint([note(text=body(30))])[0]
    assert "F99" in playbook.lint([note(applies_to=("F01", "F99"))])[0]
    assert "must end with" in playbook.lint([note(text=" ".join(["press"] * 80))])[0]
    assert "must look like P01" in playbook.lint([note("N1")])[0]
    assert playbook.lint([note(applies_to=())]) == []  # an untagged note is allowed: vectors find it


def test_a_broken_note_stops_retrieval_with_the_reason(own_playbook):
    (own_playbook / "P01.md").write_text("---\nid: P01\ntitle: Short\napplies_to: [F01]\n---\nToo short.\n",
                                         encoding="utf-8")
    with pytest.raises(PlaybookError, match="P01: the body has 2 words"):
        playbook.retrieve([F("F07")])
    with pytest.raises(PlaybookError, match="no frontmatter"):
        playbook.parse("no frontmatter here")


# --- retrieval ------------------------------------------------------------------------------------


def test_tagged_notes_come_first_and_need_no_vectors():
    embedder = CountingEmbedder()
    notes = playbook.retrieve([F("F07"), F("F04")], embedder=embedder)
    assert [n.id for n in notes] == ["P08", "P09", "P05", "P06"]
    assert (embedder.query_calls, embedder.passage_calls) == (0, 0)
    assert db.connect().execute("SELECT count(*) FROM playbook_note").fetchone()[0] == 0  # no index built


def test_tag_order_follows_the_findings_and_stops_at_k():
    assert [n.id for n in playbook.retrieve([F("F04"), F("F07")])] == ["P05", "P06", "P08", "P09"]
    assert [n.id for n in playbook.retrieve([F("F07"), F("F04")], k=3)] == ["P08", "P09", "P05"]
    # P04 answers both F16 and F06; it is placed by the earlier of the two
    assert [n.id for n in playbook.retrieve([F("F06"), F("F16")])][:3] == ["P04", "P05", "P03"]


def test_no_findings_no_notes():
    embedder = CountingEmbedder()
    assert playbook.retrieve([], embedder=embedder) == []
    assert embedder.query_calls == 0


def test_vectors_fill_the_remaining_places(monkeypatch):
    monkeypatch.setattr(playbook, "MAX_DISTANCE", 2.0)  # any distance is near enough for this test
    embedder = CountingEmbedder()
    notes = playbook.retrieve([F("F19", "Threat runs through one player", "Limit their touches.")],
                              embedder=embedder)
    assert notes[0].id == "P18" and len(notes) == 4 and len({n.id for n in notes}) == 4
    assert (embedder.passage_calls, embedder.query_calls) == (1, 1)  # indexed on first use
    playbook.retrieve([F("F19")], embedder=embedder)
    assert embedder.passage_calls == 1  # the index is reused


def test_distant_notes_are_not_offered(monkeypatch):
    monkeypatch.setattr(playbook, "MAX_DISTANCE", -1.0)
    assert [n.id for n in playbook.retrieve([F("F19")])] == ["P18"]


def test_a_failing_embedder_leaves_the_tagged_notes(caplog):
    class Broken(HashEmbedder):
        def embed_passages(self, texts):
            raise OSError("no internet for the first download")

    assert [n.id for n in playbook.retrieve([F("F19")], embedder=Broken())] == ["P18"]
    assert "tagged notes only" in caplog.text


# --- index ----------------------------------------------------------------------------------------


def test_index_reports_and_stores_everything():
    result = playbook.index()
    assert result == {"notes": 18, "embedder": "hash-32", "dim": 32, "backend": "sqlite-vec"}
    conn = db.connect()
    assert dict(conn.execute("SELECT key, value FROM playbook_meta")) == {
        "embed_model": "hash-32", "embed_dim": "32", "backend": "sqlite-vec"}
    assert conn.execute("SELECT count(*) FROM playbook_note").fetchone()[0] == 18
    assert conn.execute("SELECT count(*) FROM playbook_vec").fetchone()[0] == 18
    # a note's own text is its own nearest neighbour
    p07 = playbook.get("P07")
    query = HashEmbedder().embed_query(playbook._passage(p07))
    rowid, distance = playbook._nearest(query, 3)[0]
    assert rowid == 7 and distance == pytest.approx(0.0, abs=1e-6)


def test_a_different_embedder_triggers_a_reindex(monkeypatch):
    monkeypatch.setattr(playbook, "MAX_DISTANCE", 2.0)
    first, second = CountingEmbedder(), CountingEmbedder("hash-32-b")
    playbook.retrieve([F("F19")], embedder=first)
    playbook.retrieve([F("F19")], embedder=second)
    assert (first.passage_calls, second.passage_calls) == (1, 1)
    meta = dict(db.connect().execute("SELECT key, value FROM playbook_meta"))
    assert meta["embed_model"] == "hash-32-b"


def test_an_edited_note_triggers_a_reindex(own_playbook, monkeypatch):
    monkeypatch.setattr(playbook, "MAX_DISTANCE", 2.0)
    embedder = CountingEmbedder()
    playbook.retrieve([F("F19")], embedder=embedder)
    path = own_playbook / "P02.md"
    path.write_text(path.read_text(encoding="utf-8").replace("skip it", "go over it"), encoding="utf-8")
    playbook.retrieve([F("F19")], embedder=embedder)
    assert embedder.passage_calls == 2


def test_without_extension_loading_vectors_are_ranked_in_python(monkeypatch):
    with monkeypatch.context() as patched:
        patched.setattr(db, "has_vec", lambda: False)
        assert playbook.index()["backend"] == "python"
        query = HashEmbedder().embed_query(playbook._passage(playbook.get("P07")))
        nearest = playbook._nearest(query, 3)
        assert nearest[0][0] == 7 and nearest[0][1] == pytest.approx(0.0, abs=1e-6) and len(nearest) == 3
    # back on a Python that can load the extension, the plain table is replaced
    assert playbook.index_is_current(HashEmbedder(), playbook.load()) is False
    assert playbook.index()["backend"] == "sqlite-vec"


def test_the_default_embedder_is_created_lazily():
    from scoutiq.llm import embedder

    embedder.use(None)
    real = get_embedder()
    assert (real.name, real.dim, real._model) == (FASTEMBED_MODEL, 384, None)  # nothing downloaded
