"""Replay: an ingested StatsBomb match played back as if it were live.

Nothing runs in the background. A session is a row ``(session_id, match_id, started_at, speed)``
and "now" in match time is derived from the wall clock on every request, on the continuous clock
``t_abs`` of the analytics prelude. It is the only source here with event-level detail, so it
carries everything a real event feed would.
"""

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from ... import store
from ...analytics import charts
from ...analytics.match import match_summary
from ...analytics.scope import match_scope, query
from ...api.shapes import MATCH_COLUMNS
from .. import db
from ..models import Incident, LiveMatch, TeamSide
from .base import MatchNotFound, utc

HALF_TIME_HOLD = 20.0  # real seconds; see ``match_time``
MAX_SPEED = 120
LISTED_FOR = 6 * 3600  # how far back the fixture list looks for sessions (a 1x replay runs two hours)
KEPT_FOR = 7 * 86400

# The minute each period starts at on the scoreboard clock.
PERIOD_START = {1: 0, 2: 45, 3: 90, 4: 105}
PERIOD_END = {1: 45, 2: 90, 3: 105, 4: 120}


def match_time(elapsed: float, speed: float, t1: float) -> float:
    """Match seconds on the continuous clock after ``elapsed`` real seconds at ``speed``.

    In the data the second half starts the instant the first one ends, so a replay would never
    show half-time. The clock therefore pauses at ``t1`` (the end of period 1) for
    ``HALF_TIME_HOLD`` real seconds. It is paused, not skipped: no event is lost.
    """
    if elapsed * speed < t1:
        return elapsed * speed
    resume = t1 / speed + HALF_TIME_HOLD
    if elapsed < resume:
        return t1
    return t1 + (elapsed - resume) * speed


def in_hold(elapsed: float, speed: float, t1: float) -> bool:
    return t1 / speed <= elapsed < t1 / speed + HALF_TIME_HOLD


def elapsed_for(t: float, speed: float, t1: float) -> float:
    """The real seconds after which ``match_time`` first passes ``t`` (the hold is skipped when
    the replay starts in the second half)."""
    return t / speed if t < t1 else t1 / speed + HALF_TIME_HOLD + (t - t1) / speed


def minute_label(period: int, minute: int) -> str:
    """The scoreboard minute of an event, from its own period and minute.

    StatsBomb minutes count from 0 (45:30 is minute 45); football counts from 1, so that is the
    46th minute, and in a first half it is written 45+1'. The continuous clock cannot be used for
    this: it would read 47' at the end of the first half and then jump back to 45'.
    """
    shown = minute + 1
    end = PERIOD_END.get(period)
    if end is not None and shown > end:
        return f"{end}+{shown - end}'"
    return f"{shown}'"


@dataclass(frozen=True)
class Session:
    session_id: str
    match_id: int
    started_at: float
    speed: float


@dataclass(frozen=True)
class MatchClock:
    """Where the periods of one match sit on the continuous clock."""

    periods: tuple[tuple[int, float, float], ...]  # (period, offset, length), shootout excluded

    @property
    def t1(self) -> float:
        return self.periods[0][2]

    @property
    def total(self) -> float:
        return sum(length for _, _, length in self.periods)

    def at_minute(self, minute: float) -> float:
        """``t_abs`` of a scoreboard minute: minute 60 is fifteen minutes into period 2."""
        period, offset, length = self.periods[0]
        for p, off, ln in self.periods:
            if minute >= PERIOD_START[p]:
                period, offset, length = p, off, ln
        return offset + min(max(minute - PERIOD_START[period], 0) * 60, length)


def _match_row(match_id: int) -> dict:
    rows = store.fetch_dicts(
        f"""SELECT {MATCH_COLUMNS}, m.competition_id, m.season_id,
                   c.competition_name, c.season_name
            FROM matches m LEFT JOIN competitions c USING (competition_id, season_id)
            WHERE match_id = ?""", [match_id])
    if not rows:
        raise MatchNotFound(f"Match {match_id} is not ingested")
    return rows[0]


def match_clock(match_id: int) -> MatchClock:
    try:
        scope = match_scope(match_id)
    except LookupError:
        raise MatchNotFound(f"Match {match_id} is not ingested") from None
    rows = query(scope, """
        SELECT l.period, o.off, l.len FROM period_len l JOIN period_offset o USING (match_id, period)
        ORDER BY l.period""")
    if not rows:
        raise MatchNotFound(f"Match {match_id} has no events")
    return MatchClock(tuple((r["period"], r["off"], r["len"]) for r in rows))


_INCIDENTS = """
    SELECT e.idx, e.period, e.minute, e.t_abs, e.type, e.team_id, e.sub_type, e.card,
           p.display_name AS player, r.display_name AS replacement
    FROM ev e
    LEFT JOIN lineups p ON p.match_id = e.match_id AND p.player_id = e.player_id
    LEFT JOIN lineups r ON r.match_id = e.match_id AND r.player_id = e.replacement_id
    WHERE (e.type = 'Shot' AND e.outcome = 'Goal') OR e.type IN ('Own Goal For', 'Own Goal Against',
           'Substitution') OR e.card IS NOT NULL
    ORDER BY e.idx"""

_CARDS = {"Yellow Card": "yellow", "Second Yellow": "second_yellow", "Red Card": "red"}


def _incidents(rows: list[dict], home_team_id: int) -> list[Incident]:
    # An own goal is two rows: `Own Goal For` (the team that benefits, no player) and
    # `Own Goal Against` (the player who scored it), next to each other in either order.
    scorers = {r["idx"]: r["player"] for r in rows if r["type"] == "Own Goal Against"}
    incidents = []
    for r in rows:
        if r["type"] == "Own Goal Against":
            continue
        side = "home" if r["team_id"] == home_team_id else "away"
        base = {"minute_label": minute_label(r["period"], r["minute"]), "sort_key": round(r["t_abs"] / 60, 3),
                "side": side}
        if r["type"] == "Own Goal For":
            player = scorers.get(r["idx"] + 1) or scorers.get(r["idx"] - 1)
            incidents.append(Incident(**base, kind="own_goal", player=player))
        elif r["type"] == "Shot":
            kind = "penalty_goal" if r["sub_type"] == "Penalty" else "goal"
            incidents.append(Incident(**base, kind=kind, player=r["player"]))
        elif r["type"] == "Substitution":
            off = f"for {r['player']}" if r["player"] else None
            incidents.append(Incident(**base, kind="sub", player=r["replacement"], detail=off))
        elif r["card"] in _CARDS:
            incidents.append(Incident(**base, kind=_CARDS[r["card"]], player=r["player"]))
    return incidents


def snapshot(match_id: int, t: float, *, half_time: bool = False, session_id: str | None = None,
             now: float | None = None) -> LiveMatch:
    """The match as it stood ``t`` seconds after kick-off on the continuous clock.

    ``t`` is passed in, never read from a clock here, so tests need no sleeping.
    """
    row = _match_row(match_id)
    clock = match_clock(match_id)
    scope = match_scope(match_id, max_t=max(t, 0))
    started = t >= 0
    finished = t >= clock.total
    incidents = _incidents(query(scope, _INCIDENTS), row["home_team_id"]) if started else []
    goals = {"home": 0, "away": 0}
    for incident in incidents:
        if incident.kind in ("goal", "penalty_goal", "own_goal"):
            goals[incident.side] += 1

    label = None
    if not started:
        status = "SCHEDULED"
    elif finished:
        status = "FT"
    elif half_time:
        status = "HT"
    else:
        status = "LIVE"
        latest = query(scope, "SELECT period, minute FROM ev ORDER BY idx DESC LIMIT 1")
        label = minute_label(latest[0]["period"], latest[0]["minute"]) if latest else "1'"

    shootout = None
    if finished and row["decided_by"] == "penalties":
        shootout = (row["shootout_home"], row["shootout_away"])
    competition = " ".join(x for x in (row["competition_name"], row["season_name"]) if x) or "Replay"
    return LiveMatch(
        provider="replay", match_id=session_id or str(match_id), competition=competition,
        # StatsBomb kick-offs are venue-local with no timezone; they are never presented as UTC.
        kickoff_utc=None, status=status, minute_label=label,
        home=TeamSide(name=row["home_team_name"], score=goals["home"] if started else None),
        away=TeamSide(name=row["away_team_name"], score=goals["away"] if started else None),
        shootout=shootout, incidents=incidents, has_incidents=True, delayed=False,
        fetched_at=utc(time.time() if now is None else now), statsbomb_match_id=match_id)


def summary(match_id: int, t: float) -> dict:
    """The match page's summary as it stood at ``t``, plus what the live view draws from it."""
    row = _match_row(match_id)
    clock = match_clock(match_id)
    scope = match_scope(match_id, max_t=max(t, 0))
    payload = match_summary(row, scope)
    shots = charts.shots(scope, "for")
    return {
        **payload,
        # No final score here: the page must not know the result before the replay gets there.
        "match": {"match_id": match_id, "date": row["match_date"], "stage": row["stage"],
                  "competition_id": row["competition_id"], "season_id": row["season_id"],
                  "home": {"id": row["home_team_id"], "name": row["home_team_name"]},
                  "away": {"id": row["away_team_id"], "name": row["away_team_name"]}},
        "t_min": round(min(max(t, 0), clock.total) / 60, 2),
        # Only the periods that are over: the running one has no end to mark yet.
        "period_ends": [round((off + length) / 60, 2) for _, off, length in clock.periods
                        if off + length <= t],
        "first_half_over": t >= clock.t1,
        "shots": shots,
    }


class ReplayProvider:
    name = "replay"
    label = "Replay"
    needs_key = False
    delayed = False
    capabilities = frozenset({"fixtures", "live_scores", "incidents", "lineups", "positional"})

    def __init__(self, clock: Callable[[], float] = time.time):
        self.clock = clock

    def enabled(self) -> bool:
        return True

    def note(self) -> str | None:
        return "Plays an ingested match as if it were live. No network, no key."

    def start(self, match_id: int, speed: float = 1, start_minute: float = 0) -> Session:
        if not 1 <= speed <= MAX_SPEED:
            raise ValueError(f"speed must be between 1 and {MAX_SPEED}")
        if not 0 <= start_minute <= 120:
            raise ValueError("start_minute must be between 0 and 120")
        clock = match_clock(match_id)  # MatchNotFound for a match that is not ingested
        now = self.clock()
        elapsed = elapsed_for(clock.at_minute(start_minute), speed, clock.t1) if start_minute else 0.0
        session = Session(secrets.token_hex(6), match_id, now - elapsed, float(speed))
        conn = db.connect()
        conn.execute("DELETE FROM replay_session WHERE started_at < ?", [now - KEPT_FOR])
        conn.execute(
            "INSERT INTO replay_session (session_id, match_id, started_at, speed) VALUES (?, ?, ?, ?)",
            [session.session_id, session.match_id, session.started_at, session.speed])
        return session

    def session(self, session_id: str) -> Session:
        row = db.connect().execute(
            "SELECT session_id, match_id, started_at, speed FROM replay_session WHERE session_id = ?",
            [session_id]).fetchone()
        if row is None:
            raise MatchNotFound(f"Replay session {session_id} does not exist")
        return Session(*row)

    def position(self, session: Session) -> tuple[float, bool]:
        """``(t, half_time)`` of a session right now."""
        t1 = match_clock(session.match_id).t1
        elapsed = self.clock() - session.started_at
        return match_time(elapsed, session.speed, t1), in_hold(elapsed, session.speed, t1)

    def _snapshot(self, session: Session) -> LiveMatch:
        t, half_time = self.position(session)
        return snapshot(session.match_id, t, half_time=half_time, session_id=session.session_id,
                        now=self.clock())

    def get_match(self, match_id: str) -> LiveMatch:
        return self._snapshot(self.session(match_id))

    def list_matches(self, start_utc: datetime, end_utc: datetime) -> list[LiveMatch]:
        """Sessions still in play. A replay has no real date, so the range does not apply; a
        finished one is not a fixture, and listing it would give away the ending of the next run."""
        rows = db.connect().execute(
            "SELECT session_id, match_id, started_at, speed FROM replay_session WHERE started_at > ? "
            "ORDER BY started_at DESC", [self.clock() - LISTED_FOR]).fetchall()
        matches = []
        for row in rows:
            session = Session(*row)
            try:
                clock = match_clock(session.match_id)
                ends_at = session.started_at + elapsed_for(clock.total, session.speed, clock.t1)
                if self.clock() < ends_at:
                    matches.append(self._snapshot(session))
            except MatchNotFound:
                continue  # the match was removed by a later ingest
        # No LIMIT in the query: a session started late in a match has an early `started_at`, and
        # would be cut off by newer sessions that have already finished.
        return matches[:12]

    def summary(self, session_id: str) -> dict:
        session = self.session(session_id)
        t, _ = self.position(session)
        return summary(session.match_id, t) | {"speed": session.speed}
