"""ESPN's site API: off unless ``SCOUTIQ_ENABLE_ESPN=1``.

It is unofficial and undocumented, and can change or disappear without notice, so every read is
defensive and any surprise marks the provider degraded instead of failing. Written against
recorded responses (``tests/fixtures/live/espn_*.json``). What they show:

- ``/soccer/{league}/scoreboard?dates=YYYYMMDD`` takes one date; a range is refused;
- ``competitors[].score`` is a string and excludes shootout kicks, which are in ``shootoutScore``;
- ``details`` carries goals and cards (no substitutions); shootout kicks are in it too, flagged
  ``shootout``, with the clock stuck at 120';
- the clock reads ``90'+5'``.

There is no cheap single-match endpoint, so a match ID is ``{league}-{YYYYMMDD}-{event id}`` and
a single match is read from the same cached scoreboard as the list.
"""

import re
from datetime import datetime, timedelta
from typing import Any

from .. import settings
from ..cache import Cached
from ..models import Incident, LiveMatch, TeamSide
from .base import MatchNotFound, NetworkProvider, ProviderError, as_int, in_range, parse_utc, utc

LEAGUES = ("eng.1", "esp.1", "ita.1", "fra.1")  # two dates x four leagues stays inside 10 a minute
_ID = re.compile(r"^([a-z]+\.[a-z0-9.]+)-(\d{8})-(\d+)$")

_BY_NAME = {
    "STATUS_HALFTIME": "HT", "STATUS_POSTPONED": "POSTPONED", "STATUS_SUSPENDED": "POSTPONED",
    "STATUS_DELAYED": "POSTPONED", "STATUS_CANCELED": "CANCELLED", "STATUS_ABANDONED": "CANCELLED",
}
_BY_STATE = {"pre": "SCHEDULED", "in": "LIVE", "post": "FT"}


def map_status(status_type: Any) -> str:
    if not isinstance(status_type, dict):
        return "UNKNOWN"
    return _BY_NAME.get(status_type.get("name")) or _BY_STATE.get(status_type.get("state"), "UNKNOWN")


def _clock_label(display: Any) -> str:
    """``90'+5'`` -> ``90+5'``."""
    if not isinstance(display, str) or not display:
        return ""
    return display.replace("'", "") + "'"


def _incident(detail: dict, home_id: Any) -> Incident | None:
    if detail.get("shootout"):
        return None
    if detail.get("scoringPlay"):
        own, penalty = detail.get("ownGoal"), detail.get("penaltyKick")
        kind = "own_goal" if own else "penalty_goal" if penalty else "goal"
    elif detail.get("redCard"):
        kind = "red"
    elif detail.get("yellowCard"):
        kind = "yellow"
    else:
        return None
    clock = detail.get("clock") or {}
    athletes = detail.get("athletesInvolved") or [{}]
    seconds = clock.get("value")
    return Incident(
        minute_label=_clock_label(clock.get("displayValue")),
        sort_key=round(seconds / 60, 2) if isinstance(seconds, int | float) else 0.0, kind=kind,
        side="home" if (detail.get("team") or {}).get("id") == home_id else "away",
        player=athletes[0].get("displayName"))


def map_match(raw: dict, league: str, date: str, competition: str, fetched: Cached) -> LiveMatch:
    comp = raw["competitions"][0]
    sides = {c["homeAway"]: c for c in comp["competitors"]}
    home, away = sides["home"], sides["away"]
    state = comp.get("status") or raw.get("status") or {}
    status = map_status(state.get("type"))
    played = status in ("LIVE", "HT", "FT")
    shootout = None
    if status == "FT" and as_int(home.get("shootoutScore")) is not None \
            and as_int(away.get("shootoutScore")) is not None:
        shootout = (as_int(home["shootoutScore"]), as_int(away["shootoutScore"]))
    details = comp.get("details")
    incidents = [i for d in details or [] if isinstance(d, dict) and (i := _incident(d, home.get("id")))]

    def team(side: dict) -> TeamSide:
        info = side.get("team") or {}
        return TeamSide(name=info.get("displayName") or info.get("name") or "TBC",
                        short_name=info.get("shortDisplayName") or info.get("abbreviation"),
                        score=as_int(side.get("score")) if played else None)

    return LiveMatch(
        provider="espn", match_id=f"{league}-{date}-{raw['id']}", competition=competition,
        kickoff_utc=parse_utc(comp.get("date") or raw.get("date")), status=status,
        minute_label=_clock_label(state.get("displayClock")) if status == "LIVE" else None,
        home=team(home), away=team(away), shootout=shootout,
        incidents=sorted(incidents, key=lambda i: i.sort_key), has_incidents=details is not None,
        delayed=False, stale=fetched.stale, fetched_at=utc(fetched.fetched_at))


class EspnProvider(NetworkProvider):
    name = "espn"
    label = "ESPN"
    needs_key = False
    capabilities = frozenset({"fixtures", "live_scores", "incidents"})
    base_url = "https://site.api.espn.com/apis/site/v2/sports/soccer"

    def enabled(self) -> bool:
        return settings.flag("SCOUTIQ_ENABLE_ESPN")

    def note(self) -> str | None:
        if not self.enabled():
            return "Unofficial source, off by default. Set SCOUTIQ_ENABLE_ESPN=1 to try it."
        return self.degraded or "Unofficial source: it can change or stop without notice."

    def _board(self, league: str, date: str):
        def parse(body: Any, fetched: Cached) -> list[LiveMatch]:
            if not isinstance(body, dict):
                self.degraded = "The response did not look as expected."
                raise ProviderError("ESPN sent a response in an unexpected shape")
            leagues = body.get("leagues")
            name = league
            if isinstance(leagues, list) and leagues and isinstance(leagues[0], dict):
                name = leagues[0].get("name") or league
            return self.map_all(body.get("events"), lambda raw: map_match(raw, league, date, name, fetched))
        return parse

    def list_matches(self, start_utc: datetime, end_utc: datetime) -> list[LiveMatch]:
        dates, day = [], start_utc.date()
        while day <= end_utc.date() and len(dates) < 3:
            dates.append(day.strftime("%Y%m%d"))
            day += timedelta(days=1)
        found: dict[str, LiveMatch] = {}
        for league in LEAGUES:
            for date in dates:
                parse = self._board(league, date)

                def in_window(body: Any, fetched: Cached, parse=parse) -> list[LiveMatch]:
                    return [m for m in parse(body, fetched)
                            if in_range(m, start_utc, end_utc, keep_unscheduled=True)]

                body, fetched = self.fetch_json(f"/{league}/scoreboard?dates={date}",
                                                self.list_ttl(in_window, end_utc))
                for match in in_window(body, fetched):
                    # A late kick-off is filed under both dates; the event ID is what identifies it.
                    found.setdefault(match.match_id.rsplit("-", 1)[1], match)
        return list(found.values())

    def get_match(self, match_id: str) -> LiveMatch:
        parts = _ID.match(match_id)
        if not parts:
            raise MatchNotFound(f"{match_id} is not an ESPN match ID")
        league, date, _ = parts.groups()
        parse = self._board(league, date)

        def one(body: Any, fetched: Cached) -> LiveMatch:
            for match in parse(body, fetched):
                if match.match_id == match_id:
                    return match
            raise MatchNotFound(f"ESPN has no match {match_id}")

        body, fetched = self.fetch_json(f"/{league}/scoreboard?dates={date}", self.match_ttl(one))
        return one(body, fetched)
