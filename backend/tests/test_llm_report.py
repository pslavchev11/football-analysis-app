"""Offline: the grounded report on a hand-built profile and a scripted model."""

import pytest

from scoutiq.findings.engine import evaluate
from scoutiq.findings.report import NOTHING, build_report
from scoutiq.llm import client as llm_client
from scoutiq.llm import db, prompts, report
from scoutiq.llm.client import FakeClient, LLMBusy, LLMError

from .test_findings import make_profile

TEAM_WORDS = {"Testers", "Rivals"}


def inputs(matches=7, **profile_args):
    """F01 (how they play), F07 (where they hurt you), F11 (where to hurt them)."""
    profile_args.setdefault("z", {"ppda": -2.0, "npxga_p90": 1.2})
    profile_args.setdefault("values", {"entries_left_pct": 46.0, "entries_right_pct": 34.0})
    profile = make_profile(matches=matches, **profile_args)
    return report.build_inputs(1, profile, evaluate(profile), TEAM_WORDS)


def answer(text, finding_id, notes=()):
    return {"lines": [{"text": text, "finding_ids": [finding_id], "note_ids": list(notes)}]}


PLAY = answer("Expect pressure on your build-up, so keep a longer outlet ready.", "F01", ["P01"])
HURT_YOU = answer("Testers send 46% of their entries down the left; double up on your right side.", "F07")
HURT_THEM = answer("Commit numbers forward, because they allow good chances.", "F11", [""])
BAD = answer("Testers hold 60% of the ball and press all over the pitch.", "F01")


def run(inp, client, **kwargs):
    events = list(report.generate(inp, client, **kwargs))
    assert [name for name, _ in events] == ["section"] * 4 + ["done"]
    return {e["section"]: e for name, e in events if name == "section"}, events[-1][1]


def rule_based_lines(inp, key):
    section = next(s for s in inp.baseline["sections"] if s["key"] == key)
    return [{**line, "note_ids": []} for line in section["lines"]]


def test_the_fixture_has_one_finding_per_section():
    inp = inputs()
    assert sorted((f.id, f.section) for f in inp.findings) == [
        ("F01", "how_they_play"), ("F07", "where_they_hurt_you"), ("F11", "where_to_hurt_them")]
    assert [n.id for n in inp.notes] == ["P01", "P02", "P13", "P08"]  # in the order of the findings


def test_valid_first_answers_use_the_model_wording():
    inp, client = inputs(), FakeClient([PLAY, HURT_YOU, HURT_THEM])
    sections, done = run(inp, client)
    assert list(sections) == ["how_they_play", "where_they_hurt_you", "where_to_hurt_them", "caveats"]
    play = sections["how_they_play"]
    assert (play["source"], play["attempts"], play["reason"]) == ("model", 1, None)
    assert play["lines"] == [{"text": PLAY["lines"][0]["text"], "finding_ids": ["F01"], "note_ids": ["P01"]}]
    assert sections["where_to_hurt_them"]["lines"][0]["note_ids"] == []  # the "" placeholder is dropped
    assert (done["model"], done["cached"]) == ("fake-model", False)
    assert done["notes"][0] == {"id": "P01", "title": "Playing through a high press"}
    assert len(client.calls) == 3


def test_the_prompt_carries_the_findings_the_notes_and_the_section_limits():
    inp, client = inputs(), FakeClient([PLAY, HURT_YOU, HURT_THEM])
    run(inp, client)
    system, user = (m["content"] for m in client.calls[1]["messages"])
    assert system == prompts.REPORT_SYSTEM and system.rstrip().endswith('"note_ids": ["P08"]}]}')
    assert user.startswith("OPPONENT: Testers. SAMPLE: 7 matches. CONFIDENCE: medium.\n\nFINDINGS\nF01 | ")
    assert "F07 | attack | notable | Attacks down the left | 46% of their final-third entries" in user
    assert "P08 | Protecting the flank they overload | When an opponent" in user
    assert "General coaching guidance" not in user  # the disclaimer is for people, not for the prompt
    assert user.endswith("SECTION: Where they hurt you.\n"
                         "Write 1 to 4 lines. You may cite only these findings: F07.")
    # the shared part is identical across calls, so the server's prompt cache can reuse it
    first = client.calls[0]["messages"][1]["content"]
    assert first.split("\n\nSECTION:")[0] == user.split("\n\nSECTION:")[0]
    ids = client.calls[1]["schema"]["properties"]["lines"]["items"]["properties"]
    assert ids["finding_ids"]["items"]["enum"] == ["F07"]
    assert ids["note_ids"]["items"]["enum"] == ["P01", "P02", "P08", "P13"]


def test_a_rejected_answer_is_retried_with_the_reasons():
    inp, client = inputs(), FakeClient([BAD, PLAY, HURT_YOU, HURT_THEM])
    sections, _ = run(inp, client)
    assert (sections["how_they_play"]["source"], sections["how_they_play"]["attempts"]) == ("model", 2)
    retry = client.calls[1]["messages"]
    assert [m["role"] for m in retry] == ["system", "user", "assistant", "user"]
    assert retry[3]["content"] == ("Your previous answer was rejected: line 1 uses the number 60, which "
                                   "is not in finding F01. Rewrite the whole answer.")
    assert '"text": "Testers hold 60% of the ball' in retry[2]["content"]


def test_two_rejections_fall_back_to_the_rule_based_text():
    inp, client = inputs(), FakeClient([BAD, BAD, HURT_YOU, HURT_THEM])
    sections, _ = run(inp, client)
    play = sections["how_they_play"]
    assert (play["source"], play["attempts"], play["reason_code"]) == ("rule_based", 2, "rejected")
    assert play["lines"] == rule_based_lines(inp, "how_they_play")
    assert sections["where_they_hurt_you"]["source"] == "model"  # the others keep the model's wording


def test_a_malformed_answer_is_rejected_not_crashed_on():
    client = FakeClient([{"lines": "nope"}, {"lines": [{"text": 5}]}, HURT_YOU, HURT_THEM])
    sections, _ = run(inputs(), client)
    assert sections["how_they_play"]["reason_code"] == "rejected"
    assert "does not have the required shape" in client.calls[1]["messages"][3]["content"]


def test_a_server_error_loses_one_section_only():
    inp, client = inputs(), FakeClient([LLMError("timeout"), HURT_YOU, HURT_THEM])
    sections, done = run(inp, client)
    play = sections["how_they_play"]
    assert (play["source"], play["attempts"], play["reason_code"]) == ("rule_based", 1, "llm_error")
    assert sections["where_they_hurt_you"]["source"] == sections["where_to_hurt_them"]["source"] == "model"
    assert len(client.calls) == 3  # no retry after a server error
    assert report.stored(done["cache_key"]) is None  # try that section again next time


@pytest.mark.parametrize(("state", "code"), [("down", "down"), ("loading", "loading")])
def test_without_a_ready_model_everything_is_rule_based(state, code):
    inp, client = inputs(), FakeClient([PLAY], state=state)
    sections, done = run(inp, client)
    assert client.calls == []
    assert [s["reason_code"] for s in sections.values()] == [code, code, code, "caveats"]
    assert all(s["source"] == "rule_based" and s["reason"] for s in sections.values())
    assert sections["where_they_hurt_you"]["lines"] == rule_based_lines(inp, "where_they_hurt_you")
    assert done["model"] is None


def test_zero_findings_never_calls_the_model():
    inp, client = inputs(z={}, values={}), FakeClient([PLAY])
    assert inp.findings == [] and inp.notes == []
    sections, _ = run(inp, client)
    assert client.calls == []
    assert sections["how_they_play"]["lines"] == [{"text": NOTHING, "finding_ids": [], "note_ids": []}]
    assert sections["how_they_play"]["reason_code"] == "no_findings"


def test_a_section_without_findings_is_not_sent():
    inp, client = inputs(z={"ppda": -2.0}, values={}), FakeClient([PLAY])
    sections, _ = run(inp, client)
    assert len(client.calls) == 1
    assert sections["where_they_hurt_you"]["reason_code"] == "empty_section"
    assert sections["where_they_hurt_you"]["lines"][0]["text"] == NOTHING


def test_the_second_request_is_served_from_the_cache():
    inp, client = inputs(), FakeClient([PLAY, HURT_YOU, HURT_THEM])
    first, done = run(inp, client)
    again, done_again = run(inp, client)
    assert len(client.calls) == 3 and again == first
    assert done_again["cached"] is True and done_again["cache_key"] == done["cache_key"]
    assert done_again["notes"] == done["notes"]

    client.responses = [PLAY, HURT_YOU, HURT_THEM]
    _, refreshed = run(inp, client, refresh=True)
    assert len(client.calls) == 6 and refreshed["cached"] is False


def test_the_cache_key_follows_sample_model_prompt_and_playbook(monkeypatch):
    inp = inputs()
    key = report.cache_key(inp, "model-a")
    assert key == report.cache_key(inputs(), "model-a")
    assert key != report.cache_key(inp, "model-b")
    assert key != report.cache_key(inputs(matches=3), "model-a")  # "Last 3" is another report
    edited = inputs()
    edited.notes = [edited.notes[0].__class__(n.id, n.title, n.applies_to, n.body, "other sha")
                    for n in edited.notes]
    assert key != report.cache_key(edited, "model-a")
    monkeypatch.setattr(prompts, "PROMPT_VERSION", "next")
    assert key != report.cache_key(inp, "model-a")


def test_caveats_never_reach_the_model():
    inp, client = inputs(matches=3), FakeClient([PLAY, HURT_YOU, HURT_THEM])
    sections, _ = run(inp, client)
    assert sections["caveats"]["source"] == "rule_based"
    assert sections["caveats"]["lines"] == rule_based_lines(inp, "caveats")
    assert sections["caveats"] == {**sections["caveats"], "attempts": 0, "reason_code": "caveats"}
    sent = " ".join(m["content"] for call in client.calls for m in call["messages"])
    assert "minutes of play" not in sent and "one unusual game" not in sent
    assert "CONFIDENCE: low." in sent  # the model is told, so that it does not strengthen claims


def test_every_attempt_is_logged():
    inp, client = inputs(), FakeClient([BAD, PLAY, LLMError("timeout"), HURT_THEM])
    _, done = run(inp, client)
    rows = db.connect().execute(
        "SELECT kind, cache_key, section, attempt, output, errors FROM llm_log ORDER BY id").fetchall()
    assert [(r[2], r[3]) for r in rows] == [("how_they_play", 1), ("how_they_play", 2),
                                            ("where_they_hurt_you", 1), ("where_to_hurt_them", 1)]
    assert all(r[0] == "report" and r[1] == done["cache_key"] for r in rows)
    assert rows[0][5] == "line 1: number:60" and "60%" in rows[0][4]
    assert rows[1][5] == "" and rows[2][5] == "llm_error: timeout"


def test_a_closed_tab_stops_the_report_between_sections():
    inp, client = inputs(), FakeClient([PLAY, HURT_YOU, HURT_THEM])
    gone = []
    events = []
    for event in report.generate(inp, client, stopped=lambda: bool(gone)):
        events.append(event)
        gone.append(True)  # the browser goes away after the first section
    assert len(events) == 1 and len(client.calls) == 1
    assert report.stored(report.cache_key(inp, "fake-model")) is None
    with llm_client.slot():  # and the slot is free again
        pass


def test_a_second_report_is_refused_while_one_is_running(monkeypatch):
    monkeypatch.setattr(llm_client, "BUSY_AFTER", 0.05)
    inp = inputs()
    running = report.generate(inp, FakeClient([PLAY, HURT_YOU, HURT_THEM]))
    next(running)  # holds the slot between sections
    with pytest.raises(LLMBusy):
        next(report.generate(inputs(matches=3), FakeClient([PLAY])))
    running.close()
    assert next(report.generate(inputs(matches=3), FakeClient([PLAY, HURT_YOU, HURT_THEM])))


def test_the_rule_based_report_is_untouched():
    inp = inputs()
    assert inp.baseline == build_report(inp.profile, inp.findings)
