"""One match, tab by tab: the box score, pressing, players and shots of both teams.

Every function takes ``row`` (the match's row, ``MATCH_COLUMNS``) where it needs the sides, and a
scope of that match (``match_scope``). They count totals for the match, not per-90 rates: one match
is the unit a coach watches. Like every analytics query, they read ``ev`` and so never see a
shootout kick; a zero denominator gives ``None``.
"""

from . import charts
from .players import PLAYER_MINUTES_CTES
from .scope import Scope, query
from .team import REGAIN, clean, team_metrics

# StatsBomb has no "big chance" flag. Here it is a shot worth at least this much xG, penalties
# included, and the API and the UI both say so wherever the count is shown.
BIG_CHANCE_XG = 0.30

# On target: the keeper had to deal with it or it went in. "Saved Off Target" and "Post" were not.
ON_TARGET = ("Goal", "Saved", "Saved to Post")
_ON_TARGET_SQL = "outcome IN (" + ", ".join(f"'{o}'" for o in ON_TARGET) + ")"

# The thirds of the pitch in the acting team's own frame (it attacks toward x = 120).
THIRDS = ("defensive", "middle", "final")
_THIRD_SQL = ("CASE WHEN x IS NULL THEN NULL WHEN x < 40 THEN 'defensive'"
              " WHEN x < 80 THEN 'middle' ELSE 'final' END")

# A pressure succeeds when the pressing team wins the ball back within this many seconds: it makes
# a regain (below) or starts a possession of its own (a throw-in won counts only if taken in time).
PRESSURE_WINDOW_SECONDS = 5

# A progressive pass or carry gains at least 10 yards and ends in the opponent's half. Passes are
# completed open-play passes only: a goal kick launched upfield is not progression.
_PROGRESSIVE = "end_x - x >= 10 AND end_x >= 60"


def _sides(row: dict) -> list[tuple[str, int, str]]:
    return [(side, row[f"{side}_team_id"], row[f"{side}_team_name"]) for side in ("home", "away")]


def match_stats(row: dict, scope: Scope) -> dict:
    """Box score per team: goals, xG, shots, passes. Goals keep penalties and own goals so they
    match the scoreline; ``npxg`` leaves penalties out. ``pass_share`` is a share of the match's
    passes and is not possession."""
    rows = query(scope, f"""
        , t AS (
          SELECT s.team_id,
            count(*) FILTER (WHERE type='Shot' AND outcome='Goal')
              + count(*) FILTER (WHERE type='Own Goal For') AS goals,
            coalesce(sum(shot_xg) FILTER (WHERE type='Shot'), 0) AS xg,
            coalesce(sum(shot_xg) FILTER (WHERE type='Shot' AND sub_type<>'Penalty'), 0) AS npxg,
            count(*) FILTER (WHERE type='Shot') AS shots,
            count(*) FILTER (WHERE type='Shot' AND {_ON_TARGET_SQL}) AS shots_on_target,
            count(*) FILTER (WHERE type='Shot' AND sub_type='Penalty') AS penalties,
            count(*) FILTER (WHERE type='Shot' AND shot_xg >= {BIG_CHANCE_XG}) AS big_chances,
            count(*) FILTER (WHERE type='Pass') AS passes,
            count(*) FILTER (WHERE type='Pass' AND outcome='Complete') AS passes_completed
          FROM sample s LEFT JOIN ev e ON e.match_id=s.match_id AND e.team_id=s.team_id
          GROUP BY 1)
        SELECT *, 100.0 * passes_completed / nullif(passes, 0) AS pass_accuracy,
               100.0 * passes / nullif(sum(passes) OVER (), 0) AS pass_share
        FROM t""")
    by_team = {r["team_id"]: {k: clean(v) for k, v in r.items() if k != "team_id"} for r in rows}
    return {
        "match_id": row["match_id"], "big_chance_xg": BIG_CHANCE_XG,
        "teams": [{"side": side, "team": {"id": tid, "name": name}, **by_team.get(tid, {})}
                  for side, tid, name in _sides(row)],
    }


def _empty_grid() -> list[float]:
    return [0] * (charts.GRID_COLS * charts.GRID_ROWS)


def match_pressing(row: dict, scope: Scope) -> dict:
    """Per team: PPDA, pressures (and how many won the ball back within 5 seconds), regains, and
    where both happened, as thirds and as a 12 x 8 grid of counts in the team's own frame.

    Totals count every pressure and regain, as the team metrics do; one recorded without a
    location is in the totals but in no third and no grid cell.

    A regain uses the same definition as the high-regains metric: a ball recovery, an
    interception, or a won tackle. High regains are the regains in the final third (x >= 80)."""
    located = query(scope, f"""
        , poss AS (
          SELECT match_id, possession, any_value(possession_team_id) AS team_id, min(t_abs) AS t_start
          FROM ev GROUP BY 1, 2),
        acts AS (
          SELECT e.team_id, e.x, e.y,
            CASE WHEN e.type='Pressure' THEN 'pressures' ELSE 'regains' END AS kind,
            e.type='Pressure' AND e.counterpress AS counterpress,
            e.type='Pressure' AND (
              EXISTS (SELECT 1 FROM poss q
                      WHERE q.match_id=e.match_id AND q.team_id=e.team_id AND q.possession > e.possession
                        AND q.t_start <= e.t_abs + {PRESSURE_WINDOW_SECONDS})
              -- unqualified names in REGAIN bind to r, the innermost table that has them
              OR EXISTS (SELECT 1 FROM ev r
                         WHERE r.match_id=e.match_id AND r.team_id=e.team_id AND {REGAIN}
                           AND r.t_abs BETWEEN e.t_abs AND e.t_abs + {PRESSURE_WINDOW_SECONDS})) AS won
          FROM sample s JOIN ev e ON e.match_id=s.match_id AND e.team_id=s.team_id
          WHERE e.type='Pressure' OR {REGAIN})
        SELECT team_id, kind, {_THIRD_SQL} AS third,
          CASE WHEN y IS NOT NULL THEN least(floor(x / 10), {charts.GRID_COLS - 1})::INT END AS col,
          CASE WHEN x IS NOT NULL THEN least(floor(y / 10), {charts.GRID_ROWS - 1})::INT END AS row,
          count(*) AS n, count(*) FILTER (WHERE won) AS won,
          count(*) FILTER (WHERE counterpress) AS counterpress
        FROM acts
        GROUP BY ALL""")
    metrics = team_metrics(scope)

    out = {}
    for _, tid, _ in _sides(row):
        out[tid] = {
            "pressures": 0, "successful_pressures": 0, "counterpressures": 0,
            "regains": 0, "high_regains": 0,
            "thirds": {kind: dict.fromkeys(THIRDS, 0) for kind in ("pressures", "regains")},
            "cells": {kind: _empty_grid() for kind in ("pressures", "regains")},
        }
    for r in located:
        team = out.get(r["team_id"])
        if team is None:
            continue
        # Totals count every event; an event with no location is in no third and no cell.
        kind, n = r["kind"], r["n"]
        team[kind] += n
        if r["third"] is not None:
            team["thirds"][kind][r["third"]] += n
        if r["row"] is not None and r["col"] is not None:
            team["cells"][kind][max(r["row"], 0) * charts.GRID_COLS + max(r["col"], 0)] += n
        if kind == "pressures":
            team["successful_pressures"] += r["won"]
            team["counterpressures"] += r["counterpress"]
        elif r["third"] == "final":
            team["high_regains"] += n

    teams = []
    for side, tid, name in _sides(row):
        t = out[tid]
        teams.append({
            "side": side, "team": {"id": tid, "name": name},
            "ppda": metrics.get(tid, {}).get("ppda"),
            "pressures": t["pressures"], "successful_pressures": t["successful_pressures"],
            "pressure_success_pct":
                100.0 * t["successful_pressures"] / t["pressures"] if t["pressures"] else None,
            "counterpressures": t["counterpressures"],
            "regains": t["regains"], "high_regains": t["high_regains"],
            "thirds": t["thirds"],
            "grids": {kind: {"cols": charts.GRID_COLS, "rows": charts.GRID_ROWS, "cells": cells}
                      for kind, cells in t["cells"].items()},
        })
    return {"match_id": row["match_id"], "window_seconds": PRESSURE_WINDOW_SECONDS, "teams": teams}


_PLAYERS_SQL = PLAYER_MINUTES_CTES + f"""
, names AS (
  SELECT l.team_id, l.player_id, l.display_name, l.jersey_number, l.first_position
  FROM lineups l JOIN sample s ON s.match_id=l.match_id AND s.team_id=l.team_id),
acts AS (
  SELECT e.team_id, e.player_id,
    count(*) FILTER (WHERE type='Shot') AS shots,
    count(*) FILTER (WHERE type='Shot' AND {_ON_TARGET_SQL}) AS shots_on_target,
    count(*) FILTER (WHERE type='Shot' AND outcome='Goal') AS goals,
    coalesce(sum(shot_xg) FILTER (WHERE type='Shot'), 0) AS xg,
    coalesce(sum(shot_xg) FILTER (WHERE type='Shot' AND sub_type<>'Penalty'), 0) AS npxg,
    count(*) FILTER (WHERE type='Pass' AND pass_goal_assist) AS assists,
    count(*) FILTER (WHERE type='Pass' AND (pass_shot_assist OR pass_goal_assist)) AS key_passes,
    count(*) FILTER (WHERE type='Pass') AS passes,
    count(*) FILTER (WHERE type='Pass' AND outcome='Complete') AS passes_completed,
    count(*) FILTER (WHERE type='Pass' AND outcome='Complete' AND sub_type IS NULL AND {_PROGRESSIVE})
      AS progressive_passes,
    count(*) FILTER (WHERE type='Carry' AND {_PROGRESSIVE}) AS progressive_carries,
    count(*) FILTER (WHERE type='Dribble' AND outcome='Complete') AS dribbles_completed,
    count(*) FILTER (WHERE type='Pressure') AS pressures,
    count(*) FILTER (WHERE type='Duel' AND sub_type='Tackle') AS tackles,
    count(*) FILTER (WHERE type='Interception') AS interceptions,
    count(*) FILTER (WHERE {REGAIN}) AS regains,
    mode(position) FILTER (WHERE position IS NOT NULL AND position<>'Substitute') AS position
  FROM sample s JOIN ev e ON e.match_id=s.match_id AND e.team_id=s.team_id
  WHERE e.player_id IS NOT NULL GROUP BY 1, 2),
xa AS (
  SELECT p.team_id, p.player_id, sum(sh.shot_xg) AS xa
  FROM ev sh JOIN ev p ON p.match_id=sh.match_id AND p.event_id=sh.shot_key_pass_id
  JOIN sample s ON s.match_id=p.match_id AND s.team_id=p.team_id
  WHERE sh.type='Shot' GROUP BY 1, 2)
SELECT pm.team_id, pm.player_id, n.display_name, n.jersey_number,
       coalesce(a.position, n.first_position) AS position, pm.started, pm.mins,
       coalesce(a.shots, 0) AS shots, coalesce(a.shots_on_target, 0) AS shots_on_target,
       coalesce(a.goals, 0) AS goals, coalesce(a.assists, 0) AS assists,
       coalesce(a.xg, 0) AS xg, coalesce(a.npxg, 0) AS npxg, coalesce(xa.xa, 0) AS xa,
       coalesce(a.key_passes, 0) AS key_passes,
       coalesce(a.passes, 0) AS passes, coalesce(a.passes_completed, 0) AS passes_completed,
       100.0 * a.passes_completed / nullif(a.passes, 0) AS pass_accuracy,
       coalesce(a.progressive_passes, 0) AS progressive_passes,
       coalesce(a.progressive_carries, 0) AS progressive_carries,
       coalesce(a.dribbles_completed, 0) AS dribbles_completed,
       coalesce(a.pressures, 0) AS pressures, coalesce(a.tackles, 0) AS tackles,
       coalesce(a.interceptions, 0) AS interceptions, coalesce(a.regains, 0) AS regains
FROM player_minutes pm JOIN names n USING (team_id, player_id)
LEFT JOIN acts a USING (team_id, player_id)
LEFT JOIN xa USING (team_id, player_id)
ORDER BY pm.started DESC, pm.mins DESC, pm.player_id
"""


def match_players(row: dict, scope: Scope) -> dict:
    """Every player who played, per team, starters first. Minutes come from events (substitutions,
    red cards, real period lengths). Player goals leave own goals out: nobody scored those."""
    by_team: dict[int, list[dict]] = {}
    for r in query(scope, _PLAYERS_SQL):
        r = {k: clean(v) for k, v in r.items()}
        by_team.setdefault(r.pop("team_id"), []).append(r)
    return {
        "match_id": row["match_id"],
        "teams": [{"side": side, "team": {"id": tid, "name": name}, "players": by_team.get(tid, [])}
                  for side, tid, name in _sides(row)],
    }


def match_shots(scope: Scope) -> list[dict]:
    """Both teams' shots in match order, each in its shooter's frame, with ``on_target`` and
    ``big_chance`` (xG of at least ``BIG_CHANCE_XG``, penalties included)."""
    shots = charts.shots(scope, "for")
    for s in shots:
        s["on_target"] = s["outcome"] in ON_TARGET
        s["big_chance"] = s["xg"] is not None and s["xg"] >= BIG_CHANCE_XG
    return shots
