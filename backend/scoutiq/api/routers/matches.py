"""Match detail and raw events."""

import json

from fastapi import APIRouter, HTTPException, Query

from ... import store
from ...analytics import charts
from ...analytics.profile import metric_rows
from ...analytics.scope import match_scope
from ...analytics.team import team_metrics
from ...ingest.schema import EVENT_SCHEMA
from ..shapes import MATCH_COLUMNS, match_json

router = APIRouter()

EVENT_COLUMNS = ", ".join(EVENT_SCHEMA.names)


def _match_row(match_id: int) -> dict:
    rows = store.fetch_dicts(f"SELECT {MATCH_COLUMNS} FROM matches WHERE match_id = ?", [match_id])
    if not rows:
        raise HTTPException(404, f"Match {match_id} not found")
    return rows[0]


@router.get("/matches/{match_id}")
def get_match(match_id: int) -> dict:
    row = _match_row(match_id)
    players = store.fetch_dicts(
        """
        SELECT team_id, player_id, player_name AS name, display_name, jersey_number, started,
               first_position AS position
        FROM lineups
        WHERE match_id = ? AND appeared
        ORDER BY started DESC, jersey_number, player_id
        """,
        [match_id],
    )
    lineups = {"home": [], "away": []}
    for p in players:
        side = "home" if p.pop("team_id") == row["home_team_id"] else "away"
        lineups[side].append(p)
    return {**match_json(row), "stadium": row["stadium"], "referee": row["referee"], "lineups": lineups}


@router.get("/matches/{match_id}/events")
def get_events(
    match_id: int,
    types: str | None = Query(None, description="comma-separated event type names, e.g. Shot,Pass"),
    team_id: int | None = None,
    period: int | None = None,
    limit: int = Query(5000, ge=1, le=10000),
) -> list[dict]:
    _match_row(match_id)  # 404 for unknown matches
    sql = f"SELECT {EVENT_COLUMNS} FROM events WHERE match_id = ?"
    params: list = [match_id]
    type_names = [t.strip() for t in (types or "").split(",") if t.strip()]
    if type_names:
        sql += f" AND type IN ({', '.join('?' * len(type_names))})"
        params += type_names
    if team_id is not None:
        sql += " AND team_id = ?"
        params.append(team_id)
    if period is not None:
        sql += " AND period = ?"
        params.append(period)
    sql += " ORDER BY idx LIMIT ?"  # idx is the only safe sort key: the clock overlaps between periods
    params.append(limit)
    rows = store.fetch_dicts(sql, params)
    for r in rows:
        if r["extra"] is not None:
            r["extra"] = json.loads(r["extra"])  # stored as a JSON string, served as an object
    return rows


@router.get("/matches/{match_id}/summary")
def get_summary(
    match_id: int,
    max_period: int = Query(4, ge=1, le=4, description="1 = first half only (halftime), 2 = regulation"),
) -> dict:
    """Both teams' metrics for this one match, plus the xG timeline. Shootouts never count."""
    row = _match_row(match_id)
    scope = match_scope(match_id, max_period)
    metrics = team_metrics(scope)
    teams = []
    for side in ("home", "away"):
        team_id = row[f"{side}_team_id"]
        values = metrics.get(team_id, {})
        teams.append({
            "side": side, "team": {"id": team_id, "name": row[f"{side}_team_name"]},
            "goals": values.get("goals"), "goals_against": values.get("goals_against"),
            "metrics": metric_rows(values),
        })
    minutes = next((v["mins"] for v in metrics.values()), None)
    return {"match_id": match_id, "max_period": max_period, "minutes": minutes, "teams": teams,
            "xg_timeline": charts.xg_timeline(scope), "period_ends": charts.period_ends(scope)}
