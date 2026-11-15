"""Network providers, without the network: recorded responses served through httpx.MockTransport.

A provider whose response has not been recorded (``scripts/record_fixture.py``) has its
recorded-fixture tests skipped, visibly. Mappers written from documentation only are exercised on
small documentation-shaped payloads built here; that checks the mapping logic, not that the
documentation is right.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from scoutiq.live import service
from scoutiq.live.models import LiveMatch
from scoutiq.live.providers import api_football, espn, football_data, openligadb
from scoutiq.live.providers.base import MatchNotFound

LIVE = Path(__file__).parent / "fixtures" / "live"


def recorded(name: str) -> bytes:
    path = LIVE / name
    if not path.exists():
        pytest.skip(f"{name} is not recorded: run scripts/record_fixture.py (the provider needs a key)")
    return path.read_bytes()


class Clock:
    def __init__(self, moment: datetime):
        self.now = moment.timestamp()

    def __call__(self) -> float:
        return self.now


class Net:
    """A fake internet: path fragment -> body (bytes), status code, or exception to raise."""

    def __init__(self, routes: dict):
        self.routes = routes
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = str(request.url)
        for fragment, answer in self.routes.items():
            if fragment in url:
                if isinstance(answer, Exception):
                    raise answer
                if isinstance(answer, int):
                    return httpx.Response(answer, text="nope")
                return httpx.Response(200, content=answer)
        return httpx.Response(404, text="not found")

    def paths(self) -> list[str]:
        return [r.url.raw_path.decode() for r in self.requests]


def registry(net: Net, moment: datetime, monkeypatch, **env) -> service.Registry:
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    reg = service.reset(httpx.Client(transport=httpx.MockTransport(net)))
    clock = Clock(moment)
    reg.budget._clock = reg.cache._clock = clock
    for provider in reg.providers.values():
        provider.clock = clock
    reg.test_clock = clock
    return reg


def day(moment: datetime) -> tuple[datetime, datetime]:
    start = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=1)


# --- OpenLigaDB (recorded) -------------------------------------------------------------------

MATCHDAY_1 = datetime(2026, 8, 29, 20, 0, tzinfo=UTC)  # the Saturday of the recorded matchday


def _openliga_net(**extra) -> Net:
    matchday = recorded("openligadb_matchday.json")
    return Net({"/getmatchdata/bl1/2026/1": matchday, "/getmatchdata/bl1/2026": matchday,
                "/getmatchdata/bl2/": b"[]", "/getmatchdata/dfb/": b"[]",
                "/getmatchdata/83156": recorded("openligadb_match.json"),
                "/getmatchdata/77186": recorded("openligadb_shootout.json"), **extra})


def test_openligadb_lists_the_local_day_only(monkeypatch):
    net = _openliga_net()
    reg = registry(net, MATCHDAY_1, monkeypatch)
    matches, errors = reg.list_matches(*day(MATCHDAY_1), "openligadb")
    assert errors == []
    assert len(matches) == 6  # five at 13:30 UTC and one at 16:30; Friday's and Sunday's are not today
    assert all(isinstance(m, LiveMatch) and m.status == "FT" and m.has_incidents for m in matches)
    assert [m.kickoff_utc for m in matches] == sorted(m.kickoff_utc for m in matches)
    assert matches[0].kickoff_utc == datetime(2026, 8, 29, 13, 30, tzinfo=UTC)
    assert not any(m.delayed or m.stale for m in matches)
    # the season response is the date index; only the matchday that has the date is fetched
    assert net.paths().count("/getmatchdata/bl1/2026/1") == 1
    assert len(net.paths()) == 4


def test_openligadb_caches_by_what_the_day_contains(monkeypatch):
    net = _openliga_net()
    reg = registry(net, MATCHDAY_1, monkeypatch)
    start, end = day(MATCHDAY_1)
    reg.list_matches(start, end, "openligadb")
    for _ in range(9):
        reg.test_clock.now += 60
        reg.list_matches(start, end, "openligadb")
    assert len(net.paths()) == 4  # nothing live in it: an idle page does not poll every minute
    reg.test_clock.now += 120
    reg.list_matches(start, end, "openligadb")
    assert net.paths()[4:] == ["/getmatchdata/bl1/2026/1"]  # ten minutes on: one request
    # a day with no match costs no matchday request at all
    reg.list_matches(start + timedelta(days=10), end + timedelta(days=10), "openligadb")
    assert len(net.paths()) == 5


def test_openligadb_own_goal_side_comes_from_the_running_score():
    raw = json.loads(recorded("openligadb_match.json"))
    match = openligadb.map_match(raw, MATCHDAY_1, _cached())
    assert (match.home.name, match.home.short_name, match.home.score) == ("FC Bayern München", "Bayern", 5)
    assert (match.away.name, match.away.score, match.shootout) == ("VfB Stuttgart", 1, None)
    own = next(i for i in match.incidents if i.kind == "own_goal")
    # Vagnoman is a Stuttgart player; the goal counts for Bayern
    assert (own.player, own.side, own.minute_label) == ("J. Vagnoman", "home", "57'")
    assert [i.side for i in match.incidents] == ["home", "away", "home", "home", "home", "home"]
    assert [i.sort_key for i in match.incidents] == sorted(i.sort_key for i in match.incidents)


def test_openligadb_shootout_kicks_are_not_goals():
    """Recorded cup tie: 3-3 after extra time, 6-5 on penalties. The feed's last running total
    is 9-8 and its penalties result is 9-8; neither is the score."""
    raw = json.loads(recorded("openligadb_shootout.json"))
    assert max(g["scoreTeam1"] + g["scoreTeam2"] for g in raw["goals"]) == 17
    match = openligadb.map_match(raw, datetime(2026, 1, 1, tzinfo=UTC), _cached())
    assert (match.status, match.home.score, match.away.score, match.shootout) == ("FT", 3, 3, (6, 5))
    assert len(match.incidents) == 6
    assert sum(i.kind == "penalty_goal" for i in match.incidents) == 1  # the 86th-minute one


@pytest.mark.parametrize("finished, hours_since_kickoff, expected", [
    (True, 2, "FT"), (False, -5, "SCHEDULED"), (False, 1, "LIVE"), (False, 2.9, "LIVE"),
    (False, 3.1, "UNKNOWN"),  # over, but nobody has closed it: not "live" for the rest of the week
])
def test_openligadb_status(finished, hours_since_kickoff, expected):
    raw = json.loads(recorded("openligadb_current.json"))[0]
    raw["matchIsFinished"] = finished
    now = openligadb.parse_utc(raw["matchDateTimeUTC"]) + timedelta(hours=hours_since_kickoff)
    match = openligadb.map_match(raw, now, _cached())
    assert match.status == expected
    # in play with no goal entered yet is 0-0; a result nobody entered is unknown, not 0-0
    assert match.home.score == (0 if expected in ("LIVE", "UNKNOWN") else None)


def test_openligadb_get_match_and_unknown_match(monkeypatch):
    reg = registry(_openliga_net(), MATCHDAY_1, monkeypatch)
    assert reg.get_match("openligadb", "83156").home.score == 5
    with pytest.raises(MatchNotFound):
        reg.get_match("openligadb", "424242")
    with pytest.raises(MatchNotFound):
        reg.get_match("openligadb", "../competitions")
    with pytest.raises(MatchNotFound):
        reg.get_match("nobody", "1")


def test_season_is_named_by_its_starting_year():
    assert openligadb.season_of(datetime(2026, 11, 15, tzinfo=UTC)) == 2026
    assert openligadb.season_of(datetime(2027, 3, 1, tzinfo=UTC)) == 2026
    assert openligadb.season_of(datetime(2027, 7, 1, tzinfo=UTC)) == 2027


# --- failures must stay inside their provider ------------------------------------------------


def test_truncated_body_is_an_error_entry_not_an_exception(monkeypatch, mini_ingested):
    truncated = recorded("openligadb_matchday.json")[:500]
    reg = registry(Net({"/getmatchdata/": truncated}), MATCHDAY_1, monkeypatch)
    session = reg.replay.start(900001, 60)
    matches, errors = reg.list_matches(*day(MATCHDAY_1))
    assert [m.provider for m in matches] == ["replay"] and matches[0].match_id == session.session_id
    assert [e["provider"] for e in errors] == ["openligadb"]
    assert "not valid JSON" in errors[0]["message"]


def test_dead_provider_falls_back_to_stale_cache(monkeypatch):
    net = _openliga_net()
    reg = registry(net, MATCHDAY_1, monkeypatch)
    start, end = day(MATCHDAY_1)
    fresh, _ = reg.list_matches(start, end, "openligadb")
    net.routes = {"/": httpx.ConnectError("offline")}
    reg.test_clock.now += 2 * 86400  # everything cached is due, even a finished day
    stale, errors = reg.list_matches(start, end, "openligadb")
    assert errors == [] and len(stale) == len(fresh)
    assert all(m.stale for m in stale)
    assert stale[0].fetched_at == fresh[0].fetched_at  # when the data is from, not when it failed


def test_unreachable_provider_with_no_cache_is_reported(monkeypatch):
    reg = registry(Net({"/": httpx.ConnectError("offline")}), MATCHDAY_1, monkeypatch)
    matches, errors = reg.list_matches(*day(MATCHDAY_1))
    assert matches == []
    assert errors == [{"provider": "openligadb", "label": "OpenLigaDB",
                       "message": "OpenLigaDB could not be reached"}]


def test_one_malformed_match_is_skipped_and_marks_the_provider_degraded(monkeypatch):
    raw = json.loads(recorded("openligadb_matchday.json"))
    del raw[1]["team1"]
    body = json.dumps(raw).encode()
    reg = registry(Net({"/getmatchdata/bl1": body, "/getmatchdata/": b"[]"}), MATCHDAY_1, monkeypatch)
    matches, errors = reg.list_matches(*day(MATCHDAY_1), "openligadb")
    assert errors == [] and len(matches) == 5
    row = next(p for p in reg.describe() if p["name"] == "openligadb")
    assert "could not be read" in row["note"]


# --- the provider list -----------------------------------------------------------------------


def test_providers_without_keys(monkeypatch, client):
    registry(Net({}), MATCHDAY_1, monkeypatch)
    rows = {p["name"]: p for p in client.get("/api/live/providers").json()}
    assert list(rows) == ["replay", "openligadb", "football_data", "api_football", "espn"]
    assert {n: (r["enabled"], r["state"]) for n, r in rows.items()} == {
        "replay": (True, "live"), "openligadb": (True, "live"),
        "football_data": (False, "key_needed"), "api_football": (False, "key_needed"),
        "espn": (False, "off"),
    }
    assert rows["replay"]["budget"] is None and "positional" in rows["replay"]["capabilities"]
    assert rows["openligadb"]["budget"] == {"used": 0, "limit": 20, "window": "minute"}
    assert rows["api_football"]["budget"]["window"] == "day"
    assert "fixtures" not in rows["api_football"]["capabilities"]


def test_keys_never_leave_the_server(monkeypatch, client):
    secret_a, secret_b = "fd-SECRET-0123456789", "af-SECRET-9876543210"
    net = Net({"api.football-data.org": b'{"matches": []}', "/getmatchdata/": b"[]",
               "api-sports.io": b'{"errors": [], "response": []}', "espn.com": b'{"events": []}'})
    registry(net, MATCHDAY_1, monkeypatch, FOOTBALL_DATA_TOKEN=secret_a, API_FOOTBALL_KEY=secret_b,
             SCOUTIQ_ENABLE_ESPN="1")
    providers = client.get("/api/live/providers")
    listing = client.get("/api/live/matches", params={"start": "2026-08-29T00:00:00Z",
                                                      "end": "2026-08-30T00:00:00Z"})
    assert listing.status_code == 200 and listing.json()["errors"] == []
    for text in (providers.text, listing.text, *net.paths()):
        assert secret_a not in text and secret_b not in text
    states = {p["name"]: p["state"] for p in providers.json()}
    assert states == {"replay": "live", "openligadb": "live", "football_data": "delayed",
                      "api_football": "live", "espn": "live"}
    sent = [r for r in net.requests if "football-data" in str(r.url)]
    assert sent and all(r.headers["X-Auth-Token"] == secret_a for r in sent)  # header, never the URL
    assert not any("api-sports" in str(r.url) and "fixtures?id" in str(r.url) for r in net.requests)


def test_list_matches_endpoint_validates_the_range(monkeypatch, client):
    registry(Net({"/getmatchdata/": b"[]"}), MATCHDAY_1, monkeypatch)
    ok = client.get("/api/live/matches",
                    params={"start": "2026-08-29T07:00:00Z", "end": "2026-08-30T07:00:00Z"})
    assert ok.json() == {"matches": [], "errors": []}
    for params in ({"start": "2026-08-30T00:00:00Z", "end": "2026-08-29T00:00:00Z"},
                   {"start": "2026-08-01T00:00:00Z", "end": "2026-08-29T00:00:00Z"}, {}):
        assert client.get("/api/live/matches", params=params).status_code == 422
    assert client.get("/api/live/matches", params={"start": "2026-08-29T00:00:00Z",
                                                   "end": "2026-08-30T00:00:00Z",
                                                   "provider": "nobody"}).status_code == 404


# --- ESPN (recorded, flagged) ----------------------------------------------------------------

ESPN_DAY = datetime(2026, 11, 7, 18, 0, tzinfo=UTC)


def test_espn_scoreboard(monkeypatch):
    net = Net({"/eng.1/scoreboard?dates=20261107": recorded("espn_scoreboard.json"),
               "/scoreboard": b'{"events": []}'})
    reg = registry(net, ESPN_DAY, monkeypatch, SCOUTIQ_ENABLE_ESPN="1")
    matches, errors = reg.list_matches(*day(ESPN_DAY), "espn")
    assert errors == [] and len(matches) == 4
    first = matches[0]
    assert (first.home.name, first.home.score, first.away.name, first.away.score) == (
        "Leeds United", 1, "Tottenham Hotspur", 0)
    assert (first.status, first.competition, first.minute_label) == ("FT", "English Premier League", None)
    assert first.match_id == "eng.1-20261107-401878758"
    assert [i.kind for i in first.incidents].count("goal") == 1
    assert first.incidents[0].kind == "yellow" and first.incidents[0].minute_label == "15'"
    assert first.incidents[0].side == "away" and first.incidents[0].player == "Micky van de Ven"
    # a single match is read from the same cached scoreboard: no further request
    before = len(net.requests)
    assert reg.get_match("espn", first.match_id).home.score == 1
    assert len(net.requests) == before
    for bad in ("401878758", "eng.1-20261107-1", "../x-20261107-1"):
        with pytest.raises(MatchNotFound):
            reg.get_match("espn", bad)


def test_espn_shootout_is_separate_from_the_score():
    """Recorded final: 1-1, decided 4-3 on penalties. Seven scored kicks sit in the details."""
    body = json.loads(recorded("espn_shootout.json"))
    raw = body["events"][0]
    match = espn.map_match(raw, "uefa.champions", "20260530", "UEFA Champions League", _cached())
    assert (match.status, match.home.score, match.away.score, match.shootout) == ("FT", 1, 1, (4, 3))
    goals = [i for i in match.incidents if i.kind in ("goal", "penalty_goal")]
    assert [(g.kind, g.minute_label) for g in goals] == [("goal", "6'"), ("penalty_goal", "65'")]


@pytest.mark.parametrize("status_type, expected", [
    ({"name": "STATUS_SCHEDULED", "state": "pre"}, "SCHEDULED"),
    ({"name": "STATUS_FIRST_HALF", "state": "in"}, "LIVE"),
    ({"name": "STATUS_HALFTIME", "state": "in"}, "HT"),
    ({"name": "STATUS_FULL_TIME", "state": "post"}, "FT"),
    ({"name": "STATUS_FINAL_PEN", "state": "post"}, "FT"),
    ({"name": "STATUS_POSTPONED", "state": "post"}, "POSTPONED"),
    ({"name": "STATUS_CANCELED", "state": "post"}, "CANCELLED"),
    ({"name": "STATUS_SOMETHING_NEW", "state": "weird"}, "UNKNOWN"),
    (None, "UNKNOWN"),
])
def test_espn_status_mapping(status_type, expected):
    assert espn.map_status(status_type) == expected


def test_espn_schema_surprise_degrades_instead_of_failing(monkeypatch):
    reg = registry(Net({"/scoreboard": b'{"events": [{"id": "1"}, 7]}'}), ESPN_DAY, monkeypatch,
                   SCOUTIQ_ENABLE_ESPN="1")
    matches, errors = reg.list_matches(*day(ESPN_DAY), "espn")
    assert matches == [] and errors == []
    assert "could not be read" in next(p for p in reg.describe() if p["name"] == "espn")["note"]


# --- football-data.org (documentation-shaped; recorded tests skip without a key) --------------


@pytest.mark.parametrize("status, expected", [
    ("SCHEDULED", "SCHEDULED"), ("TIMED", "SCHEDULED"), ("IN_PLAY", "LIVE"), ("EXTRA_TIME", "LIVE"),
    ("PENALTY_SHOOTOUT", "LIVE"), ("PAUSED", "HT"), ("FINISHED", "FT"), ("AWARDED", "FT"),
    ("POSTPONED", "POSTPONED"), ("SUSPENDED", "POSTPONED"), ("CANCELLED", "CANCELLED"),
    ("LIVE", "UNKNOWN"), ("SOMETHING_NEW", "UNKNOWN"), (None, "UNKNOWN"),
])
def test_football_data_status_mapping(status, expected):
    assert football_data.map_status(status) == expected


def _fd_match(**overrides) -> dict:
    """One match as the v4 documentation describes it (not a recording)."""
    return {
        "id": 501, "utcDate": "2026-08-29T14:00:00Z", "status": "FINISHED",
        "competition": {"name": "Premier League"},
        "homeTeam": {"id": 1, "name": "Home FC", "shortName": "Home", "tla": "HOM"},
        "awayTeam": {"id": 2, "name": "Away FC", "shortName": "Away", "tla": "AWY"},
        "score": {"winner": "HOME_TEAM", "duration": "REGULAR", "fullTime": {"home": 2, "away": 1},
                  "halfTime": {"home": 1, "away": 0}},
    } | overrides


def test_football_data_is_delayed_and_has_no_incidents_on_the_free_tier(monkeypatch):
    body = json.dumps({"matches": [
        _fd_match(),
        _fd_match(id=502, status="IN_PLAY", utcDate="2026-08-29T16:30:00Z"),
        _fd_match(id=503, status="TIMED", utcDate="2026-08-30T19:00:00Z",
                  score={"fullTime": {"home": None, "away": None}}),
        _fd_match(id=504, utcDate=None, status="SCHEDULED", score={}),
    ]}).encode()
    net = Net({"/v4/matches": body})
    reg = registry(net, MATCHDAY_1, monkeypatch, FOOTBALL_DATA_TOKEN="k")
    matches, errors = reg.list_matches(*day(MATCHDAY_1), "football_data")
    assert errors == []
    assert [m.match_id for m in matches] == ["501", "502", "504"]  # tomorrow's is outside the range
    assert all(m.delayed and not m.has_incidents for m in matches)
    assert (matches[0].home.score, matches[0].away.score, matches[0].home.short_name) == (2, 1, "Home")
    assert matches[2].kickoff_utc is None and matches[2].home.score is None  # unconfirmed time: last
    assert "dateFrom=2026-08-29&dateTo=2026-08-31" in net.paths()[0]
    # ten idle minutes: a live match in the list means once a minute, never more
    for _ in range(40):
        reg.test_clock.now += 15
        reg.list_matches(*day(MATCHDAY_1), "football_data")
    assert len(net.requests) == 11


def test_football_data_shootout_is_taken_out_of_full_time():
    raw = _fd_match(score={"winner": "HOME_TEAM", "duration": "PENALTY_SHOOTOUT",
                           "fullTime": {"home": 5, "away": 4}, "regularTime": {"home": 1, "away": 1},
                           "extraTime": {"home": 0, "away": 0}, "penalties": {"home": 4, "away": 3}})
    match = football_data.map_match(raw, _cached())
    assert (match.home.score, match.away.score, match.shootout) == (1, 1, (4, 3))


def test_football_data_maps_deep_data_when_present():
    raw = _fd_match(
        goals=[{"minute": 90, "injuryTime": 3, "type": "PENALTY", "team": {"id": 2},
                "scorer": {"name": "A"}}],
        bookings=[{"minute": 30, "team": {"id": 1}, "player": {"name": "B"}, "card": "YELLOW_RED"}],
        substitutions=[{"minute": 60, "team": {"id": 1}, "playerOut": {"name": "C"},
                        "playerIn": {"name": "D"}}])
    match = football_data.map_match(raw, _cached())
    assert match.has_incidents
    assert [(i.kind, i.side, i.player, i.detail, i.minute_label) for i in match.incidents] == [
        ("second_yellow", "home", "B", None, "30'"), ("sub", "home", "D", "for C", "60'"),
        ("penalty_goal", "away", "A", None, "90+3'")]


def test_football_data_recorded_response_parses():
    body = json.loads(recorded("football_data_matches.json"))
    matches = [football_data.map_match(raw, _cached()) for raw in body["matches"]]
    assert matches and all(m.delayed for m in matches)
    assert all(m.status != "UNKNOWN" for m in matches)


# --- API-Football (documentation-shaped; recorded tests skip without a key) -------------------


@pytest.mark.parametrize("short, expected", [
    ("NS", "SCHEDULED"), ("TBD", "SCHEDULED"), ("1H", "LIVE"), ("2H", "LIVE"), ("ET", "LIVE"), ("P", "LIVE"),
    ("HT", "HT"), ("FT", "FT"), ("AET", "FT"), ("PEN", "FT"), ("PST", "POSTPONED"), ("CANC", "CANCELLED"),
    ("XYZ", "UNKNOWN"), (None, "UNKNOWN"),
])
def test_api_football_status_mapping(short, expected):
    assert api_football.map_status(short) == expected


def _af_fixture() -> dict:
    """One fixture as the v3 documentation describes it (not a recording)."""
    return {
        "fixture": {"id": 77, "date": "2026-08-29T14:00:00+00:00",
                    "status": {"short": "PEN", "elapsed": 120}},
        "league": {"name": "Cup"},
        "teams": {"home": {"id": 10, "name": "Home"}, "away": {"id": 20, "name": "Away"}},
        "goals": {"home": 1, "away": 1}, "score": {"penalty": {"home": 5, "away": 4}},
        "events": [
            {"time": {"elapsed": 12, "extra": None}, "team": {"id": 10}, "player": {"name": "P1"},
             "assist": {"name": None}, "type": "Goal", "detail": "Normal Goal"},
            {"time": {"elapsed": 45, "extra": 2}, "team": {"id": 20}, "player": {"name": "P2"},
             "assist": {"name": None}, "type": "Goal", "detail": "Own Goal"},
            {"time": {"elapsed": 50, "extra": None}, "team": {"id": 20}, "player": {"name": "Off"},
             "assist": {"name": "On"}, "type": "subst", "detail": "Substitution 1"},
            {"time": {"elapsed": 70, "extra": None}, "team": {"id": 10}, "player": {"name": "P3"},
             "assist": {"name": None}, "type": "Card", "detail": "Red Card"},
            {"time": {"elapsed": 80, "extra": None}, "team": {"id": 10}, "player": {"name": "P4"},
             "assist": {"name": None}, "type": "Goal", "detail": "Missed Penalty"},
            {"time": {"elapsed": 81, "extra": None}, "team": {"id": 10}, "player": {"name": "P4"},
             "assist": {"name": None}, "type": "Var", "detail": "Goal cancelled"},
        ],
    }


def test_api_football_fixture_mapping():
    match = api_football.map_match(_af_fixture(), _cached())
    assert (match.status, match.home.score, match.away.score, match.shootout) == ("FT", 1, 1, (5, 4))
    assert [(i.kind, i.side, i.player, i.detail, i.minute_label) for i in match.incidents] == [
        ("goal", "home", "P1", None, "12'"), ("own_goal", "away", "P2", None, "45+2'"),
        ("sub", "away", "On", "for Off", "50'"), ("red", "home", "P3", None, "70'")]


def test_api_football_is_on_demand_and_never_listed(monkeypatch):
    fixture = json.dumps({"errors": [], "response": [_af_fixture()]}).encode()
    net = Net({"fixtures?id=77": fixture, "fixtures?league": b'{"errors": [], "response": []}'})
    reg = registry(net, MATCHDAY_1, monkeypatch, API_FOOTBALL_KEY="k")
    matches, errors = reg.list_matches(*day(MATCHDAY_1))
    assert not any("api-sports" in p for p in map(str, (r.url for r in net.requests)))
    assert reg.get_match("api_football", "77").shootout == (5, 4)
    reg.test_clock.now += 3600
    reg.get_match("api_football", "77")  # finished: read once
    assert sum("fixtures?id=77" in str(r.url) for r in net.requests) == 1


def test_api_football_free_plan_without_the_current_season(monkeypatch):
    refused = json.dumps({"errors": {"plan": "Free plans do not have access to this season."},
                          "response": []}).encode()
    net = Net({"fixtures?league": refused})
    reg = registry(net, MATCHDAY_1, monkeypatch, API_FOOTBALL_KEY="k")
    row = next(p for p in reg.describe() if p["name"] == "api_football")
    assert (row["enabled"], row["note"]) == (False, "Free plan does not include the current season.")
    reg.describe()
    assert len(net.requests) == 1  # asked once a day, not on every page load


def test_api_football_recorded_response_parses():
    body = json.loads(recorded("api_football_fixture.json"))
    match = api_football.map_match(body["response"][0], _cached())
    assert match.status != "UNKNOWN"


def _cached():
    from scoutiq.live.cache import Cached

    return Cached(b"", MATCHDAY_1.timestamp())
