"""One match: both teams' metrics and the xG timeline, for any scope of that match.

The match page passes the whole match (or a ``max_period``); a replay passes a scope with
``max_t``, and gets the same payload as it stood at that moment.
"""

from . import charts
from .profile import metric_rows
from .scope import Scope
from .team import team_metrics


def match_summary(row: dict, scope: Scope) -> dict:
    """``row`` is the match's row (``MATCH_COLUMNS``); ``scope`` must be a scope of that match."""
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
    return {"match_id": row["match_id"], "max_period": scope.max_period, "minutes": minutes, "teams": teams,
            "xg_timeline": charts.xg_timeline(scope), "period_ends": charts.period_ends(scope)}
