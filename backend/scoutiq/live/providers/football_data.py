"""football-data.org v4: the widest free coverage (twelve competitions), with delayed scores.

NOT VERIFIED AGAINST A RECORDED RESPONSE. No key was available when this was written, so the
mapper follows the v4 documentation. Run ``python scripts/record_fixture.py football_data`` with
``FOOTBALL_DATA_TOKEN`` set; the recorded-fixture tests then stop being skipped and will say
whether the documented shape holds.

From the documentation:

- ``GET /matches?dateFrom=YYYY-MM-DD&dateTo=YYYY-MM-DD`` returns every subscribed competition in
  one request; the key travels in the ``X-Auth-Token`` header, never in the URL;
- ``score.fullTime`` includes shootout kicks when ``score.duration`` is ``PENALTY_SHOOTOUT``, and
  ``score.penalties`` holds the kicks alone, so the match score is the difference;
- goals, bookings and substitutions are paid "deep data". They are mapped when present, and
  ``has_incidents`` is true only when the response actually carries them.

The free tier's scores lag behind the match, so everything from here is marked ``delayed``.
"""

from datetime import datetime, timedelta
from typing import Any

from .. import settings
from ..cache import Cached
from ..models import Incident, LiveMatch, TeamSide
from .base import MatchNotFound, NetworkProvider, NotFound, ProviderError, as_int, in_range, parse_utc, utc

STATUS = {
    "SCHEDULED": "SCHEDULED", "TIMED": "SCHEDULED",
    "IN_PLAY": "LIVE", "EXTRA_TIME": "LIVE", "PENALTY_SHOOTOUT": "LIVE",
    "PAUSED": "HT",
    "FINISHED": "FT", "AWARDED": "FT",
    "POSTPONED": "POSTPONED", "SUSPENDED": "POSTPONED",
    "CANCELLED": "CANCELLED",
}
_CARDS = {"YELLOW": "yellow", "YELLOW_RED": "second_yellow", "RED": "red"}
_GOALS = {"OWN": "own_goal", "PENALTY": "penalty_goal"}


def map_status(value: Any) -> str:
    return STATUS.get(value, "UNKNOWN")


def _pair(score: dict, key: str) -> tuple[int, int] | None:
    part = score.get(key) or {}
    home, away = as_int(part.get("home")), as_int(part.get("away"))
    return (home, away) if home is not None and away is not None else None


def _label(minute: int | None, injury: int | None = None) -> str:
    if minute is None:
        return ""
    return f"{minute}+{injury}'" if injury else f"{minute}'"


def _incidents(raw: dict, home_id: Any) -> list[Incident]:
    def side(team: Any) -> str:
        return "home" if isinstance(team, dict) and team.get("id") == home_id else "away"

    def name(person: Any) -> str | None:
        return person.get("name") if isinstance(person, dict) else None

    incidents = []
    for goal in raw.get("goals") or []:
        minute = as_int(goal.get("minute"))
        incidents.append(Incident(
            minute_label=_label(minute, as_int(goal.get("injuryTime"))), sort_key=float(minute or 0),
            kind=_GOALS.get(goal.get("type"), "goal"), side=side(goal.get("team")),
            player=name(goal.get("scorer"))))
    for booking in raw.get("bookings") or []:
        kind = _CARDS.get(booking.get("card"))
        if kind is None:
            continue
        minute = as_int(booking.get("minute"))
        incidents.append(Incident(minute_label=_label(minute), sort_key=float(minute or 0), kind=kind,
                                  side=side(booking.get("team")), player=name(booking.get("player"))))
    for sub in raw.get("substitutions") or []:
        minute = as_int(sub.get("minute"))
        off = name(sub.get("playerOut"))
        incidents.append(Incident(minute_label=_label(minute), sort_key=float(minute or 0), kind="sub",
                                  side=side(sub.get("team")), player=name(sub.get("playerIn")),
                                  detail=f"for {off}" if off else None))
    return sorted(incidents, key=lambda i: i.sort_key)


def map_match(raw: dict, fetched: Cached) -> LiveMatch:
    status = map_status(raw.get("status"))
    score = raw.get("score") or {}
    full, penalties = _pair(score, "fullTime"), _pair(score, "penalties")
    shootout = None
    if full is not None and penalties is not None and score.get("duration") == "PENALTY_SHOOTOUT":
        full = (full[0] - penalties[0], full[1] - penalties[1])
        shootout = penalties if status == "FT" else None
    if status in ("SCHEDULED", "POSTPONED", "CANCELLED"):
        full = None
    home, away = raw["homeTeam"], raw["awayTeam"]
    minute = as_int(raw.get("minute"))
    return LiveMatch(
        provider="football_data", match_id=str(raw["id"]),
        competition=(raw.get("competition") or {}).get("name") or "football-data.org",
        kickoff_utc=parse_utc(raw.get("utcDate")), status=status,
        minute_label=f"{minute}'" if minute is not None and status == "LIVE" else None,
        home=TeamSide(name=home.get("name") or "TBC", short_name=home.get("shortName") or home.get("tla"),
                      score=full[0] if full else None),
        away=TeamSide(name=away.get("name") or "TBC", short_name=away.get("shortName") or away.get("tla"),
                      score=full[1] if full else None),
        shootout=shootout, incidents=_incidents(raw, home.get("id")),
        has_incidents=any(raw.get(k) for k in ("goals", "bookings", "substitutions")),
        delayed=True, stale=fetched.stale, fetched_at=utc(fetched.fetched_at))


class FootballDataProvider(NetworkProvider):
    name = "football_data"
    label = "football-data.org"
    needs_key = True
    delayed = True
    capabilities = frozenset({"fixtures", "live_scores"})
    base_url = "https://api.football-data.org/v4"

    def enabled(self) -> bool:
        return bool(settings.get("FOOTBALL_DATA_TOKEN"))

    def note(self) -> str | None:
        if not self.enabled():
            return "Set FOOTBALL_DATA_TOKEN to add the major leagues (free key)."
        return self.degraded or "Free tier: scores are delayed; no goals or cards."

    def headers(self) -> dict[str, str]:
        return {"X-Auth-Token": settings.get("FOOTBALL_DATA_TOKEN")}

    def _matches(self, body: Any, fetched: Cached) -> list[LiveMatch]:
        if not isinstance(body, dict):
            raise ProviderError(f"{self.label} sent a response in an unexpected shape")
        return self.map_all(body.get("matches"), lambda raw: map_match(raw, fetched))

    def list_matches(self, start_utc: datetime, end_utc: datetime) -> list[LiveMatch]:
        def parse(body: Any, fetched: Cached) -> list[LiveMatch]:
            return [m for m in self._matches(body, fetched)
                    if in_range(m, start_utc, end_utc, keep_unscheduled=True)]

        # The API takes dates, not instants: ask for every date the range touches (one more day
        # in case dateTo is exclusive) and keep what falls inside it.
        date_from = start_utc.date().isoformat()
        date_to = (end_utc.date() + timedelta(days=1)).isoformat()
        body, fetched = self.fetch_json(f"/matches?dateFrom={date_from}&dateTo={date_to}",
                                        self.list_ttl(parse, end_utc))
        return parse(body, fetched)

    def get_match(self, match_id: str) -> LiveMatch:
        if not match_id.isdigit():
            raise MatchNotFound(f"{match_id} is not a football-data.org match ID")
        try:
            body, fetched = self.fetch_json(f"/matches/{match_id}", self.match_ttl(map_match))
        except NotFound:
            raise MatchNotFound(f"football-data.org has no match {match_id}") from None
        matches = self.map_all([body], lambda raw: map_match(raw, fetched))
        if not matches:
            raise MatchNotFound(f"football-data.org match {match_id} could not be read")
        return matches[0]
