"""Team metrics: one row per team in a scope, plus the metric catalogue the API serves."""

import math
from decimal import Decimal

from .scope import Scope, query
from .setpieces import set_piece_totals

# The API returns this so the frontend never hard-codes labels.
# "Pass share" is deliberately not called possession: it is a pass-count proxy.
METRICS: list[dict] = [
    {"key": "npxg_p90", "label": "Non-penalty xG", "unit": "per 90", "higher_is": "better", "decimals": 2},
    {"key": "npxga_p90", "label": "Non-penalty xG against", "unit": "per 90", "higher_is": "worse",
     "decimals": 2},
    {"key": "shots_p90", "label": "Shots", "unit": "per 90", "higher_is": "better", "decimals": 1},
    {"key": "npxg_per_shot", "label": "Shot quality", "unit": "xG/shot", "higher_is": "better",
     "decimals": 2},
    {"key": "pass_share", "label": "Pass share", "unit": "%", "higher_is": "neutral", "decimals": 1},
    {"key": "pass_completion", "label": "Pass completion", "unit": "%", "higher_is": "neutral",
     "decimals": 1},
    {"key": "field_tilt", "label": "Field tilt", "unit": "%", "higher_is": "neutral", "decimals": 1},
    {"key": "ppda", "label": "PPDA", "unit": "passes", "higher_is": "neutral", "decimals": 1},
    {"key": "high_regains_p90", "label": "High regains", "unit": "per 90", "higher_is": "better",
     "decimals": 1},
    {"key": "pressures_p90", "label": "Pressures", "unit": "per 90", "higher_is": "neutral", "decimals": 0},
    {"key": "pressure_f3_share", "label": "Pressures in final third", "unit": "%", "higher_is": "neutral",
     "decimals": 1},
    {"key": "goal_kick_long_pct", "label": "Long goal kicks", "unit": "%", "higher_is": "neutral",
     "decimals": 0},
    {"key": "forward_pass_pct", "label": "Forward passes", "unit": "%", "higher_is": "neutral",
     "decimals": 1},
    {"key": "crosses_p90", "label": "Open-play crosses", "unit": "per 90", "higher_is": "neutral",
     "decimals": 1},
    {"key": "entries_left_pct", "label": "Final-third entries left", "unit": "%", "higher_is": "neutral",
     "decimals": 0},
    {"key": "entries_centre_pct", "label": "Final-third entries centre", "unit": "%",
     "higher_is": "neutral", "decimals": 0},
    {"key": "entries_right_pct", "label": "Final-third entries right", "unit": "%", "higher_is": "neutral",
     "decimals": 0},
    {"key": "sp_xg_p90", "label": "Set-piece xG", "unit": "per 90", "higher_is": "better", "decimals": 2},
    {"key": "sp_xga_p90", "label": "Set-piece xG against", "unit": "per 90", "higher_is": "worse",
     "decimals": 2},
]
METRIC_KEYS = [m["key"] for m in METRICS]

# Winning the ball: a ball recovery, an interception or a won tackle. Unqualified column names, so
# it reads in any query over ``ev`` joined only to ``sample``.
REGAIN = ("(type IN ('Ball Recovery','Interception')"
          " OR (type='Duel' AND sub_type='Tackle' AND outcome IN ('Won','Success In Play','Success Out')))")

# A completed pass or a carry that starts outside the final third and ends inside it.
_ENTRY = "type IN ('Pass','Carry') AND x<80 AND end_x>=80 AND (type='Carry' OR outcome='Complete')"

# PPDA needs a coordinate flip. Every team attacks toward x = 120, so the opponent's build-up zone
# (their defensive 60%) is x <= 72 in the opponent's rows, while our defensive actions in that same
# physical zone are at x >= 48 in our rows (120 - 72). Using x <= 72 on both sides still gives
# plausible numbers, which is why this comment exists.
#
# `Dribbled Past` belongs to the defender's team and counts as a (failed) defensive action.
# `Foul Won` belongs to the fouled team and is not one.
#
# All attacking/defending xG is non-penalty (a penalty is worth about 0.78 on its own); goals keep
# penalties and add `Own Goal For` rows so that they match the scoreline.
_SQL = f"""
, own AS (
  SELECT s.team_id, e.match_id,
    coalesce(sum(shot_xg) FILTER (WHERE type='Shot' AND sub_type<>'Penalty'), 0) AS npxg,
    count(*) FILTER (WHERE type='Shot' AND sub_type<>'Penalty') AS np_shots,
    count(*) FILTER (WHERE type='Shot' AND outcome='Goal')
      + count(*) FILTER (WHERE type='Own Goal For') AS goals,
    count(*) FILTER (WHERE type='Pass') AS passes,
    count(*) FILTER (WHERE type='Pass' AND outcome='Complete') AS passes_completed,
    count(*) FILTER (WHERE type='Pass' AND x>=80) AS f3_passes,
    count(*) FILTER (WHERE x>=48 AND (type IN ('Interception','Foul Committed','Dribbled Past')
                                      OR (type='Duel' AND sub_type='Tackle'))) AS def_actions_high60,
    count(*) FILTER (WHERE x>=80 AND {REGAIN}) AS high_regains,
    count(*) FILTER (WHERE type='Pressure') AS pressures,
    count(*) FILTER (WHERE type='Pressure' AND x>=80) AS pressures_f3,
    count(*) FILTER (WHERE type='Pass' AND sub_type='Goal Kick') AS goal_kicks,
    count(*) FILTER (WHERE type='Pass' AND sub_type='Goal Kick' AND pass_length>=35) AS goal_kicks_long,
    count(*) FILTER (WHERE type='Pass' AND pass_cross AND sub_type IS NULL) AS crosses,
    count(*) FILTER (WHERE type='Pass' AND sub_type IS NULL AND end_x-x>=10) AS fwd_passes,
    count(*) FILTER (WHERE type='Pass' AND sub_type IS NULL) AS op_passes,
    count(*) FILTER (WHERE {_ENTRY} AND end_y<26.67) AS ent_left,
    count(*) FILTER (WHERE {_ENTRY} AND end_y BETWEEN 26.67 AND 53.33) AS ent_centre,
    count(*) FILTER (WHERE {_ENTRY} AND end_y>53.33) AS ent_right
  FROM sample s JOIN ev e ON e.match_id=s.match_id AND e.team_id=s.team_id
  GROUP BY 1, 2),
opp AS (
  SELECT s.team_id, e.match_id,
    coalesce(sum(shot_xg) FILTER (WHERE type='Shot' AND sub_type<>'Penalty'), 0) AS npxga,
    count(*) FILTER (WHERE type='Shot' AND sub_type<>'Penalty') AS np_shots_against,
    count(*) FILTER (WHERE type='Shot' AND outcome='Goal')
      + count(*) FILTER (WHERE type='Own Goal For') AS goals_against,
    count(*) FILTER (WHERE type='Pass') AS opp_passes,
    count(*) FILTER (WHERE type='Pass' AND x>=80) AS opp_f3_passes,
    count(*) FILTER (WHERE type='Pass' AND x<=72
        AND coalesce(sub_type,'') NOT IN ('Goal Kick','Corner','Free Kick','Throw-in','Kick Off'))
      AS opp_buildup_passes
  FROM sample s JOIN ev e ON e.match_id=s.match_id AND e.team_id<>s.team_id AND e.team_id IS NOT NULL
  GROUP BY 1, 2),
j AS (SELECT o.*, p.* EXCLUDE (team_id, match_id), ml.match_min
      FROM own o JOIN opp p USING (team_id, match_id) JOIN match_len ml USING (match_id))
SELECT team_id, count(*) AS matches, sum(match_min) AS mins,
  sum(goals) AS goals, sum(goals_against) AS goals_against,
  sum(ent_left) AS entries_left, sum(ent_centre) AS entries_centre, sum(ent_right) AS entries_right,
  sum(npxg)*90/sum(match_min) AS npxg_p90,
  sum(npxga)*90/sum(match_min) AS npxga_p90,
  sum(np_shots)*90/sum(match_min) AS shots_p90,
  sum(npxg)/nullif(sum(np_shots),0) AS npxg_per_shot,
  100.0*sum(passes)/nullif(sum(passes)+sum(opp_passes),0) AS pass_share,
  100.0*sum(passes_completed)/nullif(sum(passes),0) AS pass_completion,
  100.0*sum(f3_passes)/nullif(sum(f3_passes)+sum(opp_f3_passes),0) AS field_tilt,
  sum(opp_buildup_passes)*1.0/nullif(sum(def_actions_high60),0) AS ppda,
  sum(high_regains)*90/sum(match_min) AS high_regains_p90,
  sum(pressures)*90/sum(match_min) AS pressures_p90,
  100.0*sum(pressures_f3)/nullif(sum(pressures),0) AS pressure_f3_share,
  100.0*sum(goal_kicks_long)/nullif(sum(goal_kicks),0) AS goal_kick_long_pct,
  sum(crosses)*90/sum(match_min) AS crosses_p90,
  100.0*sum(fwd_passes)/nullif(sum(op_passes),0) AS forward_pass_pct,
  100.0*sum(ent_left)/nullif(sum(ent_left)+sum(ent_centre)+sum(ent_right),0) AS entries_left_pct,
  100.0*sum(ent_centre)/nullif(sum(ent_left)+sum(ent_centre)+sum(ent_right),0) AS entries_centre_pct,
  100.0*sum(ent_right)/nullif(sum(ent_left)+sum(ent_centre)+sum(ent_right),0) AS entries_right_pct
FROM j GROUP BY 1
"""


def clean(value):
    """JSON-safe number: Decimal -> float, NaN/inf -> None (FastAPI cannot serialise NaN)."""
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def team_metrics(scope: Scope) -> dict[int, dict]:
    """``{team_id: {matches, mins, goals, goals_against, <metric keys>, ...}}`` for every team in scope.

    Per-90 values use real playing time (stoppage and extra time included), not ``matches * 90``.
    A metric with a zero denominator (for example no goal kicks in a first half) is ``None``.
    """
    rows = {r["team_id"]: {k: clean(v) for k, v in r.items() if k != "team_id"} for r in query(scope, _SQL)}
    set_pieces = set_piece_totals(scope)
    for team_id, row in rows.items():
        sp = set_pieces.get(team_id, {})
        for total, key in (("sp_shots", None), ("sp_shots_against", None),
                           ("sp_xg", "sp_xg_p90"), ("sp_xga", "sp_xga_p90")):
            value = clean(sp.get(total, 0))
            row[total] = value
            if key:
                row[key] = value * 90 / row["mins"] if row["mins"] else None
    return rows
