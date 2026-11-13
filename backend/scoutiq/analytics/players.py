"""Player rows: minutes, per-90 output and six derived 1 to 20 attributes."""

import math
from bisect import bisect_left

from .scope import Scope, query
from .team import clean

ATTRIBUTES_NOTE = "Derived from event data percentiles by position. Not scouting grades."
MIN_ATTRIBUTE_MINUTES = 180

# attribute key, label, the per-player measure it is a percentile of
ATTRIBUTES = [
    ("threat", "Threat", "npxg_p90"),
    ("creativity", "Creativity", "xa_p90"),
    ("progression", "Progression", "prog_actions_p90"),
    ("pressing", "Pressing", "pressures_p90"),
    ("ball_winning", "Ball winning", "ball_wins_p90"),
    ("retention", "Retention", "pass_completion"),
]

# Minutes come from events (substitutions, red cards, real period lengths). The position intervals
# in the lineup files contain impossible values and must not be used for this.
PLAYER_MINUTES_CTES = """
, offs AS (SELECT match_id, player_id, min(t_abs) AS t_off FROM ev
           WHERE type='Substitution' OR card IN ('Red Card','Second Yellow') GROUP BY 1, 2),
ons  AS (SELECT match_id, replacement_id AS player_id, min(t_abs) AS t_on FROM ev
         WHERE type='Substitution' GROUP BY 1, 2),
player_minutes AS (
  SELECT l.match_id, l.team_id, l.player_id, l.started,
    (coalesce(offs.t_off, ml.match_min*60) - CASE WHEN l.started THEN 0 ELSE ons.t_on END) / 60.0 AS mins
  FROM lineups l JOIN sample s ON s.match_id=l.match_id AND s.team_id=l.team_id
  JOIN match_len ml ON ml.match_id=l.match_id
  LEFT JOIN offs ON offs.match_id=l.match_id AND offs.player_id=l.player_id
  LEFT JOIN ons ON ons.match_id=l.match_id AND ons.player_id=l.player_id
  WHERE l.started OR ons.t_on IS NOT NULL)
"""

_SQL = PLAYER_MINUTES_CTES + """
, pm AS (
  SELECT team_id, player_id, count(*) AS matches, count(*) FILTER (WHERE started) AS starts,
         sum(mins) AS mins
  FROM player_minutes GROUP BY 1, 2),
names AS (
  SELECT l.team_id, l.player_id, arg_max(l.display_name, l.match_id) AS display_name,
         arg_max(l.jersey_number, l.match_id) AS jersey_number
  FROM lineups l JOIN sample s ON s.match_id=l.match_id AND s.team_id=l.team_id GROUP BY 1, 2),
acts AS (
  SELECT e.team_id, e.player_id,
    coalesce(sum(shot_xg) FILTER (WHERE type='Shot' AND sub_type<>'Penalty'), 0) AS npxg,
    count(*) FILTER (WHERE type IN ('Pass','Carry') AND (type='Carry' OR outcome='Complete')
                     AND end_x-x>=10 AND end_x>=60) AS prog_actions,
    count(*) FILTER (WHERE type='Pressure') AS pressures,
    count(*) FILTER (WHERE type IN ('Interception','Ball Recovery')
        OR (type='Duel' AND sub_type='Tackle' AND outcome IN ('Won','Success In Play','Success Out')))
      AS ball_wins,
    count(*) FILTER (WHERE type='Pass') AS passes,
    count(*) FILTER (WHERE type='Pass' AND outcome='Complete') AS passes_completed,
    mode(position) FILTER (WHERE position IS NOT NULL AND position<>'Substitute') AS position
  FROM sample s JOIN ev e ON e.match_id=s.match_id AND e.team_id=s.team_id
  WHERE e.player_id IS NOT NULL GROUP BY 1, 2),
xa AS (
  SELECT p.team_id, p.player_id, sum(sh.shot_xg) AS xa
  FROM ev sh JOIN ev p ON p.match_id=sh.match_id AND p.event_id=sh.shot_key_pass_id
  JOIN sample s ON s.match_id=p.match_id AND s.team_id=p.team_id
  WHERE sh.type='Shot' GROUP BY 1, 2)
SELECT pm.team_id, pm.player_id, n.display_name, n.jersey_number, a.position,
       pm.matches, pm.starts, pm.mins,
       coalesce(a.npxg, 0) AS npxg, coalesce(xa.xa, 0) AS xa,
       coalesce(a.prog_actions, 0) AS prog_actions, coalesce(a.pressures, 0) AS pressures,
       coalesce(a.ball_wins, 0) AS ball_wins,
       100.0 * a.passes_completed / nullif(a.passes, 0) AS pass_completion
FROM pm JOIN names n USING (team_id, player_id)
LEFT JOIN acts a USING (team_id, player_id)
LEFT JOIN xa USING (team_id, player_id)
ORDER BY pm.mins DESC, pm.player_id
"""

_PER90 = ("npxg", "xa", "prog_actions", "pressures", "ball_wins")


def position_group(position: str | None) -> str | None:
    """GK / CB / FB / CM / AMW / ST from a StatsBomb position name. The test order matters:
    "Left Center Back" must hit CB before FB, and "Right Wing Back" must hit FB before AMW."""
    if not position:
        return None
    if "Goalkeeper" in position:
        return "GK"
    if "Center Back" in position:
        return "CB"
    if "Back" in position:
        return "FB"
    if "Defensive Midfield" in position or "Center Midfield" in position:
        return "CM"
    if "Attacking Midfield" in position or "Wing" in position or position in ("Left Midfield",
                                                                              "Right Midfield"):
        return "AMW"
    if "Forward" in position or "Striker" in position:
        return "ST"
    return None


def player_stats(scope: Scope) -> list[dict]:
    """One row per (team, player) with minutes in the scope, most minutes first."""
    rows = []
    for r in query(scope, _SQL):
        r = {k: clean(v) for k, v in r.items()}
        r["position_group"] = position_group(r["position"])
        for key in _PER90:
            r[f"{key}_p90"] = r[key] * 90 / r["mins"] if r["mins"] > 0 else None
        rows.append(r)
    return rows


_cache: dict[Scope, list[dict]] = {}


def _cached_stats(scope: Scope) -> list[dict]:
    if scope not in _cache:
        _cache[scope] = player_stats(scope)
    return _cache[scope]


def clear() -> None:
    _cache.clear()


def rate(player: dict, peers: list[dict]) -> dict | None:
    """1 to 20 attributes: the player's percentile among ``peers`` (same position group, enough
    minutes, the player included), 20 = best in the group. ``None`` for a measure the player has
    no value for."""
    out = {}
    for key, _, measure in ATTRIBUTES:
        value = player.get(measure)
        values = sorted(p[measure] for p in peers if p.get(measure) is not None)
        if value is None or not values:
            out[key] = None
            continue
        # Ties share the lowest place of their group: goalkeepers who all have 0 npxG get 1, not 20.
        percentile = (bisect_left(values, value - 1e-12) + 1) / len(values)
        out[key] = min(20, max(1, math.ceil(percentile * 20)))
    return out


def competition_attributes(baseline_scope: Scope) -> dict[int, dict]:
    """``{player_id: attributes}`` for every player with at least 180 minutes in the baseline scope.

    A player who appeared for two teams in the scope is rated on the team with more minutes.
    """
    eligible: dict[int, dict] = {}
    for p in _cached_stats(baseline_scope):  # most minutes first
        if p["mins"] >= MIN_ATTRIBUTE_MINUTES and p["position_group"]:
            eligible.setdefault(p["player_id"], p)
    groups: dict[str, list[dict]] = {}
    for p in eligible.values():
        groups.setdefault(p["position_group"], []).append(p)
    return {pid: rate(p, groups[p["position_group"]]) for pid, p in eligible.items()}


def player_table(scope_for_team: Scope, baseline_scope: Scope | None) -> list[dict]:
    """The team's players in the sample. Output (minutes, per-90s) follows the sample; attributes
    describe the player over the whole baseline scope so they do not jump around with the sample.

    Pass ``baseline_scope=None`` when there is no meaningful peer group (a single-club dataset:
    the "peers" would be opponents rated on their two matches against that club). Nobody gets
    attributes then, and ``low_minutes`` falls back to the minutes in the sample.
    """
    attributes = competition_attributes(baseline_scope) if baseline_scope else {}
    table = []
    for p in player_stats(scope_for_team):
        rated = attributes.get(p["player_id"])
        low_minutes = rated is None if baseline_scope else p["mins"] < MIN_ATTRIBUTE_MINUTES
        table.append({
            "player_id": p["player_id"], "display_name": p["display_name"],
            "jersey_number": p["jersey_number"], "position": p["position"],
            "position_group": p["position_group"],
            "matches": p["matches"], "starts": p["starts"], "mins": p["mins"],
            "per90": {key: p[f"{key}_p90"] for key in _PER90},
            "totals": {"npxg": p["npxg"], "xa": p["xa"]},
            "pass_completion": p["pass_completion"],
            "attributes": rated, "low_minutes": low_minutes,
        })
    return table
