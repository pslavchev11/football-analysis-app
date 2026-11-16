"""The playbook: short coaching notes the model may cite next to the findings.

Notes are Markdown files in ``backend/playbook`` and the files are the source of truth. They are
general advice, never data about the opponent, and every note says so in its last sentence.

Retrieval is a hybrid. Tags (``applies_to``) come first and need neither the index nor the
embedder; with the curated notes they do nearly all the work. Vector search only fills the
remaining places, and starts to matter when coaches add notes of their own without tags.
"""

import hashlib
import logging
import math
import re
import struct
from dataclasses import dataclass

from .. import config
from ..findings.rules import ABSOLUTE_RULES, Z_RULES
from . import db
from .embedder import Embedder, get_embedder

log = logging.getLogger(__name__)

DISCLAIMER = "General coaching guidance, not derived from this opponent's data."
FINDING_IDS = frozenset(r.id for r in Z_RULES) | frozenset(ABSOLUTE_RULES)
MIN_WORDS, MAX_WORDS = 60, 160
# Cosine distance above which a note is not close enough to offer. Measured with bge-small on the
# shipped notes: the notes that answer a finding sit at 0.33 to 0.38, unrelated ones from 0.42 up.
MAX_DISTANCE = 0.4
QUERY_FINDINGS = 6

_NOTE_ID = re.compile(r"P\d{2}")
_FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.DOTALL)


class PlaybookError(Exception):
    """The notes on disk break the playbook rules; the message lists every problem."""


@dataclass(frozen=True)
class Note:
    id: str
    title: str
    applies_to: tuple[str, ...]
    body: str
    sha: str

    @property
    def rowid(self) -> int:
        return int(self.id[1:])  # P07 -> 7

    @property
    def advice(self) -> str:
        """The body without the closing disclaimer, for the prompt."""
        return self.body.removesuffix(DISCLAIMER).strip()

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "applies_to": list(self.applies_to), "body": self.body}


def parse(text: str, source: str = "note") -> Note:
    match = _FRONTMATTER.match(text.replace("\r\n", "\n"))
    if not match:
        raise PlaybookError(f"{source}: no frontmatter block")
    fields = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    applies_to = tuple(i.strip() for i in fields.get("applies_to", "").strip("[]").split(",") if i.strip())
    body = " ".join(match.group(2).split())
    return Note(fields.get("id", ""), fields.get("title", ""), applies_to, body,
                hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest())


def load() -> list[Note]:
    """Every note on disk, by ID. Read on each call: the folder is small and may be edited."""
    paths = sorted(config.PLAYBOOK_DIR.glob("*.md"))
    return sorted((parse(p.read_text(encoding="utf-8"), p.name) for p in paths), key=lambda n: n.id)


def lint(notes: list[Note]) -> list[str]:
    """Every rule a note breaks. No digits in the body keeps the number check simple: any number
    in a model's line must then come from a finding."""
    problems, seen = [], set()
    for n in notes:
        label = n.id or "(no id)"
        if not _NOTE_ID.fullmatch(n.id):
            problems.append(f"{label}: the id must look like P01")
        if n.id in seen:
            problems.append(f"{label}: duplicate id")
        seen.add(n.id)
        if not n.title:
            problems.append(f"{label}: no title")
        words = len(n.body.split())
        if not MIN_WORDS <= words <= MAX_WORDS:
            problems.append(f"{label}: the body has {words} words; it needs {MIN_WORDS} to {MAX_WORDS}")
        if re.search(r"\d", n.body):
            problems.append(f"{label}: the body contains a digit (write \"back five\", not \"5-3-2\")")
        if not n.body.endswith(DISCLAIMER):
            problems.append(f"{label}: the body must end with \"{DISCLAIMER}\"")
        unknown = [i for i in n.applies_to if i not in FINDING_IDS]
        if unknown:
            problems.append(f"{label}: applies_to lists unknown finding IDs: {', '.join(unknown)}")
    return problems


def checked() -> list[Note]:
    notes = load()
    problems = lint(notes)
    if problems:
        raise PlaybookError("; ".join(problems))
    return notes


def get(note_id: str) -> Note | None:
    return next((n for n in load() if n.id == note_id), None)


# --- index ----------------------------------------------------------------------------------------


def _pack(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)  # the same little-endian float32 layout sqlite-vec uses


def _unpack(blob: bytes) -> tuple[float, ...]:
    return struct.unpack(f"{len(blob) // 4}f", blob)


def _backend() -> str:
    return "sqlite-vec" if db.has_vec() else "python"


def _passage(note: Note) -> str:
    return f"{note.title}. {note.advice}"


def index(embedder: Embedder | None = None) -> dict:
    """Rebuild the vector index from the files: lint, store the notes, embed every one.

    The vector table is dropped and recreated because its dimension belongs to the embedder;
    vectors of different models are not comparable, so nothing is ever kept across a change.
    """
    embedder = embedder or get_embedder()
    notes = checked()
    vectors = embedder.embed_passages([_passage(n) for n in notes])
    conn, backend = db.connect(), _backend()
    conn.execute("BEGIN")
    try:
        conn.execute("DELETE FROM playbook_note")
        conn.executemany("INSERT INTO playbook_note VALUES (?, ?, ?, ?, ?)",
                         [(n.id, n.title, ",".join(n.applies_to), n.body, n.sha) for n in notes])
        conn.execute("DROP TABLE IF EXISTS playbook_vec")
        if backend == "sqlite-vec":
            conn.execute(f"CREATE VIRTUAL TABLE playbook_vec USING vec0(note_rowid INTEGER PRIMARY KEY, "
                         f"embedding float[{int(embedder.dim)}] distance_metric=cosine)")
        else:
            conn.execute("CREATE TABLE playbook_vec (note_rowid INTEGER PRIMARY KEY, embedding BLOB)")
        conn.executemany("INSERT INTO playbook_vec (note_rowid, embedding) VALUES (?, ?)",
                         [(n.rowid, _pack(v)) for n, v in zip(notes, vectors, strict=True)])
        conn.executemany("INSERT OR REPLACE INTO playbook_meta VALUES (?, ?)",
                         [("embed_model", embedder.name), ("embed_dim", str(embedder.dim)),
                          ("backend", backend)])
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return {"notes": len(notes), "embedder": embedder.name, "dim": embedder.dim, "backend": backend}


def index_is_current(embedder: Embedder, notes: list[Note]) -> bool:
    conn = db.connect()
    meta = dict(conn.execute("SELECT key, value FROM playbook_meta").fetchall())
    expected = {"embed_model": embedder.name, "embed_dim": str(embedder.dim), "backend": _backend()}
    if any(meta.get(k) != v for k, v in expected.items()):
        return False
    stored = set(conn.execute("SELECT note_id, sha FROM playbook_note").fetchall())
    return stored == {(n.id, n.sha) for n in notes}


def _nearest(query: list[float], limit: int) -> list[tuple[int, float]]:
    """``(note_rowid, cosine distance)``, nearest first."""
    conn = db.connect()
    if db.has_vec():
        return conn.execute(
            "SELECT note_rowid, distance FROM playbook_vec WHERE embedding MATCH ? AND k = ? "
            "ORDER BY distance", (_pack(query), limit)).fetchall()
    q_norm = math.sqrt(sum(v * v for v in query)) or 1.0
    scored = []
    for rowid, blob in conn.execute("SELECT note_rowid, embedding FROM playbook_vec"):
        vec = _unpack(blob)
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        scored.append((rowid, 1.0 - sum(a * b for a, b in zip(query, vec, strict=True)) / (q_norm * norm)))
    return sorted(scored, key=lambda pair: (pair[1], pair[0]))[:limit]


# --- retrieval ------------------------------------------------------------------------------------


def retrieve(findings: list, k: int = 4, embedder: Embedder | None = None) -> list[Note]:
    """Up to ``k`` notes for a sorted list of findings: tagged notes first, in the order of the
    findings they answer; then the nearest untagged ones, if they are near enough."""
    if not findings:
        return []
    notes = checked()
    position = {f.id: i for i, f in reversed(list(enumerate(findings)))}  # first position wins
    tagged = [(min(position[i] for i in n.applies_to if i in position), n.id, n)
              for n in notes if any(i in position for i in n.applies_to)]
    chosen = [n for _, _, n in sorted(tagged, key=lambda t: t[:2])][:k]
    if len(chosen) < k and len(chosen) < len(notes):
        try:
            chosen += _vector_fill(findings, notes, chosen, k - len(chosen), embedder or get_embedder())
        except PlaybookError:
            raise
        except Exception as exc:  # no internet for the first download, a broken model cache, ...
            log.warning("Playbook vector search is unavailable (%s); using tagged notes only", exc)
    return chosen


def _vector_fill(findings: list, notes: list[Note], chosen: list[Note], room: int,
                 embedder: Embedder) -> list[Note]:
    if not index_is_current(embedder, notes):
        index(embedder)
    query = "; ".join(f"{f.title}. {f.implication}" for f in findings[:QUERY_FINDINGS])
    by_rowid = {n.rowid: n for n in notes}
    taken = {n.id for n in chosen}
    fill = []
    for rowid, distance in _nearest(embedder.embed_query(query), room + len(chosen)):
        note = by_rowid.get(rowid)
        if note is None or note.id in taken or distance > MAX_DISTANCE:
            continue
        fill.append(note)
        if len(fill) == room:
            break
    return fill


if __name__ == "__main__":  # make playbook-index
    try:
        _result = index()
    except PlaybookError as exc:
        raise SystemExit(f"The playbook has problems: {exc}") from None
    print(f"Indexed {_result['notes']} notes with {_result['embedder']} "
          f"(dimension {_result['dim']}, {_result['backend']}).")
