"""Catalogue: competitions, teams, matches of a competition-season."""

from fastapi import APIRouter, HTTPException

from ... import store
from ...analytics.baseline import get_baseline
from ...analytics.scope import competition_scope
from ...analytics.team import METRICS, team_metrics
from ..shapes import MATCH_COLUMNS, match_json

router = APIRouter()


def _season_exists(cid: int, sid: int) -> bool:
    return bool(store.fetch_dicts(
        "SELECT 1 FROM competitions WHERE competition_id = ? AND season_id = ?", [cid, sid]))


def _check_season(cid: int, sid: int) -> bool:
    """False when nothing is ingested at all (callers return []); 404 for an unknown pair."""
    if not store.data_ready():
        return False
    if not _season_exists(cid, sid):
        raise HTTPException(404, f"Competition-season ({cid}, {sid}) is not ingested")
    return True


@router.get("/competitions")
def list_competitions() -> list[dict]:
    return store.fetch_dicts("SELECT * FROM competitions ORDER BY competition_name, season_name")


@router.get("/competitions/{cid}/{sid}/teams")
def list_teams(cid: int, sid: int) -> list[dict]:
    if not _check_season(cid, sid):
        return []
    return store.fetch_dicts(
        """
        SELECT team_id, any_value(name) AS name, count(*) AS n_matches
        FROM (
            SELECT home_team_id AS team_id, home_team_name AS name FROM matches
            WHERE competition_id = $cid AND season_id = $sid
            UNION ALL
            SELECT away_team_id, away_team_name FROM matches
            WHERE competition_id = $cid AND season_id = $sid
        )
        GROUP BY team_id
        ORDER BY name, team_id
        """,
        {"cid": cid, "sid": sid},
    )


@router.get("/competitions/{cid}/{sid}/matches")
def list_matches(cid: int, sid: int, team_id: int | None = None) -> list[dict]:
    if not _check_season(cid, sid):
        return []
    sql = f"SELECT {MATCH_COLUMNS} FROM matches WHERE competition_id = ? AND season_id = ?"
    params = [cid, sid]
    if team_id is not None:
        sql += " AND (home_team_id = ? OR away_team_id = ?)"
        params += [team_id, team_id]
    sql += " ORDER BY match_date DESC, kick_off DESC, match_id DESC"
    return [match_json(r) for r in store.fetch_dicts(sql, params)]


@router.get("/competitions/{cid}/{sid}/table")
def competition_table(cid: int, sid: int) -> dict:
    """Every team with its record and metric values; the same computation the baseline holds."""
    if not _check_season(cid, sid):
        return {"metrics": METRICS, "baseline": {"valid": False, "n_teams": 0, "reason": None}, "teams": []}
    names = {t["team_id"]: t["name"] for t in list_teams(cid, sid)}
    baseline = get_baseline(cid, sid)
    values = team_metrics(competition_scope(cid, sid))
    teams = [{
        "team_id": team_id, "name": names.get(team_id), "matches": v["matches"],
        "goals": v["goals"], "goals_against": v["goals_against"],
        "values": {m["key"]: v.get(m["key"]) for m in METRICS},
    } for team_id, v in values.items()]
    teams.sort(key=lambda t: (t["name"] or "", t["team_id"]))
    return {"metrics": METRICS,
            "baseline": {"valid": baseline.valid, "n_teams": baseline.n_teams, "reason": baseline.reason},
            "teams": teams}
