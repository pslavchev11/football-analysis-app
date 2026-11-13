"""Player minutes, output and attributes against real Euro 2024 data."""

import pytest

from scoutiq.analytics.players import (
    ATTRIBUTES,
    MIN_ATTRIBUTE_MINUTES,
    PLAYER_MINUTES_CTES,
    competition_attributes,
    player_stats,
    player_table,
)
from scoutiq.analytics.scope import competition_scope, query, team_scope

pytestmark = pytest.mark.data

SPAIN = 772


@pytest.fixture
def scope(euro):
    return competition_scope(*euro)


def test_minutes_invariants(scope):
    stats = player_stats(scope)
    assert sum(p["starts"] for p in stats) == 1122  # 51 matches x 2 teams x 11
    assert all(p["mins"] > 0 for p in stats)

    # every player who appeared gets minutes
    appeared = query(scope, PLAYER_MINUTES_CTES + """
        SELECT count(*) AS appeared, count(pm.player_id) AS with_minutes
        FROM lineups l JOIN sample s ON s.match_id = l.match_id AND s.team_id = l.team_id
        LEFT JOIN player_minutes pm ON pm.match_id = l.match_id AND pm.player_id = l.player_id
        WHERE l.appeared""")[0]
    assert appeared["appeared"] == appeared["with_minutes"] > 1122

    # a team's player-minutes are 11 match lengths, less only for red cards
    ratios = query(scope, PLAYER_MINUTES_CTES + """
        SELECT pm.match_id, pm.team_id, sum(pm.mins) / any_value(ml.match_min) AS ratio
        FROM player_minutes pm JOIN match_len ml USING (match_id)
        GROUP BY 1, 2 ORDER BY ratio""")
    assert len(ratios) == 102
    assert ratios[0]["ratio"] == pytest.approx(10.19, abs=0.01)  # Czech Republic v Turkey, red card
    assert ratios[1]["ratio"] == pytest.approx(10.42, abs=0.01)  # Scotland v Germany, red card
    assert all(10.99 <= r["ratio"] <= 11.0001 for r in ratios[2:])


def test_top_expected_assists(scope):
    top = sorted(player_stats(scope), key=lambda p: -p["xa"])[:2]
    assert [(p["display_name"], round(p["xa"], 2)) for p in top] == [
        ("Lamine Yamal", 2.15), ("Cody Gakpo", 1.76)]


def test_attributes(euro, scope):
    minutes = {p["player_id"]: p["mins"] for p in player_stats(scope)}
    attributes = competition_attributes(scope)
    assert attributes
    keys = [key for key, _, _ in ATTRIBUTES]
    for player_id, rated in attributes.items():
        assert minutes[player_id] >= MIN_ATTRIBUTE_MINUTES
        assert list(rated) == keys
        for value in rated.values():
            assert value is None or (isinstance(value, int) and 1 <= value <= 20)
    assert any(v == 20 for rated in attributes.values() for v in rated.values())


def test_player_table(euro, scope):
    table = player_table(team_scope(SPAIN, *euro), scope)
    assert [p["mins"] for p in table] == sorted((p["mins"] for p in table), reverse=True)
    assert sum(p["starts"] for p in table) == 77
    competition_minutes = {p["player_id"]: p["mins"] for p in player_stats(scope)}
    for p in table:
        assert p["low_minutes"] == (p["attributes"] is None)
        if competition_minutes[p["player_id"]] < MIN_ATTRIBUTE_MINUTES:
            assert p["attributes"] is None and p["low_minutes"] is True
        assert p["position_group"] in {"GK", "CB", "FB", "CM", "AMW", "ST", None}
    yamal = next(p for p in table if p["display_name"] == "Lamine Yamal")
    assert yamal["position_group"] == "AMW" and yamal["attributes"]["creativity"] == 20
    assert yamal["totals"]["xa"] == pytest.approx(2.15, abs=0.01)
    assert yamal["per90"]["xa"] == pytest.approx(yamal["totals"]["xa"] * 90 / yamal["mins"])
    keeper = next(p for p in table if p["position_group"] == "GK")
    assert keeper["attributes"]["threat"] == 1  # zero npxG is not a top-of-group rating


def test_attributes_do_not_move_with_the_sample(euro, scope):
    full = {p["player_id"]: p for p in player_table(team_scope(SPAIN, *euro), scope)}
    last = player_table(team_scope(SPAIN, *euro, last_n=1), scope)
    assert 11 <= len(last) <= 17 and sum(p["starts"] for p in last) == 11
    for p in last:
        assert p["attributes"] == full[p["player_id"]]["attributes"]
        assert p["mins"] <= full[p["player_id"]]["mins"]
