"""Halftime insight: where a team's first half departs most from its usual first half.

Everything is first half against first half (``max_period = 1`` for the match, the team's earlier
matches and the competition spread). Pressing is higher early and long balls rise late, so a
first half set against full-match averages produces deviations that are not there.
"""

from .. import store
from ..analytics.baseline import get_baseline
from ..analytics.scope import match_scope, team_scope
from ..analytics.team import METRICS, team_metrics

MAX_INSIGHTS = 3
MIN_SCORE = 0.75  # in competition standard deviations
MIN_EARLIER_MATCHES = 2

NOT_ENOUGH = "Not enough earlier matches to compare."
NO_BASELINE = "There is no competition baseline to measure a deviation against."

# metric -> (how the sentence starts, what it means when the value is up, when it is down)
CLAUSES: dict[str, tuple[str, str, str]] = {
    "ppda": ("PPDA is", "They are pressing less than normal.", "They are pressing more than normal."),
    "field_tilt": ("Field tilt is", "They are playing higher up the pitch than normal.",
                   "They are being pushed back more than normal."),
    "pass_share": ("Pass share is", "They are seeing more of the ball than normal.",
                   "They are seeing less of the ball than normal."),
    "npxg_p90": ("Non-penalty xG per 90 is", "They are creating more than normal.",
                 "They are creating less than normal."),
    "npxga_p90": ("Non-penalty xG against per 90 is", "They are giving up more than normal.",
                  "They are giving up less than normal."),
    "pressures_p90": ("Pressures per 90 are", "They are applying more pressure than normal.",
                      "They are applying less pressure than normal."),
    "forward_pass_pct": ("The share of forward passes is", "They are playing more directly than normal.",
                         "They are playing less directly than normal."),
    "goal_kick_long_pct": ("The share of long goal kicks is",
                           "They are going long from goal kicks more than normal.",
                           "They are playing short from goal kicks more than normal."),
    "entries_left_pct": ("The share of final-third entries down the left is",
                         "They are attacking down their left more than normal.",
                         "They are attacking down their left less than normal."),
    "entries_right_pct": ("The share of final-third entries down the right is",
                          "They are attacking down their right more than normal.",
                          "They are attacking down their right less than normal."),
}
_CATALOGUE = {m["key"]: m for m in METRICS}


def _shown(value: float, metric: dict) -> str:
    text = f"{value:.{metric['decimals']}f}"
    return f"{text}%" if metric["unit"] == "%" else text


def _split_matches(match_id: int, team_id: int, cid: int, sid: int) -> tuple[list[int], list[int]]:
    """The team's matches in this competition-season: those played before this one, and the rest.

    Later matches are not part of "usual": at half-time of a match nobody knows them yet.
    """
    rows = store.fetch_dicts(
        """
        SELECT match_id FROM matches
        WHERE competition_id = $cid AND season_id = $sid
          AND (home_team_id = $team OR away_team_id = $team)
        ORDER BY match_date, kick_off, match_id""",
        {"cid": cid, "sid": sid, "team": team_id})
    ids = [r["match_id"] for r in rows]
    if match_id not in ids:
        raise LookupError(f"Team {team_id} did not play in match {match_id}")
    at = ids.index(match_id)
    return ids[:at], ids[at:]


def halftime_insight(match_id: int, team_id: int) -> dict:
    """``{"insights": [...], "reason": str | None}``: at most three statements, largest first.

    Each insight is ``{metric_key, label, now, usual, direction, score, clause, text}`` where ``score`` is
    ``(now - usual) / spread`` and ``spread`` is the competition's first-half standard deviation.
    """
    scope = match_scope(match_id, max_period=1)
    cid, sid = scope.competition_id, scope.season_id
    earlier, rest = _split_matches(match_id, team_id, cid, sid)
    if len(earlier) < MIN_EARLIER_MATCHES:
        return {"insights": [], "reason": NOT_ENOUGH, "earlier_matches": len(earlier)}
    baseline = get_baseline(cid, sid, max_period=1)
    if not baseline.valid:
        return {"insights": [], "reason": baseline.reason or NO_BASELINE, "earlier_matches": len(earlier)}

    now = team_metrics(scope).get(team_id, {})
    usual = team_metrics(team_scope(team_id, cid, sid, max_period=1, exclude_match_ids=rest)).get(team_id, {})

    scored = []
    for key, (lead, up, down) in CLAUSES.items():
        spread = baseline.sd(key)
        if now.get(key) is None or usual.get(key) is None or not spread:
            continue
        score = (now[key] - usual[key]) / spread
        if abs(score) < MIN_SCORE:
            continue
        metric = _CATALOGUE[key]
        scored.append({
            "metric_key": key, "label": metric["label"], "unit": metric["unit"],
            "decimals": metric["decimals"], "now": now[key], "usual": usual[key],
            "direction": "up" if score > 0 else "down", "score": score,
            "clause": up if score > 0 else down,
            "text": (f"{lead} {_shown(now[key], metric)} in this half against a usual "
                     f"{_shown(usual[key], metric)}. {up if score > 0 else down}"),
        })
    scored.sort(key=lambda i: (-abs(i["score"]), i["metric_key"]))
    return {"insights": scored[:MAX_INSIGHTS], "reason": None, "earlier_matches": len(earlier)}
