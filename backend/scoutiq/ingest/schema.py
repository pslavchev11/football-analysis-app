"""Explicit PyArrow schemas for every Parquet table.

Explicit schemas are mandatory: within one match a column such as ``card`` can be entirely
null, PyArrow would infer a ``null`` type, and the next match's ``string`` would not append.
"""

import pyarrow as pa

EVENT_SCHEMA = pa.schema([
    ("event_id", pa.string()), ("match_id", pa.int32()), ("idx", pa.int32()),
    ("period", pa.int8()), ("minute", pa.int16()), ("second", pa.int8()),
    ("ts_seconds", pa.float64()), ("type", pa.string()),
    ("team_id", pa.int32()), ("player_id", pa.int32()), ("position", pa.string()),
    ("possession", pa.int32()), ("possession_team_id", pa.int32()), ("play_pattern", pa.string()),
    ("x", pa.float64()), ("y", pa.float64()), ("end_x", pa.float64()), ("end_y", pa.float64()),
    ("duration", pa.float64()), ("under_pressure", pa.bool_()), ("counterpress", pa.bool_()),
    ("outcome", pa.string()), ("sub_type", pa.string()), ("body_part", pa.string()),
    ("pass_length", pa.float64()), ("pass_angle", pa.float64()), ("pass_height", pa.string()),
    ("pass_recipient_id", pa.int32()), ("pass_cross", pa.bool_()), ("pass_switch", pa.bool_()),
    ("pass_through_ball", pa.bool_()), ("pass_shot_assist", pa.bool_()), ("pass_goal_assist", pa.bool_()),
    ("shot_xg", pa.float64()), ("shot_end_z", pa.float64()), ("shot_first_time", pa.bool_()),
    ("shot_key_pass_id", pa.string()), ("formation", pa.int32()), ("replacement_id", pa.int32()),
    ("card", pa.string()), ("extra", pa.string()),
])

MATCH_SCHEMA = pa.schema([
    ("match_id", pa.int32()), ("match_date", pa.date32()), ("kick_off", pa.string()),
    ("stage", pa.string()), ("match_week", pa.int16()),
    ("home_team_id", pa.int32()), ("home_team_name", pa.string()),
    ("away_team_id", pa.int32()), ("away_team_name", pa.string()),
    ("home_score", pa.int16()), ("away_score", pa.int16()),
    ("stadium", pa.string()), ("referee", pa.string()), ("has_360", pa.bool_()),
    # derived from the events during the build
    ("max_period", pa.int8()), ("decided_by", pa.string()),
    ("shootout_home", pa.int16()), ("shootout_away", pa.int16()),
])

LINEUP_SCHEMA = pa.schema([
    ("match_id", pa.int32()), ("team_id", pa.int32()), ("player_id", pa.int32()),
    ("player_name", pa.string()), ("player_nickname", pa.string()), ("display_name", pa.string()),
    ("jersey_number", pa.int16()), ("started", pa.bool_()), ("appeared", pa.bool_()),
    ("first_position", pa.string()),
])

COMPETITION_SCHEMA = pa.schema([
    ("competition_id", pa.int32()), ("season_id", pa.int32()),
    ("competition_name", pa.string()), ("season_name", pa.string()), ("country_name", pa.string()),
    ("international", pa.bool_()), ("gender", pa.string()),
    ("n_matches", pa.int32()), ("n_teams", pa.int32()),
    ("coverage", pa.string()), ("focus_team_id", pa.int32()),
])

# Hive partition columns that DuckDB adds to events/matches/lineups when reading.
PARTITION_FIELDS = [("competition_id", pa.int64()), ("season_id", pa.int64())]
