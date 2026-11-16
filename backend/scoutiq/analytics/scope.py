"""Which matches, for which teams, up to which period.

Every analytics query starts from ``prelude(scope)`` so that this is decided in exactly one place.
The prelude defines:

- ``sample(team_id, match_id)``: the team-matches being analysed;
- ``match_len(match_id, match_min)``: real playing time, stoppage and extra time included;
- ``ev``: the events of the sampled matches with ``period <= max_period`` (never period 5), plus
  ``t_abs``, seconds since kick-off on a continuous clock (``ts_seconds`` resets every period).

A scope with ``max_t`` stops the clock there: ``ev`` ends at ``t_abs <= max_t`` and ``match_len``
counts only the time played so far. That is how a replay shows a match in progress.

Analytics code must read ``ev``, never ``events``: that is what keeps shootout kicks out of every
statistic and makes "first half only" samples consistent.
"""

from dataclasses import dataclass

from .. import store

VENUES = ("home", "away")


@dataclass(frozen=True)
class Scope:
    competition_id: int
    season_id: int
    pairs: tuple[tuple[int, int], ...]  # (team_id, match_id)
    max_period: int = 4  # 1 = first half only, 2 = regulation, 4 = including extra time
    max_t: float | None = None  # seconds on the continuous clock; None = the whole match

    @property
    def match_ids(self) -> list[int]:
        return list(dict.fromkeys(m for _, m in self.pairs))


def _check_period(max_period: int) -> None:
    if max_period not in (1, 2, 3, 4):
        raise ValueError("max_period must be between 1 and 4")


def team_scope(team_id: int, cid: int, sid: int, last_n: int | None = None, venue: str | None = None,
               max_period: int = 4, exclude_match_ids: tuple[int, ...] | list[int] = ()) -> Scope:
    """The team's matches in a competition-season, most recent first, optionally the last N.

    ``exclude_match_ids`` are left out before ``last_n`` is applied.
    """
    _check_period(max_period)
    if venue is not None and venue not in VENUES:
        raise ValueError("venue must be 'home' or 'away'")
    if last_n is not None and last_n < 1:
        raise ValueError("last_n must be at least 1")
    side = {"home": "home_team_id = $team", "away": "away_team_id = $team",
            None: "(home_team_id = $team OR away_team_id = $team)"}[venue]
    excluded = ""
    if exclude_match_ids:
        excluded = f" AND match_id NOT IN ({', '.join(str(int(m)) for m in exclude_match_ids)})"
    sql = f"""
        SELECT match_id FROM matches
        WHERE competition_id = $cid AND season_id = $sid AND {side}{excluded}
        ORDER BY match_date DESC, kick_off DESC, match_id DESC"""
    if last_n is not None:
        sql += f" LIMIT {int(last_n)}"
    rows = store.fetch_dicts(sql, {"team": team_id, "cid": cid, "sid": sid})
    if not rows:
        where = f" {venue}" if venue else ""
        raise LookupError(f"Team {team_id} has no{where} matches in competition-season ({cid}, {sid})")
    return Scope(cid, sid, tuple((team_id, r["match_id"]) for r in rows), max_period)


def competition_scope(cid: int, sid: int, max_period: int = 4) -> Scope:
    """Every (team, match) pair of a competition-season."""
    _check_period(max_period)
    rows = store.fetch_dicts(
        """
        SELECT team_id, match_id FROM (
            SELECT home_team_id AS team_id, match_id FROM matches
            WHERE competition_id = $cid AND season_id = $sid
            UNION ALL
            SELECT away_team_id, match_id FROM matches
            WHERE competition_id = $cid AND season_id = $sid)
        ORDER BY match_id, team_id""",
        {"cid": cid, "sid": sid})
    if not rows:
        raise LookupError(f"Competition-season ({cid}, {sid}) is not ingested")
    return Scope(cid, sid, tuple((r["team_id"], r["match_id"]) for r in rows), max_period)


def match_scope(match_id: int, max_period: int = 4, max_t: float | None = None) -> Scope:
    """Both teams of one match, optionally only up to ``max_t`` seconds on the continuous clock."""
    _check_period(max_period)
    rows = store.fetch_dicts(
        "SELECT competition_id, season_id, home_team_id, away_team_id FROM matches WHERE match_id = ?",
        [match_id])
    if not rows:
        raise LookupError(f"Match {match_id} not found")
    r = rows[0]
    return Scope(r["competition_id"], r["season_id"],
                 ((r["home_team_id"], match_id), (r["away_team_id"], match_id)), max_period, max_t)


def prelude(scope: Scope) -> str:
    # The pairs are integers read from our own database, so inlining them is safe.
    values = ", ".join(f"({int(t)}, {int(m)})" for t, m in scope.pairs)
    # Naming the Hive partition lets DuckDB skip every other competition-season's Parquet files.
    partition = f"competition_id = {int(scope.competition_id)} AND season_id = {int(scope.season_id)}"
    # With max_t, a period that has not started is dropped and the running one is cut short.
    if scope.max_t is None:
        period_len, until = "SELECT match_id, period, len FROM period_full", ""
    else:
        max_t = float(scope.max_t)
        period_len = f"""SELECT f.match_id, f.period, least(f.len, {max_t} - o.off) AS len
  FROM period_full f JOIN period_offset o USING (match_id, period) WHERE o.off < {max_t}"""
        until = f" AND o.off + e.ts_seconds <= {max_t}"
    return f"""
WITH sample(team_id, match_id) AS (VALUES {values}),
period_full AS (
  SELECT match_id, period, max(ts_seconds) AS len
  FROM events
  WHERE {partition} AND period <= {int(scope.max_period)} AND period < 5
    AND match_id IN (SELECT match_id FROM sample)
  GROUP BY 1, 2),
period_offset AS (
  SELECT match_id, period,
         coalesce(sum(len) OVER (PARTITION BY match_id ORDER BY period
                  ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS off
  FROM period_full),
period_len AS ({period_len}),
match_len AS (SELECT match_id, sum(len) / 60.0 AS match_min FROM period_len GROUP BY 1),
ev AS (
  SELECT e.*, o.off + e.ts_seconds AS t_abs
  FROM events e JOIN period_offset o USING (match_id, period)
  WHERE {partition}{until})
"""


def query(scope: Scope, sql: str) -> list[dict]:
    """Run ``sql`` (a continuation of the prelude, starting with ``,`` or ``SELECT``) for a scope."""
    return store.fetch_dicts(prelude(scope) + sql)
