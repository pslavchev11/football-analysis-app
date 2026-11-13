"""Team metrics, set pieces, baseline and scopes against real Euro 2024 numbers."""

import pytest

from scoutiq.analytics import charts
from scoutiq.analytics.baseline import get_baseline
from scoutiq.analytics.scope import competition_scope, match_scope, query, team_scope
from scoutiq.analytics.team import METRIC_KEYS, team_metrics

pytestmark = pytest.mark.data

SPAIN, ENGLAND, AUSTRIA, SLOVENIA, PORTUGAL, TURKEY = 772, 768, 915, 944, 780, 909
FINAL = 3943043  # Spain v England


@pytest.fixture
def competition(euro):
    return team_metrics(competition_scope(*euro))


def near(value, expected, tol=0.02):
    return value == pytest.approx(expected, abs=tol)


def test_spain_full_sample(euro):
    scope = team_scope(SPAIN, *euro)
    assert len(scope.pairs) == 7
    m = team_metrics(scope)
    assert list(m) == [SPAIN]  # a team scope yields only that team
    m = m[SPAIN]
    assert m["matches"] == 7 and near(m["mins"], 715.1, 0.2)
    assert (m["goals"], m["goals_against"]) == (15, 4)
    expected = {
        "npxg_p90": 1.33, "npxga_p90": 0.71, "shots_p90": 15.48, "pass_share": 58.15,
        "pass_completion": 87.86, "field_tilt": 67.50, "ppda": 11.04, "high_regains_p90": 17.24,
        "pressures_p90": 141.72, "goal_kick_long_pct": 47.06, "crosses_p90": 10.82,
        "forward_pass_pct": 28.07, "entries_left_pct": 46.47, "entries_centre_pct": 19.50,
        "entries_right_pct": 34.02,
    }
    for key, value in expected.items():
        assert near(m[key], value), key
    assert set(METRIC_KEYS) <= set(m)


def test_england_uses_real_minutes(euro):
    m = team_metrics(team_scope(ENGLAND, *euro))[ENGLAND]
    assert m["matches"] == 7 and near(m["mins"], 736.9, 0.2)  # two extra times: not 7 * 90
    assert (m["goals"], m["goals_against"]) == (8, 6)
    assert near(m["npxg_p90"], 0.71) and near(m["ppda"], 17.68)
    assert near(m["goal_kick_long_pct"], 71.15) and near(m["entries_right_pct"], 48.12)


def test_team_scope_equals_its_row_in_the_competition_scope(euro, competition):
    alone = team_metrics(team_scope(SPAIN, *euro))[SPAIN]
    assert alone == pytest.approx(competition[SPAIN])


def test_competition_checks(competition):
    assert len(competition) == 24
    by_ppda = sorted(competition, key=lambda t: competition[t]["ppda"])
    assert by_ppda[0] == AUSTRIA and near(competition[AUSTRIA]["ppda"], 10.09)
    assert by_ppda[-1] == SLOVENIA and near(competition[SLOVENIA]["ppda"], 24.00)
    assert sum(m["goals"] for m in competition.values()) == 117  # shootout kicks never count
    assert sum(m["goals_against"] for m in competition.values()) == 117


def test_set_piece_ranking(competition):
    top = sorted(competition, key=lambda t: -competition[t]["sp_xg"])[:3]
    assert top == [PORTUGAL, TURKEY, SPAIN]
    got = [(competition[t]["sp_shots"], round(competition[t]["sp_xg"], 2)) for t in top]
    assert got == [(27, 2.54), (19, 2.05), (21, 1.99)]
    # every set-piece shot for one team is a set-piece shot against another
    assert sum(m["sp_shots"] for m in competition.values()) == sum(
        m["sp_shots_against"] for m in competition.values())
    spain = competition[SPAIN]
    assert near(spain["sp_xg_p90"], spain["sp_xg"] * 90 / spain["mins"], 1e-9)


def test_baseline(euro):
    b = get_baseline(*euro)
    assert b.valid and b.n_teams == 24 and b.reason is None
    assert near(b.mean("npxg_p90"), 0.95, 0.05) and near(b.mean("ppda"), 15.75, 0.05)
    assert near(b.mean("field_tilt"), 47.58, 0.05)
    assert near(b.sd("ppda"), 3.52) and near(b.sd("field_tilt"), 14.78)
    assert b.rank("ppda", 24.00) == 1 and b.rank("ppda", 10.0) == 25 and b.of("ppda") == 24
    austria = team_metrics(team_scope(AUSTRIA, *euro))[AUSTRIA]["ppda"]
    assert b.rank("ppda", austria) == 24 and b.z("ppda", austria) < -1.5
    assert get_baseline(*euro) is b  # cached
    first_half = get_baseline(*euro, max_period=1)
    assert first_half is not b and first_half.mean("npxg_p90") != b.mean("npxg_p90")


def test_last_n_takes_the_latest_matches(euro, client):
    scope = team_scope(SPAIN, *euro, last_n=3)
    stages = {m["match_id"]: m["stage"] for m in client.get("/api/competitions/55/282/matches").json()}
    assert [stages[m] for m in scope.match_ids] == ["Final", "Semi-finals", "Quarter-finals"]
    assert scope.match_ids[0] == FINAL
    assert team_metrics(scope)[SPAIN]["matches"] == 3


def test_venue_filter(euro):
    home = team_scope(SPAIN, *euro, venue="home").match_ids
    away = team_scope(SPAIN, *euro, venue="away").match_ids
    assert len(home) + len(away) == 7 and not set(home) & set(away)


def test_first_half_only(euro):
    scope = team_scope(SPAIN, *euro, max_period=1)
    lengths = query(scope, "SELECT match_min FROM match_len")
    assert len(lengths) == 7 and all(45.0 <= r["match_min"] <= 50.9 for r in lengths)
    assert near(team_metrics(scope)[SPAIN]["mins"], 329.7, 0.5)
    assert query(scope, "SELECT max(period) AS p FROM ev")[0]["p"] == 1


def test_ev_never_contains_shootouts(euro):
    scope = match_scope(3941020)  # Portugal v Slovenia, decided on penalties
    assert query(scope, "SELECT max(period) AS p, count(*) FILTER (WHERE period = 5) AS n FROM ev") == [
        {"p": 4, "n": 0}]
    m = team_metrics(scope)
    assert sorted(v["goals"] for v in m.values()) == [0, 0]  # 0-0 after extra time


def test_scope_errors(euro):
    with pytest.raises(LookupError):
        team_scope(99999, *euro)
    with pytest.raises(LookupError):
        competition_scope(1, 1)
    with pytest.raises(LookupError):
        match_scope(1)
    with pytest.raises(ValueError):
        team_scope(SPAIN, *euro, venue="neutral")
    with pytest.raises(ValueError):
        team_scope(SPAIN, *euro, max_period=5)


# --- charts -----------------------------------------------------------------------------------


def test_shot_charts(euro):
    scope = team_scope(SPAIN, *euro)
    shots_for = charts.shots(scope, "for")
    assert all(s["team_id"] == SPAIN and s["period"] < 5 for s in shots_for)
    assert sum(s["outcome"] == "Goal" for s in shots_for) == 15 - 1  # one of Spain's 15 was an own goal
    assert sum(s["set_piece"] for s in shots_for) == 21
    assert all(s["player"] for s in shots_for)
    against = charts.shots(scope, "against")
    assert against and all(s["team_id"] != SPAIN for s in against)
    assert sum(s["set_piece"] for s in against) == 16
    england = charts.shots(team_scope(ENGLAND, *euro))
    assert sum(s["sub_type"] == "Penalty" for s in england) == 1  # included, flagged by sub_type


def test_pressure_grid(euro):
    grid = charts.pressure_grid(team_scope(SPAIN, *euro))
    assert (grid["cols"], grid["rows"], len(grid["cells"])) == (12, 8, 96)
    assert near(sum(grid["cells"]), 141.72, 0.05)  # the cells add up to pressures per 90


def test_pass_network(euro):
    net = charts.pass_network(team_scope(SPAIN, *euro))
    assert net["edges"][0] == {"source": "Left Center Back", "target": "Right Center Back", "count": 112}
    assert all(e["count"] >= 21 for e in net["edges"])  # 3 per match over 7 matches
    positions = {n["position"] for n in net["nodes"]}
    assert "Substitute" not in positions and len(positions) < 20  # keyed by position, not player
    assert all(0 <= n["x"] <= 120 and 0 <= n["y"] <= 80 for n in net["nodes"])


def test_entries_chart_matches_the_metrics(euro):
    scope = team_scope(SPAIN, *euro)
    chart, m = charts.entries(scope), team_metrics(scope)[SPAIN]
    assert {k: v["count"] for k, v in chart.items()} == {"left": 224, "centre": 94, "right": 164}
    assert chart["left"]["pct"] == m["entries_left_pct"]


def test_formations(euro):
    spain = charts.formations(team_scope(SPAIN, *euro))
    assert spain["formations"] == [{"formation": "4-2-3-1", "starts": 5}, {"formation": "4-3-3", "starts": 2}]
    england = charts.formations(team_scope(ENGLAND, *euro))
    assert england["formations"] == [{"formation": "4-2-3-1", "starts": 5},
                                     {"formation": "3-4-2-1", "starts": 2}]
    assert all(s["from"] != s["to"] for s in spain["shifts"] + england["shifts"])
    # Portugal v Slovenia: every Tactical Shift row repeated the formation, so none is reported
    assert charts.formations(match_scope(3941020))["shifts"] == []


def test_xg_timeline(euro):
    spain, england = charts.xg_timeline(match_scope(FINAL))
    assert (spain["team_id"], england["team_id"]) == (SPAIN, ENGLAND)
    for series in (spain, england):
        cumulative = [p["xg_cum"] for p in series["points"]]
        assert cumulative == sorted(cumulative)
        assert [p["t_min"] for p in series["points"]] == sorted(p["t_min"] for p in series["points"])
    assert [p["player"] for p in spain["points"] if p["goal"]] == ["Nico Williams", "Mikel Oyarzabal"]
    assert [p["player"] for p in england["points"] if p["goal"]] == ["Cole Palmer"]
    # the second half continues the clock instead of restarting at 45:00
    assert next(p["t_min"] for p in spain["points"] if p["goal"]) > 47
    first_half = charts.xg_timeline(match_scope(FINAL, max_period=1))
    assert all(p["period"] == 1 for series in first_half for p in series["points"])
