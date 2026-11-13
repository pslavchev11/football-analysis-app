"""Set-piece attribution.

``play_pattern`` describes the whole possession, not the shot: at Euro 2024 more than half of all
shots sit in a possession tagged "From Free Kick", "From Corner" or "From Throw In". A shot counts
as a set-piece shot here only when it is a direct free kick, or an open-play shot taken within
``WINDOW_SECONDS`` of a corner or free-kick pass in the same possession by the same team.
"""

from .scope import Scope, query

WINDOW_SECONDS = 15

# CTEs appended to the prelude: ``sp_shot_ids`` holds the event_id of every set-piece shot in ``ev``.
SET_PIECE_CTES = f"""
, sp AS (
  SELECT match_id, possession, team_id, min(t_abs) AS t0
  FROM ev WHERE type='Pass' AND sub_type IN ('Corner','Free Kick') GROUP BY 1, 2, 3),
sp_shot_ids AS (
  SELECT e.event_id
  FROM ev e JOIN sp ON sp.match_id=e.match_id AND sp.possession=e.possession AND sp.team_id=e.team_id
  WHERE e.type='Shot' AND e.sub_type='Open Play' AND e.t_abs - sp.t0 BETWEEN 0 AND {WINDOW_SECONDS}
  UNION ALL
  SELECT event_id FROM ev WHERE type='Shot' AND sub_type IN ('Free Kick','Corner'))
"""

_SQL = SET_PIECE_CTES + """
, sp_shots AS (
  SELECT match_id, team_id, shot_xg FROM ev WHERE event_id IN (SELECT event_id FROM sp_shot_ids))
SELECT s.team_id,
  count(*) FILTER (WHERE e.team_id = s.team_id) AS sp_shots,
  coalesce(sum(e.shot_xg) FILTER (WHERE e.team_id = s.team_id), 0) AS sp_xg,
  count(*) FILTER (WHERE e.team_id <> s.team_id) AS sp_shots_against,
  coalesce(sum(e.shot_xg) FILTER (WHERE e.team_id <> s.team_id), 0) AS sp_xga
FROM sample s JOIN sp_shots e ON e.match_id = s.match_id
GROUP BY 1
"""


def set_piece_totals(scope: Scope) -> dict[int, dict]:
    """``{team_id: {sp_shots, sp_xg, sp_shots_against, sp_xga}}``; teams with none are absent."""
    return {r.pop("team_id"): r for r in query(scope, _SQL)}
