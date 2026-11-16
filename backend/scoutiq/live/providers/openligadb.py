"""OpenLigaDB: the keyless real-world source (German leagues and the cup).

Written against recorded responses (``tests/fixtures/live/openligadb_*.json``), not from memory.
What the recordings show and the mapper relies on:

- there is no query by date, only by season and by matchday, so the season response is the index
  that says which matchdays a date range touches;
- ``matchResults`` holds half-time (type 1), the result after 90 minutes (2), after extra time (3)
  and after penalties (5). The penalties entry is cumulative: 3-3 decided 6-5 on penalties is
  stored as 9-8;
- shootout kicks are ordinary entries in ``goals`` with running totals that carry on from the
  match score. Summing goals would print 9-8 for that 3-3;
- ``goals`` is not ordered, ``matchMinute`` can be null, and ``scoringTeamId`` is unreliable for
  own goals, so the side that scored is read from which running total went up;
- ``isOvertime`` marks stoppage time, not extra time.

The data is entered by volunteers: a match can be over while ``matchIsFinished`` is still false.
"""

from datetime import datetime, timedelta
from typing import Any

from ..cache import Cached
from ..models import Incident, LiveMatch, TeamSide
from .base import MatchNotFound, NetworkProvider, NotFound, as_int, in_range, parse_utc, utc

LEAGUES = ("bl1", "bl2", "dfb")
SEASON_TTL = 6 * 3600
# With no finished flag this long after kick-off, the match is over and nobody has closed it.
ASSUME_OVER = timedelta(hours=3)

AFTER_90, AFTER_EXTRA_TIME, AFTER_PENALTIES = 2, 3, 5


def _result(raw: dict, type_id: int) -> tuple[int, int] | None:
    for entry in raw.get("matchResults") or []:
        if entry.get("resultTypeID") == type_id:
            home, away = as_int(entry.get("pointsTeam1")), as_int(entry.get("pointsTeam2"))
            if home is not None and away is not None:
                return home, away
    return None


def _status(finished: bool, kickoff: datetime | None, now: datetime) -> str:
    if finished:
        return "FT"
    if kickoff is None or kickoff > now:
        return "SCHEDULED"
    return "LIVE" if now - kickoff < ASSUME_OVER else "UNKNOWN"


def map_match(raw: dict, now: datetime, fetched: Cached) -> LiveMatch:
    kickoff = parse_utc(raw.get("matchDateTimeUTC"))
    status = _status(bool(raw.get("matchIsFinished")), kickoff, now)

    extra_time = _result(raw, AFTER_EXTRA_TIME)
    final = extra_time or _result(raw, AFTER_90)
    penalties = _result(raw, AFTER_PENALTIES)
    goals = sorted(
        (g for g in raw.get("goals") or []
         if as_int(g.get("scoreTeam1")) is not None and as_int(g.get("scoreTeam2")) is not None),
        key=lambda g: g["scoreTeam1"] + g["scoreTeam2"])
    cap = extra_time or (final if penalties is not None else None)
    if cap is not None:
        # Everything past the score after extra time is a shootout kick.
        goals = [g for g in goals if g["scoreTeam1"] + g["scoreTeam2"] <= sum(cap)]

    incidents = []
    previous = (0, 0)
    for goal in goals:
        current = (goal["scoreTeam1"], goal["scoreTeam2"])
        side = "home" if current[0] > previous[0] else "away"
        previous = current
        minute = as_int(goal.get("matchMinute"))
        kind = "own_goal" if goal.get("isOwnGoal") else "penalty_goal" if goal.get("isPenalty") else "goal"
        incidents.append(Incident(
            minute_label=f"{minute}'" if minute is not None else "", sort_key=float(minute or 0),
            kind=kind, side=side, player=goal.get("goalGetterName") or None))

    if status == "FT":
        score = final or (previous if goals else None)
    elif status in ("LIVE", "UNKNOWN"):
        score = previous  # running total of the goals entered so far; 0-0 when there are none
    else:
        score = None
    shootout = None
    if status == "FT" and final is not None and penalties is not None:
        shootout = (penalties[0] - final[0], penalties[1] - final[1])

    home, away = raw["team1"], raw["team2"]
    return LiveMatch(
        provider="openligadb", match_id=str(raw["matchID"]),
        competition=raw.get("leagueName") or "OpenLigaDB", kickoff_utc=kickoff, status=status,
        minute_label=None,  # the feed has no match clock
        home=TeamSide(name=home["teamName"], short_name=home.get("shortName") or None,
                      score=score[0] if score else None),
        away=TeamSide(name=away["teamName"], short_name=away.get("shortName") or None,
                      score=score[1] if score else None),
        shootout=shootout, incidents=incidents, has_incidents=True, delayed=False,
        stale=fetched.stale, fetched_at=utc(fetched.fetched_at))


def season_of(moment: datetime) -> int:
    """OpenLigaDB names a season by its starting year: 2026 is 2026/27."""
    return moment.year if moment.month >= 7 else moment.year - 1


class OpenLigaDBProvider(NetworkProvider):
    name = "openligadb"
    label = "OpenLigaDB"
    needs_key = False
    capabilities = frozenset({"fixtures", "live_scores", "incidents"})
    base_url = "https://api.openligadb.de"

    def note(self) -> str | None:
        return self.degraded or "German leagues and cup. Entered by volunteers, so updates can lag."

    def _map(self, raw_matches: Any, fetched: Cached) -> list[LiveMatch]:
        now = self.now()
        return self.map_all(raw_matches, lambda raw: map_match(raw, now, fetched))

    def _in_range(self, start_utc: datetime, end_utc: datetime):
        def parse(raw_matches: Any, fetched: Cached) -> list[LiveMatch]:
            return [m for m in self._map(raw_matches, fetched)
                    if in_range(m, start_utc, end_utc, keep_unscheduled=False)]
        return parse

    def list_matches(self, start_utc: datetime, end_utc: datetime) -> list[LiveMatch]:
        seasons = sorted({season_of(start_utc), season_of(end_utc)})
        found: dict[str, LiveMatch] = {}
        for league in LEAGUES:
            for season in seasons:
                raw_season, fetched = self.fetch_json(f"/getmatchdata/{league}/{season}", SEASON_TTL)
                matchdays = sorted({
                    raw["group"]["groupOrderID"] for raw in self.expect_list(raw_season)
                    if isinstance(raw, dict) and isinstance(raw.get("group"), dict)
                    and (k := parse_utc(raw.get("matchDateTimeUTC"))) is not None
                    and start_utc <= k < end_utc and raw["group"].get("groupOrderID") is not None})
                # The season response dates the matchdays; the matchday response is the one that
                # is refreshed, at a rate that follows what is being played in it.
                parse = self._in_range(start_utc, end_utc)
                for matchday in matchdays:
                    raw_day, fetched = self.fetch_json(
                        f"/getmatchdata/{league}/{season}/{matchday}", self.list_ttl(parse, end_utc))
                    found |= {m.match_id: m for m in parse(raw_day, fetched)}
        return list(found.values())

    def get_match(self, match_id: str) -> LiveMatch:
        if not match_id.isdigit():
            raise MatchNotFound(f"{match_id} is not an OpenLigaDB match ID")

        try:
            raw, fetched = self.fetch_json(
                f"/getmatchdata/{match_id}",
                self.match_ttl(lambda body, cached: map_match(body, self.now(), cached)))
        except NotFound:
            raise MatchNotFound(f"OpenLigaDB has no match {match_id}") from None
        matches = self._map([raw], fetched)
        if not matches:
            raise MatchNotFound(f"OpenLigaDB match {match_id} could not be read")
        return matches[0]
