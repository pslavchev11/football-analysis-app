"""Loads what the findings engine needs for a team sample. The engine itself stays pure."""

from ..analytics import charts
from ..analytics.baseline import get_baseline
from ..analytics.players import player_table
from ..analytics.scope import Scope, competition_scope
from .engine import evaluate
from .rules import Finding


def team_players(scope: Scope) -> list[dict]:
    # Attributes describe the player over the whole competition-season, whatever the sample is.
    # Where there is no league to compare against, there are no attributes either.
    cid, sid = scope.competition_id, scope.season_id
    return player_table(scope, competition_scope(cid, sid) if get_baseline(cid, sid).valid else None)


def team_findings(profile: dict, scope: Scope) -> list[Finding]:
    return evaluate(profile, charts.formations(scope), team_players(scope))
