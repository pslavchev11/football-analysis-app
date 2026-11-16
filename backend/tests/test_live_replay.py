"""The replay provider. Match time is always passed in or driven by a fake clock: no sleeping.

The clock arithmetic and the synthetic match run offline; the Euro 2024 final is marked ``data``.
"""

import json

import pytest

from scoutiq.analytics.scope import match_scope, query, team_scope
from scoutiq.live import service
from scoutiq.live.providers import replay
from scoutiq.live.providers.base import MatchNotFound

from .conftest import MINI, MINI_MATCH_ID

FINAL = 3943043
SPAIN, ENGLAND = 772, 768


# --- the clock (pure) ------------------------------------------------------------------------


@pytest.mark.parametrize("elapsed, expected, held", [
    (30, 1800, False),
    (50, 2823, True),  # the half ended after 47.05 s; the clock is paused
    (67.04, 2823, True),
    (67.05, 2823, False),  # the hold ends: 2823 / 60 + 20
    (77.05, 3423, False),
])
def test_match_time_pauses_at_half_time(elapsed, expected, held):
    assert replay.match_time(elapsed, 60, 2823) == pytest.approx(expected)
    assert replay.in_hold(elapsed, 60, 2823) is held


def test_elapsed_for_is_the_inverse_and_skips_the_hold_after_half_time():
    assert replay.elapsed_for(1800, 60, 2823) == 30
    after = replay.elapsed_for(3423, 60, 2823)
    assert replay.match_time(after, 60, 2823) == pytest.approx(3423)
    assert not replay.in_hold(after, 60, 2823)


@pytest.mark.parametrize("period, minute, label", [
    (1, 9, "10'"), (1, 44, "45'"), (1, 45, "45+1'"), (1, 46, "45+2'"),
    (2, 45, "46'"), (2, 89, "90'"), (2, 93, "90+4'"),
    (3, 90, "91'"), (3, 105, "105+1'"), (4, 120, "120+1'"),
])
def test_minute_label_comes_from_the_events_own_period(period, minute, label):
    assert replay.minute_label(period, minute) == label


def test_clock_at_minute():
    clock = replay.MatchClock(((1, 0.0, 2823.0), (2, 2823.0, 2941.0)))
    assert clock.at_minute(0) == 0
    assert clock.at_minute(30) == 1800
    assert clock.at_minute(45) == 2823  # the second half, not first-half stoppage time
    assert clock.at_minute(60) == 2823 + 900
    assert clock.at_minute(120) == clock.total  # past the end: clamped


# --- the synthetic match (offline) -----------------------------------------------------------


def test_scope_max_t_cuts_events_and_playing_time(mini_ingested):
    full = query(match_scope(MINI_MATCH_ID), "SELECT count(*) AS n, max(t_abs) AS t FROM ev")[0]
    cut = query(match_scope(MINI_MATCH_ID, max_t=1000), """
        SELECT count(*) AS n, max(t_abs) AS t, (SELECT match_min FROM match_len) AS mins FROM ev""")[0]
    assert 0 < cut["n"] < full["n"] and cut["t"] <= 1000
    assert cut["mins"] == pytest.approx(1000 / 60)  # per-90 values divide by time played so far
    second_half = query(match_scope(MINI_MATCH_ID, max_t=2000), "SELECT match_min FROM match_len")[0]
    assert second_half["match_min"] == pytest.approx(2000 / 60)


def test_team_scope_exclude_match_ids(mini_ingested):
    assert team_scope(9001, *MINI).match_ids == [MINI_MATCH_ID]
    with pytest.raises(LookupError):
        team_scope(9001, *MINI, exclude_match_ids=[MINI_MATCH_ID])


def test_mini_snapshots(mini_ingested):
    before = replay.snapshot(MINI_MATCH_ID, 600)
    assert (before.status, before.home.score, before.away.score, before.incidents) == ("LIVE", 0, 0, [])
    assert before.kickoff_utc is None  # venue-local kick-off is never passed off as UTC

    half = replay.snapshot(MINI_MATCH_ID, 1804.8, half_time=True)
    assert (half.status, half.minute_label) == ("HT", None)

    end = replay.snapshot(MINI_MATCH_ID, 1e6)
    assert (end.status, end.home.score, end.away.score) == ("FT", 1, 0)
    assert end.shootout == (1, 0)  # the shootout kick is a result, not a goal
    assert [(i.kind, i.side, i.player, i.detail) for i in end.incidents] == [
        ("yellow", "away", "Sixy", None),
        ("sub", "home", "Fourteen Sub", "for Seven Winger"),
        ("own_goal", "home", "Four Stopper", None),  # credited to the side that benefits
    ]
    assert replay.snapshot(MINI_MATCH_ID, 1e6 - 1).shootout == end.shootout
    assert replay.snapshot(MINI_MATCH_ID, 2000).shootout is None  # not before full time
    assert replay.snapshot(MINI_MATCH_ID, -5).status == "SCHEDULED"


class Clock:
    now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def provider():
    registry = service.reset()
    registry.replay.clock = Clock()
    return registry.replay


def test_session_follows_the_wall_clock(mini_ingested, provider):
    session = provider.start(MINI_MATCH_ID, speed=60)
    t1 = replay.match_clock(MINI_MATCH_ID).t1
    assert provider.get_match(session.session_id).status == "LIVE"
    assert [m.match_id for m in provider.list_matches(None, None)] == [session.session_id]
    provider.clock.now += t1 / 60 + 1
    assert provider.get_match(session.session_id).status == "HT"
    assert provider.position(session) == (t1, True)
    provider.clock.now += replay.HALF_TIME_HOLD
    assert provider.get_match(session.session_id).status == "LIVE"
    provider.clock.now += 60
    final = provider.get_match(session.session_id)
    assert (final.status, final.match_id, final.statsbomb_match_id) == ("FT", session.session_id,
                                                                        MINI_MATCH_ID)
    assert provider.list_matches(None, None) == []  # a finished replay is not a fixture


def test_late_start_is_listed_behind_newer_finished_sessions(mini_ingested, provider):
    late = provider.start(MINI_MATCH_ID, speed=1, start_minute=60)  # its started_at is in the past
    for _ in range(15):
        provider.start(MINI_MATCH_ID, speed=120, start_minute=120)  # over at once
    provider.clock.now += 30
    assert [m.match_id for m in provider.list_matches(None, None)] == [late.session_id]


def test_start_minute_and_validation(mini_ingested, provider):
    session = provider.start(MINI_MATCH_ID, speed=10, start_minute=60)
    t, held = provider.position(session)
    assert t == pytest.approx(replay.match_clock(MINI_MATCH_ID).at_minute(60)) and not held
    with pytest.raises(ValueError):
        provider.start(MINI_MATCH_ID, speed=121)
    with pytest.raises(MatchNotFound):
        provider.start(123456)
    with pytest.raises(MatchNotFound):
        provider.get_match("nope")


def test_replay_api(mini_ingested, client, provider):
    assert client.post("/api/live/replay", json={"match_id": 1}).status_code == 404
    assert client.post("/api/live/replay", json={"match_id": MINI_MATCH_ID, "speed": 500}).status_code == 422
    r = client.post("/api/live/replay", json={"match_id": MINI_MATCH_ID, "speed": 60})
    sid = r.json()["session_id"]

    provider.clock.now += 10  # 600 match seconds
    live = client.get(f"/api/live/matches/replay/{sid}").json()
    assert (live["status"], live["home"]["score"], live["provider"]) == ("LIVE", 0, "replay")
    summary = client.get(f"/api/live/replay/{sid}/summary").json()
    assert summary["t_min"] == 10 and summary["first_half_over"] is False
    assert summary["minutes"] == pytest.approx(10)
    assert "home_score" not in json.dumps(summary["match"])  # no spoilers
    insight = client.get(f"/api/live/replay/{sid}/insight", params={"team_id": 9001}).json()
    assert insight["available"] is False and insight["insights"] == []

    provider.clock.now += 600
    insight = client.get(f"/api/live/replay/{sid}/insight", params={"team_id": 9001}).json()
    assert insight == {"available": True, "insights": [],
                       "reason": "Not enough earlier matches to compare."}
    assert client.get(f"/api/live/replay/{sid}/insight", params={"team_id": 1}).status_code == 404
    listed = client.get("/api/live/matches", params={"start": "2026-11-15T00:00:00Z",
                                                     "end": "2026-11-16T00:00:00Z", "provider": "replay"})
    assert listed.json() == {"matches": [], "errors": []}  # finished by now
    assert client.get("/api/live/matches/replay/unknown").status_code == 404
    assert client.get("/api/live/replay/unknown/summary").status_code == 404


def test_stream_sends_a_snapshot_and_closes_at_full_time(mini_ingested, client, provider):
    sid = client.post("/api/live/replay", json={"match_id": MINI_MATCH_ID, "speed": 120}).json()["session_id"]
    provider.clock.now += 3600
    with client.stream("GET", f"/api/live/stream/replay/{sid}") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert response.headers["cache-control"] == "no-cache"
        text = "".join(response.iter_text())  # returns: the server closed the stream
    events = [block for block in text.split("\n\n") if block]
    assert len(events) == 1 and events[0].startswith("event: snapshot\ndata: ")
    snapshot = json.loads(events[0].split("data: ", 1)[1])
    assert (snapshot["status"], snapshot["home"]["score"], snapshot["shootout"]) == ("FT", 1, [1, 0])
    assert client.get("/api/live/stream/replay/unknown").status_code == 404


# --- the Euro 2024 final (3,304 events) ------------------------------------------------------


def _goals(match):
    return [(i.player, i.side) for i in match.incidents if i.kind in ("goal", "penalty_goal", "own_goal")]


@pytest.mark.data
def test_final_first_half_length(euro):
    assert replay.match_clock(FINAL).t1 == pytest.approx(2822.7, abs=0.1)  # 47.05 minutes


@pytest.mark.data
def test_final_snapshots(euro):
    early = replay.snapshot(FINAL, 10 * 60)
    assert (early.status, early.home.score, early.away.score) == ("LIVE", 0, 0)
    assert early.minute_label in ("10'", "11'")

    stoppage = replay.snapshot(FINAL, 46 * 60)
    assert stoppage.status == "LIVE" and stoppage.minute_label.startswith("45+")

    one_nil = replay.snapshot(FINAL, 48.5 * 60)
    assert (one_nil.home.score, one_nil.away.score) == (1, 0)
    assert _goals(one_nil) == [("Nico Williams", "home")]

    level = replay.snapshot(FINAL, 75 * 60)
    assert (level.home.score, level.away.score) == (1, 1)
    assert _goals(level)[1] == ("Cole Palmer", "away")

    late = replay.snapshot(FINAL, 89 * 60)
    assert (late.home.score, late.away.score) == (2, 1)
    assert _goals(late)[2] == ("Mikel Oyarzabal", "home")

    end = replay.snapshot(FINAL, 97 * 60)
    assert (end.status, end.home.score, end.away.score, end.shootout) == ("FT", 2, 1, None)
    assert sum(i.kind == "sub" for i in end.incidents) == 7
    assert sum(i.kind in ("yellow", "second_yellow", "red") for i in end.incidents) == 4
    assert [i.sort_key for i in end.incidents] == sorted(i.sort_key for i in end.incidents)


@pytest.mark.data
def test_shootout_is_not_added_to_the_score(euro):
    """Portugal 0-0 Slovenia, 3-0 on penalties: a naive sum of goals would print 3-0."""
    end = replay.snapshot(3941020, 1e6)
    assert (end.status, end.home.score, end.away.score, end.shootout) == ("FT", 0, 0, (3, 0))


@pytest.mark.data
def test_summary_grows(euro):
    half = replay.summary(FINAL, 47.05 * 60)
    end = replay.summary(FINAL, 97 * 60)
    xg = lambda s: [t["points"][-1]["xg_cum"] if t["points"] else 0 for t in s["xg_timeline"]]  # noqa: E731
    assert all(a < b for a, b in zip(xg(half), xg(end), strict=True))
    assert len(half["shots"]) == 8 and len(end["shots"]) > 8  # 5 Spain + 3 England at half-time
    assert [t["goals"] for t in half["teams"]] == [0, 0]
    assert [t["goals"] for t in end["teams"]] == [2, 1]
    assert half["first_half_over"] and not replay.summary(FINAL, 600)["first_half_over"]
    assert replay.summary(FINAL, 600)["period_ends"] == []  # the running half has no end to mark
    assert half["period_ends"] == [47.05] and end["period_ends"] == [47.05, 96.07]


def test_stream_stops_polling_when_the_browser_goes_away(mini_ingested, provider):
    """A closed tab must not keep the server polling a provider (and spending its budget)."""
    import asyncio

    from starlette.requests import Request

    from scoutiq.api.routers import live

    session = provider.start(MINI_MATCH_ID, speed=1)  # in play for the whole test
    polls = []
    original = provider.get_match
    provider.get_match = lambda match_id: polls.append(match_id) or original(match_id)

    async def run() -> list[str]:
        connected = True

        async def receive():
            if connected:
                await asyncio.sleep(3600)  # an open connection sends nothing more
            return {"type": "http.disconnect"}

        request = Request({"type": "http", "method": "GET", "headers": []}, receive)
        response = await live.stream("replay", session.session_id, request)
        chunks = []
        async for chunk in response.body_iterator:
            chunks.append(chunk)
            connected = False  # the tab is closed right after the first snapshot
        return chunks

    chunks = asyncio.run(asyncio.wait_for(run(), timeout=5))
    assert len(chunks) == 1 and chunks[0].startswith("event: snapshot")
    assert len(polls) == 1  # the opening read; no poll after the disconnect
