"""Chart payloads. Each function takes a scope and returns JSON-ready data.

Coordinates are always in the acting team's frame (attacking toward x = 120), including shots
"against": those are the opponents' shots, drawn attacking toward x = 120.
"""

from .scope import Scope, query
from .setpieces import SET_PIECE_CTES
from .team import clean, team_metrics

GRID_COLS, GRID_ROWS = 12, 8  # 10 x 10 yard cells


def format_formation(formation: int | None) -> str | None:
    """4231 -> "4-2-3-1", 41212 -> "4-1-2-1-2"."""
    return "-".join(str(formation)) if formation else None


def shots(scope: Scope, side: str = "for") -> list[dict]:
    """Every shot by (``for``) or against the sampled team(s). Penalties are included and can be
    told apart by ``sub_type``; ``set_piece`` uses the same attribution as the set-piece metrics."""
    if side not in ("for", "against"):
        raise ValueError("side must be 'for' or 'against'")
    op = "=" if side == "for" else "<>"
    rows = query(scope, SET_PIECE_CTES + f"""
        SELECT e.x, e.y, e.shot_xg AS xg, e.outcome, e.sub_type, e.body_part, e.play_pattern,
               e.minute, e.period, e.match_id, e.team_id, e.player_id, l.display_name AS player,
               e.event_id IN (SELECT event_id FROM sp_shot_ids) AS set_piece
        FROM sample s JOIN ev e ON e.match_id = s.match_id AND e.team_id {op} s.team_id
        LEFT JOIN lineups l ON l.match_id = e.match_id AND l.player_id = e.player_id
        WHERE e.type = 'Shot'
        ORDER BY e.match_id, e.idx""")
    return [{k: clean(v) for k, v in r.items()} for r in rows]


def pressure_grid(scope: Scope) -> dict:
    """The team's pressures per 90 on a 12 x 8 grid, row-major, row 0 = y 0..10 (their left)."""
    rows = query(scope, f"""
        SELECT least(floor(e.x / 10), {GRID_COLS - 1})::INT AS col,
               least(floor(e.y / 10), {GRID_ROWS - 1})::INT AS row, count(*) AS n,
               (SELECT sum(match_min) FROM sample JOIN match_len USING (match_id)) AS mins
        FROM sample s JOIN ev e ON e.match_id = s.match_id AND e.team_id = s.team_id
        WHERE e.type = 'Pressure' AND e.x IS NOT NULL AND e.y IS NOT NULL
        GROUP BY 1, 2""")
    cells = [0.0] * (GRID_COLS * GRID_ROWS)
    for r in rows:
        cells[max(r["row"], 0) * GRID_COLS + max(r["col"], 0)] = round(r["n"] * 90 / r["mins"], 3)
    return {"cols": GRID_COLS, "rows": GRID_ROWS, "cells": cells}


def pass_network(scope: Scope) -> dict:
    """Completed open-play passes between positions.

    Keyed by position name, not player: line-ups change between matches, so a multi-match network
    keyed by player is a 20-node hairball. The recipient's position is their most frequent one in
    that match. Edges are directed and kept when they average 3 or more passes per match.
    """
    n_matches = len(scope.match_ids)
    passes = """
        , pos AS (SELECT match_id, player_id, mode(position) AS position FROM ev
                  WHERE position IS NOT NULL AND position <> 'Substitute' GROUP BY 1, 2),
        op AS (
          SELECT e.position AS source, r.position AS target, e.x, e.y
          FROM sample s JOIN ev e ON e.match_id = s.match_id AND e.team_id = s.team_id
          LEFT JOIN pos r ON r.match_id = e.match_id AND r.player_id = e.pass_recipient_id
          WHERE e.type = 'Pass' AND e.outcome = 'Complete' AND e.sub_type IS NULL
            AND e.position IS NOT NULL AND e.position <> 'Substitute')"""
    nodes = query(scope, passes + """
        SELECT source AS position, avg(x) AS x, avg(y) AS y, count(*) AS count
        FROM op GROUP BY 1 ORDER BY count DESC, position""")
    edges = query(scope, passes + f"""
        SELECT source, target, count(*) AS count FROM op
        WHERE target IS NOT NULL AND target <> source
        GROUP BY 1, 2 HAVING count(*) >= {3 * n_matches}
        ORDER BY count DESC, source, target""")
    return {"matches": n_matches, "nodes": nodes, "edges": edges}


def entries(scope: Scope) -> dict:
    """Final-third entries by channel for the sampled team (left = y < 26.67, the team's own left)."""
    rows = team_metrics(scope)
    team_id = scope.pairs[0][0]
    m = rows.get(team_id, {})
    return {side: {"count": m.get(f"entries_{side}", 0), "pct": m.get(f"entries_{side}_pct")}
            for side in ("left", "centre", "right")}


def formations(scope: Scope) -> dict:
    """Starting formations with their number of starts, and in-match shifts.

    A `Tactical Shift` row is written on most substitutions and usually repeats the formation;
    only rows where the formation number actually changed are reported.
    """
    rows = query(scope, """
        , f AS (
          SELECT e.match_id, e.idx, e.type, e.minute, e.period, e.formation,
                 lag(e.formation) OVER (PARTITION BY e.match_id, e.team_id ORDER BY e.idx) AS previous
          FROM sample s JOIN ev e ON e.match_id = s.match_id AND e.team_id = s.team_id
          WHERE e.type IN ('Starting XI', 'Tactical Shift') AND e.formation IS NOT NULL)
        SELECT match_id, type, minute, period, formation, previous FROM f
        WHERE type = 'Starting XI' OR formation <> previous
        ORDER BY match_id, idx""")
    starts: dict[str, int] = {}
    shifts = []
    for r in rows:
        if r["type"] == "Starting XI":
            name = format_formation(r["formation"])
            starts[name] = starts.get(name, 0) + 1
        else:
            shifts.append({"match_id": r["match_id"], "minute": r["minute"], "period": r["period"],
                           "from": format_formation(r["previous"]), "to": format_formation(r["formation"])})
    ordered = sorted(starts.items(), key=lambda kv: (-kv[1], kv[0]))
    return {"formations": [{"formation": f, "starts": n} for f, n in ordered], "shifts": shifts}


def xg_timeline(scope: Scope) -> list[dict]:
    """Per team, the cumulative-xG step series of a match (penalties included, shootouts never).

    Own goals have no shot event; they appear as a zero-xG point credited to the benefiting team
    with ``own_goal`` set, so the goal markers match the scoreline.
    """
    rows = query(scope, """
        SELECT e.team_id, e.t_abs / 60.0 AS t_min, e.minute, e.period, e.type,
               coalesce(e.shot_xg, 0) AS xg, e.outcome, l.display_name AS player
        FROM sample s JOIN ev e ON e.match_id = s.match_id AND e.team_id = s.team_id
        LEFT JOIN lineups l ON l.match_id = e.match_id AND l.player_id = e.player_id
        WHERE e.type IN ('Shot', 'Own Goal For')
        ORDER BY e.match_id, e.idx""")
    series = {team_id: [] for team_id, _ in scope.pairs}
    totals = dict.fromkeys(series, 0.0)
    for r in rows:
        own_goal = r["type"] == "Own Goal For"
        totals[r["team_id"]] += r["xg"]
        series[r["team_id"]].append({
            "t_min": round(r["t_min"], 2), "minute": r["minute"], "period": r["period"],
            "xg": clean(r["xg"]), "xg_cum": round(totals[r["team_id"]], 4),
            "goal": own_goal or r["outcome"] == "Goal", "own_goal": own_goal,
            "player": "Own goal" if own_goal else r["player"],
        })
    return [{"team_id": team_id, "points": points} for team_id, points in series.items()]


def period_ends(scope: Scope) -> list[float]:
    """End of each played period on the continuous clock, in minutes (HT, FT, ET HT, end)."""
    rows = query(scope, """
        SELECT period, max(t_abs) / 60.0 AS end_min FROM ev
        WHERE match_id = (SELECT min(match_id) FROM sample) GROUP BY 1 ORDER BY 1""")
    return [round(r["end_min"], 2) for r in rows]


# name -> (function, allowed query parameters); the team endpoint serves exactly these
TEAM_CHARTS = {
    "shots": (shots, ("side",)),
    "pressure_grid": (pressure_grid, ()),
    "pass_network": (pass_network, ()),
    "entries": (entries, ()),
    "formations": (formations, ()),
}
