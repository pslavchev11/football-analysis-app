"""The model endpoints: offline on the synthetic match, then on real Euro 2024 with a scripted model."""

import asyncio
import json
import time

import pytest
from starlette.requests import Request

from scoutiq.analytics.scope import team_scope
from scoutiq.api.routers import llm as llm_router
from scoutiq.api.routers.teams import Sample
from scoutiq.llm import client as llm_client
from scoutiq.llm import db
from scoutiq.llm.client import FakeClient

MINI_Q = "competition_id=999&season_id=1"
EURO_Q = "competition_id=55&season_id=282"
ANALYTICAL = ["how_they_play", "where_they_hurt_you", "where_to_hurt_them"]
PLAIN = "Expect this in every phase of the match and prepare the players for it."


def sse(text: str) -> list[tuple[str, dict]]:
    """``[(event, data)]`` from a stream body; comments (keep-alives) are returned as ``("", {})``."""
    out = []
    for block in text.strip().split("\n\n"):
        if block.startswith(":"):
            out.append(("", {}))
            continue
        event, data = block.split("\n", 1)
        out.append((event.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return out


def grounded(client, team_id, query, extra=""):
    r = client.get(f"/api/teams/{team_id}/report/grounded?{query}{extra}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    return sse(r.text)


class Scripted(FakeClient):
    """Answers every section with one plain, number-free line citing the first allowed finding."""

    def __init__(self, delay=0.0, **kwargs):
        super().__init__(**kwargs)
        self.delay = delay

    def complete_json(self, messages, schema, max_tokens=400):
        self.calls.append({"messages": messages, "schema": schema})
        time.sleep(self.delay)
        ids = schema["properties"]["lines"]["items"]["properties"]["finding_ids"]["items"]["enum"]
        return {"lines": [{"text": PLAIN, "finding_ids": ids[:1], "note_ids": []}]}


# --- synthetic data (offline) -------------------------------------------------------------------


def test_status_with_the_model_down(client):
    assert client.get("/api/llm/status").json() == {
        "state": "down", "model": None, "local": True, "playbook_notes": 18, "embedder": "hash-32"}
    llm_client.use(FakeClient(state="loading"))
    assert client.get("/api/llm/status").json()["state"] == "loading"
    llm_client.use(FakeClient(local=False))
    assert client.get("/api/llm/status").json() | {"embedder": ""} == {
        "state": "ready", "model": "fake-model", "local": False, "playbook_notes": 18, "embedder": ""}


def test_grounded_report_with_the_model_down_is_the_rule_based_report(mini_ingested, client):
    events = grounded(client, 9001, MINI_Q)
    assert [name for name, _ in events] == ["section"] * 4 + ["done"]
    sections = [e for name, e in events if name == "section"]
    assert [s["section"] for s in sections] == [*ANALYTICAL, "caveats"]
    assert all(s["source"] == "rule_based" and s["reason"] for s in sections)
    assert [s["reason_code"] for s in sections] == ["down", "down", "down", "caveats"]
    plain = client.get(f"/api/teams/9001/report?{MINI_Q}").json()
    for mine, theirs in zip(sections, plain["sections"], strict=True):
        assert mine["title"] == theirs["title"]
        assert [(line["text"], line["finding_ids"]) for line in mine["lines"]] == [
            (line["text"], line["finding_ids"]) for line in theirs["lines"]]
    assert events[-1][1]["model"] is None and events[-1][1]["cached"] is False


def test_grounded_report_errors(mini_ingested, client):
    assert client.get(f"/api/teams/1/report/grounded?{MINI_Q}").status_code == 404
    assert client.get("/api/teams/9001/report/grounded").status_code == 422
    assert client.get(f"/api/teams/9002/report/grounded?{MINI_Q}&venue=home").status_code == 404


def test_playbook_note(client):
    note = client.get("/api/playbook/P08").json()
    assert set(note) == {"id", "title", "applies_to", "body"}
    assert (note["id"], note["applies_to"]) == ("P08", ["F07"])
    assert note["body"].endswith("General coaching guidance, not derived from this opponent's data.")
    r = client.get("/api/playbook/P99")
    assert r.status_code == 404 and "P99" in r.json()["detail"]


def test_feedback_is_stored(client):
    body = {"cache_key": "abc", "section": "where_they_hurt_you", "line_index": 1, "rating": -1,
            "comment": "  Wrong side.  "}
    assert client.post("/api/llm/feedback", json=body).json() == {"ok": True}
    assert client.post("/api/llm/feedback", json={**body, "rating": 1, "comment": None}).status_code == 200
    rows = db.connect().execute(
        "SELECT cache_key, section, line_index, rating, comment FROM llm_feedback ORDER BY id").fetchall()
    assert rows == [("abc", "where_they_hurt_you", 1, -1, "Wrong side."),
                    ("abc", "where_they_hurt_you", 1, 1, None)]
    for bad in ({"rating": 0}, {"section": "nope"}, {"line_index": -1}, {"cache_key": ""},
                {"comment": "x" * 501}):
        assert client.post("/api/llm/feedback", json={**body, **bad}).status_code == 422, bad


def test_ask_errors(mini_ingested, client):
    body = {"question": "How do they play?", "competition_id": 999, "season_id": 1}
    r = client.post("/api/teams/9001/ask", json=body)
    assert r.status_code == 503 and r.json()["detail"] == "The model is not running."
    assert client.post("/api/teams/1/ask", json=body).status_code == 404
    for bad in ({"question": ""}, {"question": "x" * 301}, {"venue": "neutral"}, {"max_period": 5}):
        assert client.post("/api/teams/9001/ask", json={**body, **bad}).status_code == 422, bad
    assert client.post("/api/teams/9001/ask", json={**body, "question": "   "}).status_code == 422

    llm_client.use(FakeClient([llm_client.LLMError("timeout")]))
    assert client.post("/api/teams/9001/ask", json=body).status_code == 502


def test_ask_on_the_synthetic_match(mini_ingested, client):
    llm_client.use(FakeClient([
        {"intent": "formations", "metric_key": "", "category": "", "other_team": ""},
        {"lines": [{"text": "They started the one match in the same shape.", "fact_ids": ["Q01"]}]}]))
    r = client.post("/api/teams/9001/ask", json={
        "question": "What shape do they play?", "competition_id": 999, "season_id": 1, "last_n": 1})
    assert r.status_code == 200
    result = r.json()
    assert set(result) == {"intent", "lines", "facts", "source"}
    assert (result["intent"], result["source"]) == ("formations", "model")
    assert result["facts"] and all(set(f) == {"id", "text"} for f in result["facts"])

    llm_client.use(FakeClient([{"intent": "unsupported", "metric_key": "", "category": "",
                                "other_team": ""}]))
    r = client.post("/api/teams/9001/ask", json={
        "question": "What is the weather in Berlin?", "competition_id": 999, "season_id": 1})
    assert r.json()["intent"] == "unsupported" and r.json()["lines"][0]["text"].startswith("I can answer")


def test_ask_is_refused_while_the_model_is_busy(mini_ingested, client, monkeypatch):
    monkeypatch.setattr(llm_client, "BUSY_AFTER", 0.05)
    llm_client.use(FakeClient([{"intent": "overview"}]))
    with llm_client.slot():
        r = client.post("/api/teams/9001/ask", json={
            "question": "How do they play?", "competition_id": 999, "season_id": 1})
    assert r.status_code == 409 and r.json()["detail"] == "The model is busy with another report."


# --- real Euro 2024 data with a scripted model --------------------------------------------------


@pytest.mark.data
def test_euro_grounded_report_streams_model_sections_then_serves_the_cache(euro, client):
    model = Scripted()
    llm_client.use(model)
    events = grounded(client, 772, EURO_Q)
    assert [name for name, _ in events] == ["section"] * 4 + ["done"]
    sections = {e["section"]: e for name, e in events if name == "section"}
    findings = {f["id"]: f for f in client.get(f"/api/teams/772/findings?{EURO_Q}").json()}
    with_findings = {f["section"] for f in findings.values()}
    assert len(with_findings) >= 2
    for key in ANALYTICAL:
        section = sections[key]
        if key not in with_findings:  # Spain give little away: nothing to rephrase, no call made
            assert section["reason_code"] == "empty_section"
            continue
        assert (section["source"], section["attempts"]) == ("model", 1), key
        assert section["lines"][0]["text"] == PLAIN
        assert findings[section["lines"][0]["finding_ids"][0]]["section"] == key
    assert sections["caveats"]["source"] == "rule_based"
    done = events[-1][1]
    assert done["model"] == "fake-model" and done["cached"] is False and len(done["cache_key"]) == 64
    assert {n["id"] for n in done["notes"]} and len(done["notes"]) <= 4
    per_report = len(with_findings)
    assert len(model.calls) == per_report
    prompt = model.calls[0]["messages"][1]["content"]
    assert "OPPONENT: Spain. SAMPLE: 7 matches. CONFIDENCE: medium." in prompt

    again = grounded(client, 772, EURO_Q)
    assert len(model.calls) == per_report and again[-1][1]["cached"] is True
    assert [e for name, e in again if name == "section"] == list(sections.values())

    last3 = grounded(client, 772, EURO_Q, "&last_n=3")  # another sample is another report
    assert last3[-1][1]["cached"] is False and last3[-1][1]["cache_key"] != done["cache_key"]
    assert "CONFIDENCE: low." in model.calls[-1]["messages"][1]["content"]

    calls = len(model.calls)
    grounded(client, 772, EURO_Q, "&refresh=1")
    assert len(model.calls) == calls + per_report


@pytest.mark.data
def test_euro_grounded_report_says_busy_as_an_event(euro, client, monkeypatch):
    monkeypatch.setattr(llm_client, "BUSY_AFTER", 0.05)
    llm_client.use(Scripted())
    with llm_client.slot():
        events = grounded(client, 772, EURO_Q)
    assert events == [("error", {"code": "busy", "message": "The model is busy with another report."})]


@pytest.mark.data
def test_euro_grounded_report_keeps_the_stream_alive(euro, client, monkeypatch):
    monkeypatch.setattr(llm_router, "KEEP_ALIVE", 0.05)
    monkeypatch.setattr(llm_router, "POLL", 0.02)
    llm_client.use(Scripted(delay=0.2))
    events = grounded(client, 772, EURO_Q)
    assert ("", {}) in events  # at least one comment while a section was being written
    assert [name for name, _ in events if name] == ["section"] * 4 + ["done"]


@pytest.mark.data
def test_euro_grounded_report_stops_when_the_browser_goes_away(euro, monkeypatch):
    """The call under way finishes (it cannot be cancelled); no further section is started."""
    monkeypatch.setattr(llm_router, "POLL", 0.02)
    model = Scripted(delay=0.1)
    llm_client.use(model)

    async def run() -> list[str]:
        connected = True

        async def receive():
            if connected:
                await asyncio.sleep(3600)  # an open connection sends nothing more
            return {"type": "http.disconnect"}

        request = Request({"type": "http", "method": "GET", "headers": []}, receive)
        response = await llm_router.grounded_report(
            request, Sample(772, team_scope(772, 55, 282)), refresh=False)
        chunks = []
        async for chunk in response.body_iterator:
            chunks.append(chunk)
            connected = False  # the tab is closed right after the first section
        await asyncio.sleep(0.4)  # the second call was already under way; let it end
        return chunks

    chunks = asyncio.run(asyncio.wait_for(run(), timeout=20))
    assert len(chunks) == 1 and chunks[0].startswith("event: section")
    assert len(model.calls) == 2  # not three
    with llm_client.slot():  # the slot was released
        pass
    assert db.connect().execute("SELECT count(*) FROM llm_report").fetchone()[0] == 0
