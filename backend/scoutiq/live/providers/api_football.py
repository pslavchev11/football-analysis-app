"""API-Football v3: match detail on demand only.

The free plan allows 100 requests a day. One match polled every minute for two hours is 120, so
this provider is never polled: it has no fixture list, a 15-minute TTL and a 90-a-day budget, and
is only asked when the user opens a fixture by its ID.

NOT VERIFIED AGAINST A RECORDED RESPONSE. No key was available when this was written, so the
mapper follows the v3 documentation. Run ``python scripts/record_fixture.py api_football <id>``
with ``API_FOOTBALL_KEY`` set to record one and un-skip its tests.

From the documentation: ``GET /fixtures?id=`` returns ``{"errors": ..., "response": [fixture]}``
with ``events`` inline; the key travels in the ``x-apisports-key`` header; ``goals`` excludes
shootout kicks, which are in ``score.penalty``; a free plan answers 200 with
``errors.plan`` for seasons it does not include.
"""

from datetime import datetime
from typing import Any

from .. import settings
from ..cache import Cached, FetchError
from ..models import Incident, LiveMatch, TeamSide
from .base import MatchNotFound, NetworkProvider, ProviderError, as_int, parse_utc, utc

STATUS = {
    "TBD": "SCHEDULED", "NS": "SCHEDULED",
    "1H": "LIVE", "2H": "LIVE", "ET": "LIVE", "BT": "LIVE", "P": "LIVE", "LIVE": "LIVE", "INT": "LIVE",
    "HT": "HT",
    "FT": "FT", "AET": "FT", "PEN": "FT", "AWD": "FT", "WO": "FT",
    "PST": "POSTPONED", "SUSP": "POSTPONED", "ABD": "POSTPONED",
    "CANC": "CANCELLED",
}
NO_SEASON = "Free plan does not include the current season."
PROBE_TTL = 86400
PROBE_LEAGUE = 39  # Premier League: any league that is always in season will do


def map_status(value: Any) -> str:
    return STATUS.get(value, "UNKNOWN")


def _incident(event: dict, home_id: Any) -> Incident | None:
    kind_of, detail = event.get("type"), event.get("detail") or ""
    if kind_of == "Goal":
        if detail == "Missed Penalty":
            return None
        kind = "own_goal" if detail == "Own Goal" else "penalty_goal" if detail == "Penalty" else "goal"
    elif kind_of == "Card":
        kind = {"Yellow Card": "yellow", "Second Yellow card": "second_yellow", "Red Card": "red"}.get(detail)
        if kind is None:
            return None
    elif kind_of == "subst":
        kind = "sub"
    else:
        return None  # VAR decisions and anything new
    time = event.get("time") or {}
    minute, extra = as_int(time.get("elapsed")), as_int(time.get("extra"))
    player = (event.get("player") or {}).get("name")
    other = (event.get("assist") or {}).get("name")
    if kind == "sub":
        # For a substitution, `player` goes off and `assist` comes on.
        player, other = other, f"for {player}" if player else None
    else:
        other = None
    label = "" if minute is None else f"{minute}+{extra}'" if extra else f"{minute}'"
    return Incident(minute_label=label, sort_key=float((minute or 0) + (extra or 0) / 100), kind=kind,
                    side="home" if (event.get("team") or {}).get("id") == home_id else "away",
                    player=player, detail=other)


def map_match(raw: dict, fetched: Cached) -> LiveMatch:
    fixture, teams = raw["fixture"], raw["teams"]
    state = fixture.get("status") or {}
    status = map_status(state.get("short"))
    goals, penalty = raw.get("goals") or {}, (raw.get("score") or {}).get("penalty") or {}
    played = status in ("LIVE", "HT", "FT")
    shootout = None
    if status == "FT" and as_int(penalty.get("home")) is not None and as_int(penalty.get("away")) is not None:
        shootout = (as_int(penalty["home"]), as_int(penalty["away"]))
    home_id = teams["home"].get("id")
    events = raw.get("events")
    incidents = [i for e in events or [] if isinstance(e, dict) and (i := _incident(e, home_id))]
    elapsed = as_int(state.get("elapsed"))
    return LiveMatch(
        provider="api_football", match_id=str(fixture["id"]),
        competition=(raw.get("league") or {}).get("name") or "API-Football",
        kickoff_utc=parse_utc(fixture.get("date")), status=status,
        minute_label=f"{elapsed}'" if elapsed is not None and status == "LIVE" else None,
        home=TeamSide(name=teams["home"]["name"], score=as_int(goals.get("home")) if played else None),
        away=TeamSide(name=teams["away"]["name"], score=as_int(goals.get("away")) if played else None),
        shootout=shootout, incidents=sorted(incidents, key=lambda i: i.sort_key),
        has_incidents=events is not None, delayed=False, stale=fetched.stale,
        fetched_at=utc(fetched.fetched_at))


class ApiFootballProvider(NetworkProvider):
    name = "api_football"
    label = "API-Football"
    needs_key = True
    capabilities = frozenset({"incidents", "lineups"})  # no "fixtures": it is never listed or polled
    base_url = "https://v3.football.api-sports.io"

    def has_key(self) -> bool:
        return bool(settings.get("API_FOOTBALL_KEY"))

    def headers(self) -> dict[str, str]:
        return {"x-apisports-key": settings.get("API_FOOTBALL_KEY")}

    def _season_visible(self) -> bool | None:
        """Whether the plan can see the current season; None when that could not be checked.

        One request a day. A free plan that only reaches old seasons would otherwise spend its
        quota on answers that say so.
        """
        now = self.now()
        season = now.year if now.month >= 7 else now.year - 1
        try:
            body, _ = self.fetch_json(
                f"/fixtures?league={PROBE_LEAGUE}&season={season}&from={season}-08-01&to={season}-08-31",
                PROBE_TTL)
        except (FetchError, ProviderError):
            return None
        errors = body.get("errors") if isinstance(body, dict) else None
        if isinstance(errors, dict) and "plan" in errors:
            return False
        return None if errors else True

    def enabled(self) -> bool:
        return self.has_key() and self._season_visible() is not False

    def note(self) -> str | None:
        if not self.has_key():
            return "Set API_FOOTBALL_KEY for match detail on demand (free key, 100 requests a day)."
        if self._season_visible() is False:
            return NO_SEASON
        return self.degraded or "On demand only: open a fixture by its ID. Never polled."

    def list_matches(self, start_utc: datetime, end_utc: datetime) -> list[LiveMatch]:
        return []

    def _one(self, body: Any, fetched: Cached) -> LiveMatch:
        if not isinstance(body, dict):
            raise ProviderError(f"{self.label} sent a response in an unexpected shape")
        errors = body.get("errors")
        if errors:
            self.degraded = "The last request was refused."
            raise ProviderError(f"{self.label} refused the request (plan or quota)")
        matches = self.map_all(body.get("response"), lambda raw: map_match(raw, fetched))
        if not matches:
            raise MatchNotFound("API-Football has no such fixture")
        return matches[0]

    def get_match(self, match_id: str) -> LiveMatch:
        if not match_id.isdigit():
            raise MatchNotFound(f"{match_id} is not an API-Football fixture ID")
        body, fetched = self.fetch_json(f"/fixtures?id={match_id}", self.match_ttl(self._one))
        return self._one(body, fetched)
