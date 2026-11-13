"""Opponent analysis: profile, findings, players, charts and the deterministic report."""

from dataclasses import dataclass

from fastapi import APIRouter, Depends, HTTPException, Query

from ...analytics import charts
from ...analytics.baseline import get_baseline
from ...analytics.players import ATTRIBUTES, ATTRIBUTES_NOTE, player_table
from ...analytics.profile import build_profile
from ...analytics.scope import Scope, competition_scope, team_scope
from ...findings.engine import evaluate
from ...findings.report import build_report
from ...findings.rules import Finding

router = APIRouter()


@dataclass
class Sample:
    """The team sample every endpoint here accepts, resolved to a scope."""
    team_id: int
    scope: Scope


def sample(
    team_id: int,
    competition_id: int,
    season_id: int,
    last_n: int | None = Query(None, ge=1, description="only the most recent N matches"),
    venue: str | None = Query(None, pattern="^(home|away)$"),
    max_period: int = Query(4, ge=1, le=4, description="1 = first half only, 2 = regulation, 4 = all"),
) -> Sample:
    try:
        return Sample(team_id, team_scope(team_id, competition_id, season_id, last_n, venue, max_period))
    except LookupError as e:
        raise HTTPException(404, str(e)) from e


def _profile(s: Sample) -> dict:
    try:
        return build_profile(s.team_id, s.scope)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e


def _players(s: Sample) -> list[dict]:
    # Attributes describe the player over the whole competition-season, whatever the sample is.
    # Where there is no league to compare against, there are no attributes either.
    cid, sid = s.scope.competition_id, s.scope.season_id
    return player_table(s.scope, competition_scope(cid, sid) if get_baseline(cid, sid).valid else None)


def _findings(s: Sample, profile: dict) -> list[Finding]:
    return evaluate(profile, charts.formations(s.scope), _players(s))


@router.get("/teams/{team_id}/profile")
def get_profile(s: Sample = Depends(sample)) -> dict:
    return _profile(s)


@router.get("/teams/{team_id}/findings")
def get_findings(s: Sample = Depends(sample)) -> list[dict]:
    return [f.to_dict() for f in _findings(s, _profile(s))]


@router.get("/teams/{team_id}/players")
def get_players(s: Sample = Depends(sample)) -> dict:
    baseline = get_baseline(s.scope.competition_id, s.scope.season_id)
    return {
        "attributes_note": ATTRIBUTES_NOTE,
        "attributes_available": baseline.valid,
        "attributes_reason": baseline.reason,
        "attributes": [{"key": key, "label": label} for key, label, _ in ATTRIBUTES],
        "players": _players(s),
    }


@router.get("/teams/{team_id}/charts/{name}")
def get_chart(name: str, s: Sample = Depends(sample),
              side: str = Query("for", pattern="^(for|against)$", description="shots chart only")):
    if name not in charts.TEAM_CHARTS:
        raise HTTPException(404, f"Unknown chart '{name}'. Available: {', '.join(charts.TEAM_CHARTS)}")
    fn, params = charts.TEAM_CHARTS[name]
    return fn(s.scope, **({"side": side} if "side" in params else {}))


@router.get("/teams/{team_id}/report")
def get_report(s: Sample = Depends(sample)) -> dict:
    profile = _profile(s)
    return build_report(profile, _findings(s, profile))
