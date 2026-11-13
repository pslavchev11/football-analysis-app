"""A team's profile: every catalogue metric next to its competition baseline."""

from .. import store
from .baseline import Baseline, get_baseline
from .scope import Scope
from .team import METRICS, team_metrics


def confidence(matches: int) -> str:
    """Sample-size label that travels with every profile and finding; it is never hidden."""
    if matches >= 8:
        return "high"
    return "medium" if matches >= 4 else "low"


def team_name(team_id: int) -> str | None:
    rows = store.fetch_dicts(
        """
        SELECT name FROM (
            SELECT home_team_name AS name, match_date FROM matches WHERE home_team_id = $t
            UNION ALL
            SELECT away_team_name, match_date FROM matches WHERE away_team_id = $t)
        ORDER BY match_date DESC LIMIT 1""",
        {"t": team_id})
    return rows[0]["name"] if rows else None


def metric_rows(values: dict, baseline: Baseline | None = None) -> list[dict]:
    """Catalogue entries with the team's value and, when the baseline is valid, mean/sd/z/rank."""
    rows = []
    for m in METRICS:
        value = values.get(m["key"])
        row = {**m, "value": value}
        if baseline is not None:
            row |= {"mean": baseline.mean(m["key"]), "sd": baseline.sd(m["key"]),
                    "z": baseline.z(m["key"], value), "rank": baseline.rank(m["key"], value),
                    "of": baseline.of(m["key"])}
        rows.append(row)
    return rows


def build_profile(team_id: int, scope: Scope) -> dict:
    values = team_metrics(scope).get(team_id)
    if values is None:
        raise LookupError(f"Team {team_id} has no events in the selected matches")
    baseline = get_baseline(scope.competition_id, scope.season_id, scope.max_period)
    return {
        "team": {"id": team_id, "name": team_name(team_id)},
        "sample": {"matches": values["matches"], "minutes": values["mins"], "match_ids": scope.match_ids,
                   "confidence": confidence(values["matches"]), "max_period": scope.max_period},
        "baseline": {"valid": baseline.valid, "n_teams": baseline.n_teams, "reason": baseline.reason},
        "metrics": metric_rows(values, baseline),
        "record": {"goals": values["goals"], "goals_against": values["goals_against"]},
    }
