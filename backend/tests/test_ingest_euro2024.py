"""Integration checks against ingested Euro 2024. Expected values as of 2026-11-13.

If StatsBomb revises the data, a small drift in the xG figure is acceptable; the counts should hold.
"""

import pytest

from scoutiq import store

pytestmark = pytest.mark.data

EURO = "competition_id = 55 AND season_id = 282"


def scalar(sql: str):
    return next(iter(store.fetch_dicts(sql)[0].values()))


def test_row_counts(euro):
    assert scalar(f"SELECT count(*) FROM matches WHERE {EURO}") == 51
    assert scalar(f"SELECT count(*) FROM events WHERE {EURO}") == 187_924
    assert scalar(f"SELECT count(DISTINCT event_id) FROM events WHERE {EURO}") == 187_924


def test_teams(euro):
    assert scalar(f"""SELECT count(DISTINCT t) FROM (
        SELECT home_team_id AS t FROM matches WHERE {EURO}
        UNION ALL SELECT away_team_id FROM matches WHERE {EURO})""") == 24


def test_shootouts(euro):
    rows = store.fetch_dicts(f"""
        SELECT home_team_name, away_team_name, home_score, away_score,
               shootout_home, shootout_away, decided_by
        FROM matches WHERE {EURO} AND max_period = 5 ORDER BY match_date""")
    assert [(r["home_team_name"], r["away_team_name"], r["home_score"], r["away_score"],
             r["shootout_home"], r["shootout_away"]) for r in rows] == [
        ("Portugal", "Slovenia", 0, 0, 3, 0),
        ("Portugal", "France", 0, 0, 3, 5),
        ("England", "Switzerland", 1, 1, 5, 3),
    ]
    assert {r["decided_by"] for r in rows} == {"penalties"}
    assert scalar(f"SELECT count(*) FROM matches WHERE {EURO} AND decided_by = 'penalties'") == 3
    # no shootout => both counts null
    assert scalar(f"""SELECT count(*) FROM matches WHERE {EURO} AND max_period < 5
                      AND (shootout_home IS NOT NULL OR shootout_away IS NOT NULL)""") == 0


def test_event_counts(euro):
    assert scalar(f"SELECT count(*) FROM events WHERE {EURO} AND type = 'Shot' AND period < 5") == 1316
    assert scalar(f"SELECT count(*) FROM events WHERE {EURO} AND card IS NOT NULL") == 232
    assert scalar(f"SELECT count(*) FROM events WHERE {EURO} AND type = 'Own Goal For'") == 10
    assert scalar(f"SELECT count(*) FROM events WHERE {EURO} AND type = 'Starting XI'") == 102
    assert scalar(f"SELECT count(*) FROM events WHERE {EURO} AND player_id IS NULL") == 864


def test_goals_reconcile_with_stored_score(euro):
    """Goals = shots with outcome Goal outside the shootout, plus Own Goal For rows."""
    mismatches = store.fetch_dicts(f"""
        WITH goals AS (
            SELECT match_id, team_id, count(*) AS n FROM events
            WHERE {EURO} AND ((type = 'Shot' AND outcome = 'Goal' AND period < 5) OR type = 'Own Goal For')
            GROUP BY match_id, team_id
        )
        SELECT m.match_id FROM matches m
        LEFT JOIN goals h ON h.match_id = m.match_id AND h.team_id = m.home_team_id
        LEFT JOIN goals a ON a.match_id = m.match_id AND a.team_id = m.away_team_id
        WHERE m.competition_id = 55 AND m.season_id = 282
          AND (coalesce(h.n, 0) <> m.home_score OR coalesce(a.n, 0) <> m.away_score)""")
    assert mismatches == []


def test_spain_xg(euro):
    xg = scalar(f"SELECT sum(shot_xg) FROM events WHERE {EURO} AND team_id = 772 AND period < 5")
    assert xg == pytest.approx(10.56, abs=0.05)


def test_coverage(euro):
    assert scalar(f"SELECT coverage FROM competitions WHERE {EURO}") == "full"


def test_lineups(euro):
    assert scalar(f"SELECT count(DISTINCT match_id) FROM lineups WHERE {EURO}") == 51
    assert scalar(f"SELECT count(*) FROM lineups WHERE {EURO} AND started") == 51 * 22
    assert scalar(f"SELECT count(*) FROM lineups WHERE {EURO} AND display_name IS NULL") == 0
