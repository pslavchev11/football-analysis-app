"""Evaluates the rule table against a profile.

The engine is pure: it takes the profile dict the API serves (plus, optionally, the formations
chart and the player table) and touches no database, so it is tested on hand-built profiles.
Every number a finding quotes comes from those inputs.
"""

from .rules import (
    ABSOLUTE_RULES,
    ENTRY_SIDE_GAP,
    GOAL_KICK_LONG,
    GOAL_KICK_SHORT,
    NOTABLE_Z,
    PLAYER_MIN_MINUTES,
    PLAYER_SHARE,
    SETTLED_MIN_MATCHES,
    STRONG_Z,
    Z_RULES,
    Finding,
)

_EPS = 1e-9  # thresholds are inclusive; do not let float noise decide


def _fmt(metric: dict, value: float) -> str:
    text = f"{value:.{metric['decimals']}f}"
    return f"{text}%" if metric["unit"] == "%" else f"{text} {metric['unit']}"


def _absolute(rule_id: str, severity: str, title: str, detail: str, implication: str,
              metric_keys: list[str], confidence: str) -> Finding:
    rule = ABSOLUTE_RULES[rule_id]
    return Finding(rule_id, rule.category, severity, title[:60], detail, implication, metric_keys,
                   {"chart": rule.chart, "params": dict(rule.params), "tab": rule.tab}, confidence,
                   rule.section)


def _z_findings(metrics: dict[str, dict], confidence: str) -> list[Finding]:
    out = []
    for rule in Z_RULES:
        m = metrics.get(rule.metric)
        if not m or m.get("value") is None or m.get("z") is None:
            continue  # invalid baseline or null metric: the rule is skipped entirely
        z = m["z"]
        if z * rule.direction < NOTABLE_Z - _EPS:
            continue
        detail = f"{m['label']}: {_fmt(m, m['value'])} against a competition average of {_fmt(m, m['mean'])}"
        detail += f" (z {z:+.1f}"
        if m.get("rank") is not None:
            detail += f", rank {m['rank']} of {m['of']} where 1 is the highest value"
        detail += ")."
        out.append(Finding(
            rule.id, rule.category, "strong" if abs(z) >= STRONG_Z - _EPS else "notable", rule.title,
            detail, rule.implication.format(value=m["value"], rank=m.get("rank"), of=m.get("of")),
            [rule.metric], {"chart": rule.chart, "params": dict(rule.params), "tab": rule.tab},
            confidence, rule.section, z))
    return out


def _goal_kicks(metrics: dict[str, dict], confidence: str) -> list[Finding]:
    value = (metrics.get("goal_kick_long_pct") or {}).get("value")
    if value is None:
        return []
    keys = ["goal_kick_long_pct"]
    if value >= GOAL_KICK_LONG - _EPS:
        return [_absolute("F04", "strong" if value >= 75 else "notable", "Goes long from goal kicks",
                          f"{value:.0f}% of their goal kicks travel 35 yards or more.",
                          "Win the first and second ball; a high press on goal kicks gains little.",
                          keys, confidence)]
    if value <= GOAL_KICK_SHORT + _EPS:
        return [_absolute("F05", "strong" if value <= 20 else "notable", "Builds short from goal kicks",
                          f"Only {value:.0f}% of their goal kicks travel 35 yards or more.",
                          f"Their goal kicks are pressable: {100 - value:.0f}% go short.", keys, confidence)]
    return []


def _entry_side(metrics: dict[str, dict], confidence: str) -> list[Finding]:
    left = (metrics.get("entries_left_pct") or {}).get("value")
    right = (metrics.get("entries_right_pct") or {}).get("value")
    if left is None or right is None or abs(left - right) < ENTRY_SIDE_GAP - _EPS:
        return []
    # Their left is your right: both teams attack toward x = 120 in their own frame.
    theirs, yours = ("left", "right") if left > right else ("right", "left")
    return [_absolute(
        "F07", "strong" if abs(left - right) >= 2 * ENTRY_SIDE_GAP else "notable",
        f"Attacks down the {theirs}",
        f"{left:.0f}% of their final-third entries come down their left and {right:.0f}% down their right.",
        f"Double up on your {yours} side.", ["entries_left_pct", "entries_right_pct"], confidence)]


def _shape(formations: dict | None, confidence: str) -> list[Finding]:
    starts = (formations or {}).get("formations") or []
    n = sum(f["starts"] for f in starts)
    if len(starts) == 1 and n >= SETTLED_MIN_MATCHES:
        name = starts[0]["formation"]
        return [_absolute("F17", "notable", f"Settled in {name}",
                          f"{name} was the starting formation in all {n} matches of the sample.",
                          f"Started {name} in all {n} matches.", [], confidence)]
    if len(starts) >= 2:
        listing = ", ".join(f"{f['formation']} ({f['starts']})" for f in starts)
        return [_absolute("F18", "notable", "Changes shape",
                          f"{len(starts)} different starting formations in {n} matches.",
                          f"Used {len(starts)} starting formations in {n} matches: {listing}.",
                          [], confidence)]
    return []


def _key_player(players: list[dict] | None, confidence: str) -> list[Finding]:
    def output(p: dict) -> float:
        return (p["totals"]["npxg"] or 0) + (p["totals"]["xa"] or 0)

    team_total = sum(output(p) for p in players or [])
    if team_total <= 0:
        return []
    regulars = [p for p in players if p["mins"] >= PLAYER_MIN_MINUTES]
    if not regulars:
        return []
    top = max(regulars, key=output)
    share = 100 * output(top) / team_total
    if share < PLAYER_SHARE - _EPS:
        return []
    name = top["display_name"]
    return [_absolute(
        "F19", "strong" if share >= 50 else "notable", f"Threat runs through {name}",
        f"{name} has {top['totals']['npxg']:.2f} npxG and {top['totals']['xa']:.2f} xA of the team's "
        f"{team_total:.2f} combined in {top['mins']:.0f} minutes.",
        f"{share:.0f}% of their npxG plus xA comes from {name}; limit their touches.", [], confidence)]


def sort_key(f: Finding) -> tuple:
    return (0 if f.severity == "strong" else 1, -abs(f.z or 0.0), f.id)


def evaluate(profile: dict, formations: dict | None = None, players: list[dict] | None = None,
             ) -> list[Finding]:
    """All findings for a profile: strong before notable, then by |z| descending, then by ID."""
    metrics = {m["key"]: m for m in profile["metrics"]}
    confidence = profile["sample"]["confidence"]
    findings = (_z_findings(metrics, confidence) + _goal_kicks(metrics, confidence)
                + _entry_side(metrics, confidence) + _shape(formations, confidence)
                + _key_player(players, confidence))
    return sorted(findings, key=sort_key)
