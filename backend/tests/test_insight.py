"""Halftime insight on the Euro 2024 final (real data)."""

import pytest

from scoutiq import store
from scoutiq.analytics.baseline import get_baseline
from scoutiq.analytics.scope import match_scope, team_scope
from scoutiq.analytics.team import team_metrics
from scoutiq.live import insight, service
from scoutiq.live.insight import halftime_insight
from scoutiq.live.providers import replay

FINAL = 3943043
SPAIN, ENGLAND = 772, 768

pytestmark = pytest.mark.data


def _spain_matches() -> list[int]:
    """Spain's Euro 2024 matches in the order they were played."""
    return [r["match_id"] for r in store.fetch_dicts(
        """SELECT match_id FROM matches WHERE competition_id = 55 AND season_id = 282
           AND (home_team_id = 772 OR away_team_id = 772) ORDER BY match_date, kick_off""")]


def test_first_half_summary_of_the_final(euro):
    half = replay.summary(FINAL, replay.match_clock(FINAL).t1)
    shots = {team: [s for s in half["shots"] if s["team_id"] == team] for team in (SPAIN, ENGLAND)}
    assert len(shots[SPAIN]) == 5 and sum(s["xg"] for s in shots[SPAIN]) == pytest.approx(0.34, abs=0.005)
    assert len(shots[ENGLAND]) == 3 and sum(s["xg"] for s in shots[ENGLAND]) == pytest.approx(0.28, abs=0.005)
    now = team_metrics(match_scope(FINAL, max_period=1))
    assert now[SPAIN]["pass_share"] == pytest.approx(68.7, abs=0.05)  # 327 passes to 149
    # the time-capped scope and the period-capped scope are the same first half
    spain = next(t for t in half["teams"] if t["team"]["id"] == SPAIN)
    by_key = {m["key"]: m["value"] for m in spain["metrics"]}
    assert by_key["pass_share"] == pytest.approx(now[SPAIN]["pass_share"])
    assert by_key["npxg_p90"] == pytest.approx(now[SPAIN]["npxg_p90"])


@pytest.mark.parametrize("team", [ENGLAND, SPAIN])
def test_insights_are_real_deviations_from_the_first_half(euro, team):
    result = halftime_insight(FINAL, team)
    items = result["insights"]
    assert result["reason"] is None and 0 < len(items) <= 3
    now = team_metrics(match_scope(FINAL, max_period=1))[team]
    usual = team_metrics(team_scope(team, *euro, max_period=1, exclude_match_ids=[FINAL]))[team]
    spread = get_baseline(*euro, max_period=1)
    for item in items:
        key = item["metric_key"]
        assert item["now"] == now[key]
        # the final was the last match, so every other match is an earlier one
        assert item["usual"] == pytest.approx(usual[key])
        score = (item["now"] - item["usual"]) / spread.sd(key)
        assert abs(score) >= 0.75 and item["score"] == pytest.approx(score)
        assert item["direction"] == ("up" if score > 0 else "down")
        assert "in this half against a usual" in item["text"]
        assert item["text"].endswith(insight.CLAUSES[key][1 if score > 0 else 2])
    assert [abs(i["score"]) for i in items] == sorted((abs(i["score"]) for i in items), reverse=True)


def test_too_few_earlier_matches_says_so(euro):
    # Spain's second match of the tournament has one earlier game
    ids = _spain_matches()
    assert halftime_insight(ids[1], SPAIN) == {
        "insights": [], "reason": "Not enough earlier matches to compare.", "earlier_matches": 1}
    assert halftime_insight(ids[2], SPAIN)["reason"] is None
    with pytest.raises(LookupError):
        halftime_insight(FINAL, 771)  # a team that did not play in it


def test_later_matches_are_not_part_of_usual(euro):
    """At half-time of a group match nobody has seen the knockout rounds yet."""
    ids = _spain_matches()
    third = ids[2]
    usual = team_metrics(team_scope(SPAIN, *euro, max_period=1, exclude_match_ids=ids[2:]))[SPAIN]
    assert usual["matches"] == 2
    for item in halftime_insight(third, SPAIN)["insights"]:
        assert item["usual"] == pytest.approx(usual[item["metric_key"]])


def test_not_available_before_half_time(euro, client):
    registry = service.reset()
    now = [1_800_000_000.0]
    registry.replay.clock = lambda: now[0]
    sid = client.post("/api/live/replay", json={"match_id": FINAL, "speed": 60}).json()["session_id"]
    now[0] += 40  # 40 match minutes
    early = client.get(f"/api/live/replay/{sid}/insight", params={"team_id": ENGLAND}).json()
    assert early["available"] is False and early["insights"] == []
    now[0] += 10  # into the half-time hold
    assert client.get(f"/api/live/matches/replay/{sid}").json()["status"] == "HT"
    held = client.get(f"/api/live/replay/{sid}/insight", params={"team_id": ENGLAND}).json()
    assert held["available"] is True and 0 < len(held["insights"]) <= 3
