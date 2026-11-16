"""The normalised shape every live source is mapped to."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["SCHEDULED", "LIVE", "HT", "FT", "POSTPONED", "CANCELLED", "UNKNOWN"]
IncidentKind = Literal["goal", "own_goal", "penalty_goal", "yellow", "second_yellow", "red", "sub"]

IN_PLAY: frozenset[str] = frozenset({"LIVE", "HT"})


class TeamSide(BaseModel):
    name: str
    short_name: str | None = None
    # Goals in normal and extra time. Never includes shootout kicks: feeds disagree on that, and a
    # 0-0 decided 3-0 on penalties must not read 3-0.
    score: int | None = None


class Incident(BaseModel):
    minute_label: str  # "45+2'", "72'"
    sort_key: float  # minutes on a continuous clock
    kind: IncidentKind
    side: Literal["home", "away"]
    player: str | None = None
    detail: str | None = None  # e.g. the player who went off


class LiveMatch(BaseModel):
    provider: str
    match_id: str  # the provider's ID, as a string
    competition: str
    kickoff_utc: datetime | None  # None when the time is not fixed (or, for a replay, not UTC)
    status: Status
    minute_label: str | None
    home: TeamSide
    away: TeamSide
    shootout: tuple[int, int] | None = None
    incidents: list[Incident] = Field(default_factory=list)
    has_incidents: bool  # False when the provider or its free tier cannot supply them
    delayed: bool  # True when scores lag behind the match (football-data.org's free tier)
    stale: bool = False  # True when served from cache after a failed refresh
    fetched_at: datetime
    statsbomb_match_id: int | None = None  # set only by the replay provider
