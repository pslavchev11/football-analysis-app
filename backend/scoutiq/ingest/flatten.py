"""StatsBomb JSON -> flat rows matching the schemas in ``schema.py``."""

import json
from datetime import date

import pyarrow as pa

from .schema import EVENT_SCHEMA

# event type name -> key of its detail object inside the event
DETAIL_KEY = {
    "Pass": "pass", "Shot": "shot", "Carry": "carry", "Dribble": "dribble", "Duel": "duel",
    "Goal Keeper": "goalkeeper", "Interception": "interception", "Ball Receipt*": "ball_receipt",
    "Clearance": "clearance", "Foul Committed": "foul_committed", "Foul Won": "foul_won",
    "Substitution": "substitution", "Bad Behaviour": "bad_behaviour", "50/50": "50_50",
    "Block": "block", "Miscontrol": "miscontrol", "Ball Recovery": "ball_recovery",
}
# detail keys that became columns (or are deliberately dropped, like freeze_frame)
PROMOTED = {"end_location", "outcome", "type", "body_part", "length", "angle", "height", "recipient",
            "cross", "switch", "through_ball", "shot_assist", "goal_assist", "statsbomb_xg",
            "first_time", "key_pass_id", "freeze_frame", "replacement", "card", "counterpress"}


def _ts(s: str) -> float:
    h, m, rest = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)


def _name(d):
    return d.get("name") if isinstance(d, dict) else None


def flatten_event(e: dict, match_id: int) -> dict:
    t = e["type"]["name"]
    d = e.get(DETAIL_KEY.get(t, ""), None) or {}
    loc = e.get("location") or [None, None]
    end = d.get("end_location") or [None, None]
    outcome = _name(d.get("outcome"))
    if outcome is None and t in ("Pass", "Ball Receipt*"):
        outcome = "Complete"
    extra = {k: v for k, v in d.items() if k not in PROMOTED}
    return {
        "event_id": e["id"], "match_id": match_id, "idx": e["index"], "period": e["period"],
        "minute": e["minute"], "second": e["second"], "ts_seconds": _ts(e["timestamp"]), "type": t,
        "team_id": (e.get("team") or {}).get("id"), "player_id": (e.get("player") or {}).get("id"),
        "position": _name(e.get("position")), "possession": e["possession"],
        "possession_team_id": e["possession_team"]["id"], "play_pattern": e["play_pattern"]["name"],
        "x": loc[0], "y": loc[1], "end_x": end[0], "end_y": end[1],
        "duration": e.get("duration"), "under_pressure": bool(e.get("under_pressure", False)),
        "counterpress": bool(e.get("counterpress", False) or d.get("counterpress", False)),
        "outcome": outcome, "sub_type": _name(d.get("type")), "body_part": _name(d.get("body_part")),
        "pass_length": d.get("length"), "pass_angle": d.get("angle"), "pass_height": _name(d.get("height")),
        "pass_recipient_id": (d.get("recipient") or {}).get("id"),
        "pass_cross": bool(d.get("cross", False)), "pass_switch": bool(d.get("switch", False)),
        "pass_through_ball": bool(d.get("through_ball", False)),
        "pass_shot_assist": bool(d.get("shot_assist", False)),
        "pass_goal_assist": bool(d.get("goal_assist", False)),
        # shot end locations are 3D, pass/carry end locations are 2D
        "shot_xg": d.get("statsbomb_xg"), "shot_end_z": end[2] if len(end) > 2 else None,
        "shot_first_time": bool(d.get("first_time", False)), "shot_key_pass_id": d.get("key_pass_id"),
        "formation": (e.get("tactics") or {}).get("formation"),
        "replacement_id": (d.get("replacement") or {}).get("id"), "card": _name(d.get("card")),
        "extra": json.dumps(extra, separators=(",", ":")) if extra else None,
    }


def flatten_match_file(path: str, match_id: int) -> pa.Table:
    with open(path, encoding="utf-8") as fh:
        events = json.load(fh)
    return pa.Table.from_pylist([flatten_event(e, match_id) for e in events], schema=EVENT_SCHEMA)


def display_name(full_name: str | None, nickname: str | None) -> str | None:
    """Short name for UI use: about half of all players have no nickname and legal names are long."""
    if nickname:
        return nickname
    if not full_name:
        return full_name
    tokens = full_name.split()
    if len(tokens) <= 2:
        return full_name
    return f"{tokens[0]} {tokens[-1]}"


def flatten_lineups(path: str, match_id: int) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        teams = json.load(fh)
    rows = []
    for team in teams:
        for p in team.get("lineup") or []:
            # Position intervals (from/to) are unreliable in the source; only use reasons and order.
            positions = p.get("positions") or []
            rows.append({
                "match_id": match_id, "team_id": team["team_id"], "player_id": p["player_id"],
                "player_name": p.get("player_name"), "player_nickname": p.get("player_nickname"),
                "display_name": display_name(p.get("player_name"), p.get("player_nickname")),
                "jersey_number": p.get("jersey_number"),
                "started": any(pos.get("start_reason") == "Starting XI" for pos in positions),
                "appeared": bool(positions),
                "first_position": positions[0].get("position") if positions else None,
            })
    return rows


def flatten_matches(matches: list[dict]) -> list[dict]:
    """Rows for the ``matches`` table. The four event-derived columns stay null here."""
    rows = []
    for m in matches:
        home, away = m["home_team"], m["away_team"]
        rows.append({
            "match_id": m["match_id"],
            "match_date": date.fromisoformat(m["match_date"]) if m.get("match_date") else None,
            "kick_off": m.get("kick_off"),  # venue-local time, no timezone: keep as given
            "stage": _name(m.get("competition_stage")), "match_week": m.get("match_week"),
            "home_team_id": home["home_team_id"], "home_team_name": home.get("home_team_name"),
            "away_team_id": away["away_team_id"], "away_team_name": away.get("away_team_name"),
            "home_score": m.get("home_score"), "away_score": m.get("away_score"),
            "stadium": _name(m.get("stadium")), "referee": _name(m.get("referee")),
            # match_available_360 / "scheduled" / "processing" do not mean the file exists
            "has_360": m.get("match_status_360") == "available",
            "max_period": None, "decided_by": None, "shootout_home": None, "shootout_away": None,
        })
    return rows
