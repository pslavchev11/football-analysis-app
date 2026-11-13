"""Row -> JSON shapes shared by the routers."""

MATCH_COLUMNS = """match_id, match_date, kick_off, stage, match_week,
    home_team_id, home_team_name, home_score, away_team_id, away_team_name, away_score,
    decided_by, shootout_home, shootout_away, has_360, stadium, referee"""


def match_json(r: dict) -> dict:
    shootout = None
    if r["decided_by"] == "penalties":
        shootout = {"home": r["shootout_home"], "away": r["shootout_away"]}
    return {
        "match_id": r["match_id"], "date": r["match_date"], "kick_off": r["kick_off"],
        "stage": r["stage"], "match_week": r["match_week"],
        "home": {"id": r["home_team_id"], "name": r["home_team_name"], "score": r["home_score"]},
        "away": {"id": r["away_team_id"], "name": r["away_team_name"], "score": r["away_score"]},
        "decided_by": r["decided_by"], "shootout": shootout, "has_360": r["has_360"],
    }
