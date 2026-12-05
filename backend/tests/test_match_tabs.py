"""The match page's tabs: box score, pressing, players and shots for one match.

The offline tests run on the mini match plus a short, hand-authored passage of play (below), so
every expected number can be counted by hand. The ``data`` tests check invariants on the final.
"""

import json

import pytest

from scoutiq import config, store
from scoutiq.analytics.match_tabs import (
    BIG_CHANCE_XG,
    match_players,
    match_pressing,
    match_shots,
    match_stats,
)
from scoutiq.analytics.scope import match_scope
from scoutiq.analytics.team import team_metrics
from scoutiq.api.routers.matches import _match_row
from scoutiq.ingest.build import build_competition_season

from .conftest import MINI, MINI_MATCH_ID

NF, RS = 9001, 9002  # Northfield (home), Riverside (away)


def _event(index, clock, kind, team, player, possession, possession_team, location=None, **detail):
    """One StatsBomb-shaped event in period 1 at ``clock`` ("MM:SS")."""
    minute, second = (int(p) for p in clock.split(":"))
    e = {
        "id": f"00000000-0000-4000-8000-{index:012d}", "index": index, "period": 1,
        "timestamp": f"00:{minute:02d}:{second:02d}.000", "minute": minute, "second": second,
        "type": {"id": 0, "name": kind}, "possession": possession,
        "possession_team": {"id": possession_team, "name": "x"},
        "play_pattern": {"id": 1, "name": "Regular Play"},
        "team": {"id": team, "name": "x"}, "player": {"id": player, "name": "x"}, "duration": 0.5,
    }
    if location:
        e["location"] = location
    e.update(detail)
    return e


def _named(name):
    return {"id": 0, "name": name}


# Minutes 20 to 26 of the first half, inside the mini match's first period (which ends at 30:04.8),
# so period lengths and minutes played are the mini match's own.
EXTRA = [
    # Northfield possession 10: a progressive pass, a progressive carry, an incomplete pass.
    _event(101, "20:00", "Pass", NF, 108, 10, NF, [50.0, 40.0],
           **{"pass": {"end_location": [65.0, 40.0]}}),
    _event(102, "20:03", "Carry", NF, 109, 10, NF, [65.0, 40.0], carry={"end_location": [78.0, 35.0]}),
    _event(103, "20:05", "Pass", NF, 109, 10, NF, [85.0, 40.0],
           **{"pass": {"end_location": [100.0, 38.0], "outcome": _named("Incomplete")}}),
    # Riverside possession 11. Northfield presses high and recovers 3 seconds later (possession 12).
    _event(104, "20:06", "Pressure", NF, 107, 11, RS, [100.0, 30.0]),
    _event(105, "20:09", "Ball Recovery", NF, 108, 12, NF, [95.0, 35.0]),
    # Riverside press in midfield and win nothing within 5 seconds; a won tackle 10 seconds later
    # is a regain but too late to make the pressure successful.
    _event(106, "22:00", "Pressure", RS, 206, 12, NF, [70.0, 40.0]),
    _event(107, "22:10", "Duel", RS, 204, 12, NF, [30.0, 40.0],
           duel={"type": _named("Tackle"), "outcome": _named("Won")}),
    _event(108, "23:00", "Interception", RS, 206, 12, NF, [45.0, 20.0],
           interception={"outcome": _named("Lost In Play")}),
    # The assist and the goal: 0.42 xG, a big chance.
    _event(109, "24:00", "Pass", NF, 108, 12, NF, [90.0, 30.0],
           **{"pass": {"end_location": [105.0, 40.0], "goal_assist": True}}),
    _event(110, "24:02", "Shot", NF, 109, 12, NF, [105.0, 40.0],
           shot={"statsbomb_xg": 0.42, "end_location": [120.0, 40.0, 0.5], "outcome": _named("Goal"),
                 "type": _named("Open Play"), "body_part": _named("Right Foot"),
                 "key_pass_id": "00000000-0000-4000-8000-000000000109"}),
    # Riverside: a blocked shot and a missed penalty (a big chance by xG, not on target).
    _event(111, "25:00", "Shot", RS, 209, 13, RS, [100.0, 50.0],
           shot={"statsbomb_xg": 0.05, "end_location": [101.0, 50.0], "outcome": _named("Blocked"),
                 "type": _named("Open Play"), "body_part": _named("Left Foot")}),
    _event(112, "25:30", "Shot", RS, 209, 14, RS, [108.0, 40.0],
           shot={"statsbomb_xg": 0.7835, "end_location": [120.0, 47.0, 1.0], "outcome": _named("Off T"),
                 "type": _named("Penalty"), "body_part": _named("Right Foot")}),
    # A Northfield pressure recorded without a location: in the totals, in no third or cell.
    # Nothing is won within 5 seconds: the interception at 26:00 came before it.
    _event(114, "26:30", "Pressure", NF, 109, 14, RS),
    # Northfield win the ball deep.
    _event(113, "26:00", "Interception", NF, 108, 14, RS, [20.0, 40.0],
           interception={"outcome": _named("Won")}),
]


@pytest.fixture
def rich(mini_raw):
    """The mini match with EXTRA appended and the home score raised to match the new goal."""
    events_path = config.RAW_DIR / "events" / f"{MINI_MATCH_ID}.json"
    events = json.loads(events_path.read_text()) + EXTRA
    events_path.write_text(json.dumps(events))
    matches_path = config.RAW_DIR / "matches" / str(MINI[0]) / f"{MINI[1]}.json"
    matches = json.loads(matches_path.read_text())
    matches[0]["home_score"] = 2
    matches_path.write_text(json.dumps(matches))
    build_competition_season(*MINI)
    store.refresh_views()
    return _match_row(MINI_MATCH_ID), match_scope(MINI_MATCH_ID)


def by_side(payload):
    return {t["side"]: t for t in payload["teams"]}


def test_stats_box_score(rich):
    home, away = by_side(match_stats(*rich)).values()
    assert home["team"] == {"id": NF, "name": "Northfield"} and away["team"]["id"] == RS
    # an own goal plus the open-play goal; the shootout penalty (period 5) never counts
    assert (home["goals"], away["goals"]) == (2, 0)
    assert home["shots"] == 2 and home["shots_on_target"] == 2  # one saved, one scored
    assert home["xg"] == pytest.approx(0.137 + 0.42) and home["npxg"] == pytest.approx(0.557)
    assert home["big_chances"] == 1 and home["penalties"] == 0
    assert away["shots"] == 2 and away["shots_on_target"] == 0  # blocked, and a penalty off target
    assert away["xg"] == pytest.approx(0.8335) and away["npxg"] == pytest.approx(0.05)
    assert away["big_chances"] == 1 and away["penalties"] == 1  # a penalty is a big chance by xG
    # kick-off, switch, corner, three in EXTRA; four completed
    assert (home["passes"], home["passes_completed"]) == (6, 4)
    assert home["pass_accuracy"] == pytest.approx(400 / 6)
    assert home["pass_share"] == pytest.approx(100.0) and away["pass_share"] == pytest.approx(0.0)
    assert away["passes"] == 0 and away["pass_accuracy"] is None  # zero denominator: null, not 0


def test_pressing(rich):
    home, away = by_side(match_pressing(*rich)).values()
    # the high press that won the ball, and the unlocated one that did not
    assert home["pressures"] == 2 and home["successful_pressures"] == 1
    assert home["pressure_success_pct"] == pytest.approx(50.0)
    assert home["thirds"]["pressures"] == {"defensive": 0, "middle": 0, "final": 1}
    assert home["regains"] == 2 and home["high_regains"] == 1
    assert home["thirds"]["regains"] == {"defensive": 1, "middle": 0, "final": 1}

    # the mini match's counterpress at x 38 and the midfield press in EXTRA; neither won the ball
    assert away["pressures"] == 2 and away["successful_pressures"] == 0
    assert away["pressure_success_pct"] == pytest.approx(0.0) and away["counterpressures"] == 1
    assert away["thirds"]["pressures"] == {"defensive": 1, "middle": 1, "final": 0}
    assert away["regains"] == 2 and away["high_regains"] == 0  # a won tackle and an interception
    assert away["thirds"]["regains"] == {"defensive": 1, "middle": 1, "final": 0}

    grid = home["grids"]["pressures"]
    assert (grid["cols"], grid["rows"], len(grid["cells"])) == (12, 8, 96)
    assert sum(grid["cells"]) == 1 and grid["cells"][3 * 12 + 10] == 1  # x 100, y 30: row 3, col 10
    assert sum(home["thirds"]["pressures"].values()) == sum(grid["cells"]) == home["pressures"] - 1
    for team, kind in ((home, "regains"), (away, "pressures"), (away, "regains")):
        assert sum(team["grids"][kind]["cells"]) == team[kind] == sum(team["thirds"][kind].values())
    # PPDA is the team metric, not a second definition
    metrics = team_metrics(rich[1])
    assert home["ppda"] == metrics[NF]["ppda"] and away["ppda"] == metrics[RS]["ppda"]


def test_pressure_success_needs_the_window(mini_ingested):
    """The mini match alone: one pressure, and Riverside's next possession is minutes away."""
    (_, away) = match_pressing(_match_row(MINI_MATCH_ID), match_scope(MINI_MATCH_ID))["teams"]
    assert away["pressures"] == 1 and away["successful_pressures"] == 0
    home = match_pressing(_match_row(MINI_MATCH_ID), match_scope(MINI_MATCH_ID))["teams"][0]
    assert home["pressures"] == 0 and home["pressure_success_pct"] is None


def test_players(rich):
    home, away = by_side(match_players(*rich)).values()
    nf = {p["player_id"]: p for p in home["players"]}
    rs = {p["player_id"]: p for p in away["players"]}
    assert set(nf) == {101, 107, 108, 109, 114}  # the unused reserve did not play
    assert [p["started"] for p in home["players"]] == [True] * 4 + [False]  # starters first

    eight = nf[108]
    assert (eight["assists"], eight["key_passes"], eight["xa"]) == (1, 1, pytest.approx(0.42))
    assert eight["progressive_passes"] == 2  # 50 -> 65 and 90 -> 105; the switch was incomplete
    assert eight["interceptions"] == 1 and eight["regains"] == 2 and eight["tackles"] == 0
    assert (eight["passes"], eight["passes_completed"]) == (3, 2)
    assert eight["pass_accuracy"] == pytest.approx(200 / 3)

    nine = nf[109]
    assert (nine["goals"], nine["shots"], nine["shots_on_target"]) == (1, 2, 2)
    assert nine["xg"] == pytest.approx(0.557)  # the shootout penalty is not in it
    assert nine["progressive_carries"] == 1 and nine["progressive_passes"] == 0  # kick-off goes back
    assert nine["pressures"] == 1  # the unlocated one counts for the player too

    seven = nf[107]
    assert (seven["pressures"], seven["key_passes"], seven["xa"]) == (1, 1, pytest.approx(0.137))
    assert seven["mins"] == pytest.approx((1804.8 + 900) / 60)  # off at 60:00, first half 30:04.8
    assert nf[114]["mins"] == pytest.approx(nf[101]["mins"] - seven["mins"])
    assert nf[101]["passes"] == 0 and nf[101]["pass_accuracy"] is None

    assert rs[209]["xg"] == pytest.approx(0.8335) and rs[209]["npxg"] == pytest.approx(0.05)
    assert rs[209]["goals"] == 0
    assert rs[204]["tackles"] == 1 and rs[204]["goals"] == 0  # the own goal is nobody's goal
    assert (rs[206]["pressures"], rs[206]["interceptions"]) == (2, 1)


def test_shots(rich):
    shots = match_shots(rich[1])
    assert [s["player"] for s in shots] == ["Nine", "Nine", "Nine Striker", "Nine Striker"]
    assert all(s["period"] < 5 for s in shots)
    goal = shots[1]
    assert (goal["outcome"], goal["on_target"], goal["big_chance"]) == ("Goal", True, True)
    assert [s["big_chance"] for s in shots] == [False, True, False, True]
    assert [s["on_target"] for s in shots] == [True, True, False, False]
    assert all(s["big_chance"] == (s["xg"] >= BIG_CHANCE_XG) for s in shots)


def test_endpoints(rich, client):
    base = f"/api/matches/{MINI_MATCH_ID}"
    stats = client.get(f"{base}/stats").json()
    assert stats["big_chance_xg"] == BIG_CHANCE_XG and stats["teams"][1]["pass_accuracy"] is None
    assert client.get(f"{base}/pressing").json()["window_seconds"] == 5
    players = client.get(f"{base}/players").json()
    assert [len(t["players"]) for t in players["teams"]] == [5, 4]
    assert len(client.get(f"{base}/shots").json()) == 4
    for path in ("stats", "pressing", "players", "shots"):
        assert client.get(f"/api/matches/1/{path}").status_code == 404


# Real data: the Euro 2024 final, Spain 2-1 England.
FINAL, SPAIN, ENGLAND = 3943043, 772, 768


@pytest.fixture
def final(euro):
    return _match_row(FINAL), match_scope(FINAL)


@pytest.mark.data
def test_final_totals_agree(final):
    stats = by_side(match_stats(*final))
    assert (stats["home"]["goals"], stats["away"]["goals"]) == (2, 1)
    assert (stats["home"]["passes"], stats["away"]["passes"]) == (592, 323)
    assert stats["home"]["pass_share"] + stats["away"]["pass_share"] == pytest.approx(100)

    players = by_side(match_players(*final))
    shots = match_shots(final[1])
    for side, team_id in (("home", SPAIN), ("away", ENGLAND)):
        rows = players[side]["players"]
        mine = [s for s in shots if s["team_id"] == team_id]
        assert sum(p["goals"] for p in rows) == stats[side]["goals"]  # no own goals in the final
        assert sum(p["xg"] for p in rows) == pytest.approx(stats[side]["xg"])
        assert sum(p["shots"] for p in rows) == stats[side]["shots"] == len(mine)
        assert sum(p["passes"] for p in rows) == stats[side]["passes"]
        assert sum(s["big_chance"] for s in mine) == stats[side]["big_chances"]
        assert sum(s["on_target"] for s in mine) == stats[side]["shots_on_target"]
        starters = [p for p in rows if p["started"]]
        assert len(starters) == 11


@pytest.mark.data
def test_final_pressing_matches_team_metrics(final):
    pressing = by_side(match_pressing(*final))
    metrics = team_metrics(final[1])
    for side, team_id in (("home", SPAIN), ("away", ENGLAND)):
        p, m = pressing[side], metrics[team_id]
        assert p["ppda"] == pytest.approx(m["ppda"])
        assert p["pressures"] == pytest.approx(m["pressures_p90"] * m["mins"] / 90)
        assert p["high_regains"] == pytest.approx(m["high_regains_p90"] * m["mins"] / 90)
        assert 0 < p["successful_pressures"] < p["pressures"]
