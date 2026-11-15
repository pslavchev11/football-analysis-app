"""The opponent-analysis endpoints: offline on the synthetic match, then on real Euro 2024."""

import json
import time

import pytest

from scoutiq.analytics.baseline import SINGLE_TEAM_REASON
from scoutiq.analytics.players import ATTRIBUTES_NOTE

from .conftest import MINI_MATCH_ID

MINI_Q = "competition_id=999&season_id=1"
EURO_Q = "competition_id=55&season_id=282"
ABSOLUTE_IDS = {"F04", "F05", "F07", "F17", "F18", "F19"}


def _assert_strict_json(response):
    """NaN and Infinity are not JSON; a null denominator must come out as null."""
    json.loads(response.text, parse_constant=lambda name: pytest.fail(f"{name} in the response"))


# --- synthetic data (offline) ---------------------------------------------------------------


def test_mini_profile_has_no_baseline(mini_ingested, client):
    r = client.get(f"/api/teams/9001/profile?{MINI_Q}")
    assert r.status_code == 200
    _assert_strict_json(r)
    p = r.json()
    assert p["team"] == {"id": 9001, "name": "Northfield"}
    assert p["sample"]["matches"] == 1 and p["sample"]["confidence"] == "low"
    assert p["sample"]["match_ids"] == [MINI_MATCH_ID]
    assert p["record"] == {"goals": 1, "goals_against": 0}  # the shootout kicks are not goals
    assert p["baseline"]["valid"] is False and p["baseline"]["reason"]
    assert len(p["metrics"]) >= 19
    for m in p["metrics"]:
        assert m["z"] is None and m["rank"] is None and m["mean"] is None
    values = {m["key"]: m["value"] for m in p["metrics"]}
    assert values["goal_kick_long_pct"] is None  # no goal kicks: null, not 0 and not NaN


def test_mini_endpoints_all_answer(mini_ingested, client):
    findings = client.get(f"/api/teams/9001/findings?{MINI_Q}")
    assert findings.status_code == 200
    assert {f["id"] for f in findings.json()} <= ABSOLUTE_IDS  # no baseline, so no z-rule

    players = client.get(f"/api/teams/9001/players?{MINI_Q}").json()
    assert players["attributes_note"] == ATTRIBUTES_NOTE
    assert {p["player_id"] for p in players["players"]} == {101, 107, 108, 109, 114}
    assert all(p["attributes"] is None and p["low_minutes"] for p in players["players"])
    assert players["attributes_available"] is False and players["attributes_reason"]

    for name in ("shots", "pressure_grid", "pass_network", "entries", "formations"):
        r = client.get(f"/api/teams/9001/charts/{name}?{MINI_Q}")
        assert r.status_code == 200, name
        _assert_strict_json(r)
    shots = client.get(f"/api/teams/9001/charts/shots?{MINI_Q}").json()
    assert shots and all(s["period"] < 5 for s in shots)

    report = client.get(f"/api/teams/9001/report?{MINI_Q}").json()
    assert [s["key"] for s in report["sections"]] == [
        "how_they_play", "where_they_hurt_you", "where_to_hurt_them", "caveats"]

    summary = client.get(f"/api/matches/{MINI_MATCH_ID}/summary")
    assert summary.status_code == 200
    _assert_strict_json(summary)
    home, away = summary.json()["teams"]
    assert (home["team"]["name"], home["goals"], away["goals"]) == ("Northfield", 1, 0)
    assert [t["team_id"] for t in summary.json()["xg_timeline"]] == [9001, 9002]


def test_mini_errors(mini_ingested, client):
    for path in (f"/api/teams/1/profile?{MINI_Q}", "/api/teams/9001/profile?competition_id=1&season_id=1",
                 f"/api/teams/9001/charts/nope?{MINI_Q}", f"/api/teams/9002/findings?{MINI_Q}&venue=home",
                 "/api/matches/1/summary"):
        r = client.get(path)
        assert r.status_code == 404 and isinstance(r.json()["detail"], str), path
    for path in ("/api/teams/9001/profile", f"/api/teams/9001/profile?{MINI_Q}&venue=neutral",
                 f"/api/teams/9001/profile?{MINI_Q}&max_period=5",
                 f"/api/teams/9001/profile?{MINI_Q}&last_n=0",
                 f"/api/teams/9001/charts/shots?{MINI_Q}&side=both"):
        assert client.get(path).status_code == 422, path


def test_refresh_clears_the_baseline_cache(mini_ingested, client, monkeypatch):
    from scoutiq.analytics import baseline

    client.get(f"/api/teams/9001/profile?{MINI_Q}")
    assert baseline._cache
    client.post("/api/admin/refresh")
    assert not baseline._cache


# --- real Euro 2024 data --------------------------------------------------------------------


@pytest.mark.data
def test_euro_profile(euro, client):
    r = client.get(f"/api/teams/772/profile?{EURO_Q}")
    _assert_strict_json(r)
    p = r.json()
    assert p["team"] == {"id": 772, "name": "Spain"}
    assert p["sample"]["confidence"] == "medium" and p["sample"]["matches"] == 7
    assert len(p["sample"]["match_ids"]) == 7 and p["record"] == {"goals": 15, "goals_against": 4}
    assert p["baseline"] == {"valid": True, "n_teams": 24, "reason": None}
    assert len(p["metrics"]) >= 19
    for m in p["metrics"]:
        for field in ("value", "mean", "sd", "z", "rank", "of"):
            assert m[field] is not None, (m["key"], field)
        assert 1 <= m["rank"] <= m["of"] == 24
        assert m["z"] == pytest.approx((m["value"] - m["mean"]) / m["sd"])
    labels = {m["key"]: m["label"] for m in p["metrics"]}
    assert labels["pass_share"] == "Pass share"  # a pass-count proxy, never called possession

    start = time.perf_counter()
    client.get(f"/api/teams/772/profile?{EURO_Q}")
    assert time.perf_counter() - start < 1.0  # baseline cached (about 0.2 s on a laptop)


@pytest.mark.data
def test_euro_findings_england_and_spain(euro, client):
    def findings(team_id):
        return {f["id"]: f for f in client.get(f"/api/teams/{team_id}/findings?{EURO_Q}").json()}

    england = findings(768)
    assert "71%" in england["F04"]["detail"]
    assert england["F07"]["title"] == "Attacks down the right"
    assert england["F07"]["implication"] == "Double up on your left side."
    assert "4-2-3-1 (5), 3-4-2-1 (2)" in england["F18"]["implication"]

    spain = findings(772)
    assert spain["F07"]["title"] == "Attacks down the left"
    assert spain["F07"]["implication"] == "Double up on your right side."
    assert "4-2-3-1 (5), 4-3-3 (2)" in spain["F18"]["implication"]
    chart = client.get(f"/api/teams/772/charts/formations?{EURO_Q}").json()
    assert chart["formations"] == [{"formation": "4-2-3-1", "starts": 5}, {"formation": "4-3-3", "starts": 2}]

    # every z-finding points at a metric whose z in the profile really crosses the threshold
    profile = {m["key"]: m for m in client.get(f"/api/teams/772/profile?{EURO_Q}").json()["metrics"]}
    for f in spain.values():
        assert f["confidence"] == "medium" and len(f["title"]) <= 60
        if f["z"] is not None:
            (key,) = f["metric_keys"]
            assert abs(profile[key]["z"]) >= 1 and f["z"] == pytest.approx(profile[key]["z"])


@pytest.mark.data
def test_euro_findings_are_consistent_for_every_team(euro, client):
    from scoutiq.findings.rules import EXCLUSIVE_PAIRS

    for team in client.get("/api/competitions/55/282/teams").json():
        found = [f["id"] for f in client.get(f"/api/teams/{team['team_id']}/findings?{EURO_Q}").json()]
        assert len(found) == len(set(found)), team["name"]
        for a, b in EXCLUSIVE_PAIRS:
            assert not {a, b} <= set(found), (team["name"], a, b)


@pytest.mark.data
def test_euro_report(euro, client):
    report = client.get(f"/api/teams/772/report?{EURO_Q}").json()
    assert [s["key"] for s in report["sections"]] == [
        "how_they_play", "where_they_hurt_you", "where_to_hurt_them", "caveats"]
    findings = {f["id"]: f for f in client.get(f"/api/teams/772/findings?{EURO_Q}").json()}
    cited = [i for s in report["sections"] for line in s["lines"] for i in line["finding_ids"]]
    assert sorted(cited) == sorted(findings)
    for section in report["sections"][:3]:
        for line in section["lines"]:
            for finding_id in line["finding_ids"]:
                assert line["text"] == findings[finding_id]["implication"]


@pytest.mark.data
def test_euro_samples(euro, client):
    half = client.get(f"/api/teams/772/profile?{EURO_Q}&max_period=1").json()
    assert 315 <= half["sample"]["minutes"] <= 364 and half["sample"]["max_period"] == 1
    last3 = client.get(f"/api/teams/772/profile?{EURO_Q}&last_n=3").json()
    assert last3["sample"]["matches"] == 3 and last3["sample"]["confidence"] == "low"
    home = client.get(f"/api/teams/772/profile?{EURO_Q}&venue=home").json()["sample"]["matches"]
    away = client.get(f"/api/teams/772/profile?{EURO_Q}&venue=away").json()["sample"]["matches"]
    assert home + away == 7

    r = client.get(f"/api/teams/99999/profile?{EURO_Q}")
    assert r.status_code == 404 and "99999" in r.json()["detail"]


@pytest.mark.data
def test_euro_players_and_charts(euro, client):
    players = client.get(f"/api/teams/772/players?{EURO_Q}").json()
    assert players["attributes_note"] == ATTRIBUTES_NOTE
    assert [a["label"] for a in players["attributes"]] == [
        "Threat", "Creativity", "Progression", "Pressing", "Ball winning", "Retention"]
    assert len(players["players"]) >= 20 and players["attributes_available"] is True

    shots = client.get(f"/api/teams/772/charts/shots?{EURO_Q}&side=against").json()
    assert shots and all(s["team_id"] != 772 for s in shots)
    grid = client.get(f"/api/teams/772/charts/pressure_grid?{EURO_Q}").json()
    assert len(grid["cells"]) == 96


@pytest.mark.data
def test_euro_match_summary(euro, client):
    full = client.get("/api/matches/3943043/summary").json()  # the final, Spain 2-1 England
    home, away = full["teams"]
    assert (home["team"]["name"], home["goals"], away["team"]["name"], away["goals"]) == (
        "Spain", 2, "England", 1)
    assert home["goals_against"] == 1 and len(home["metrics"]) >= 19
    assert [t["team_id"] for t in full["xg_timeline"]] == [772, 768]

    half = client.get("/api/matches/3943043/summary?max_period=1").json()
    assert 45 <= half["minutes"] <= 51 < full["minutes"]
    assert (half["teams"][0]["goals"], half["teams"][1]["goals"]) == (0, 0)  # 0-0 at halftime

    shootout = client.get("/api/matches/3941020/summary").json()  # Portugal v Slovenia, penalties
    assert [t["goals"] for t in shootout["teams"]] == [0, 0]


def test_single_team_reason_text():
    assert SINGLE_TEAM_REASON == ("This dataset covers one club's matches only, so there is no league "
                                  "average to compare against.")


def test_mini_table_and_period_ends(mini_ingested, client):
    r = client.get("/api/competitions/999/1/table")
    assert r.status_code == 200
    _assert_strict_json(r)
    body = r.json()
    assert body["baseline"]["valid"] is False and body["baseline"]["reason"]
    assert {t["team_id"] for t in body["teams"]} == {9001, 9002}
    assert all(set(t["values"]) == {m["key"] for m in body["metrics"]} for t in body["teams"])
    assert client.get("/api/competitions/1/1/table").status_code == 404

    ends = client.get(f"/api/matches/{MINI_MATCH_ID}/summary").json()["period_ends"]
    assert ends == sorted(ends) and len(ends) >= 2 and ends[0] > 0


@pytest.mark.data
def test_euro_table_and_period_ends(euro, client):
    body = client.get("/api/competitions/55/282/table").json()
    assert len(body["teams"]) == 24 and body["baseline"]["valid"] is True
    spain = next(t for t in body["teams"] if t["team_id"] == 772)
    assert (spain["matches"], spain["goals"], spain["goals_against"]) == (7, 15, 4)
    final = client.get("/api/matches/3943043/summary").json()["period_ends"]
    assert len(final) == 2
    pens = client.get("/api/matches/3941020/summary").json()["period_ends"]
    assert len(pens) == 4
