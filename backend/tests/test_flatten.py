import json

import pytest

from scoutiq.ingest.flatten import display_name, flatten_lineups, flatten_match_file, flatten_matches
from scoutiq.ingest.schema import EVENT_SCHEMA

from .conftest import FIXTURES, MINI_MATCH_ID


@pytest.fixture(scope="module")
def table():
    return flatten_match_file(str(FIXTURES / "mini_match.json"), MINI_MATCH_ID)


@pytest.fixture(scope="module")
def rows(table):
    return {r["idx"]: r for r in table.to_pylist()}


def test_schema_columns_in_order(table):
    assert len(EVENT_SCHEMA.names) == 41
    assert table.schema.names == EVENT_SCHEMA.names
    assert table.schema.equals(EVENT_SCHEMA)
    assert table.num_rows == 16
    assert set(table.column("match_id").to_pylist()) == {MINI_MATCH_ID}


def test_starting_xi_formation(rows):
    assert rows[1]["formation"] == 433 and rows[2]["formation"] == 442
    assert rows[3]["formation"] is None


def test_pass_outcomes(rows):
    assert rows[3]["outcome"] == "Complete"  # no outcome object in the source
    assert rows[4]["outcome"] == "Complete"  # ball receipt
    assert rows[6]["outcome"] == "Incomplete"
    assert rows[6]["pass_switch"] is True and rows[3]["pass_switch"] is False
    assert rows[3]["pass_recipient_id"] == 108
    assert rows[3]["pass_height"] == "Ground Pass"
    assert (rows[3]["end_x"], rows[3]["end_y"]) == (47.6, 41.2)
    assert rows[5]["outcome"] is None  # carries have no outcome and get no default


def test_corner(rows):
    corner = rows[8]
    assert corner["sub_type"] == "Corner"
    assert corner["pass_cross"] is True and corner["pass_shot_assist"] is True
    assert corner["play_pattern"] == "From Corner"


def test_counterpress_and_pressure(rows):
    assert rows[7]["type"] == "Pressure" and rows[7]["counterpress"] is True
    assert rows[6]["under_pressure"] is True and rows[3]["under_pressure"] is False


def test_shot_is_3d_pass_is_2d(rows):
    shot = rows[9]
    assert shot["shot_end_z"] == 1.3 and shot["shot_xg"] == 0.137
    assert shot["shot_first_time"] is True
    assert shot["shot_key_pass_id"] == rows[8]["event_id"]
    assert shot["body_part"] == "Head" and shot["sub_type"] == "Open Play"
    assert rows[3]["shot_end_z"] is None and rows[5]["shot_end_z"] is None


def test_shootout_rows_keep_period_5(rows):
    assert rows[15]["period"] == 5 and rows[15]["outcome"] == "Goal" and rows[15]["sub_type"] == "Penalty"
    assert rows[16]["period"] == 5 and rows[16]["outcome"] == "Saved"


def test_administrative_events(rows):
    assert rows[14]["type"] == "Half End"
    assert rows[14]["x"] is None and rows[14]["y"] is None and rows[14]["player_id"] is None
    assert rows[13]["type"] == "Own Goal For" and rows[13]["player_id"] is None
    assert rows[11]["replacement_id"] == 114 and rows[11]["outcome"] == "Tactical"


def test_card(rows):
    assert rows[10]["card"] == "Yellow Card"
    assert [r["idx"] for r in rows.values() if r["card"]] == [10]


def test_extra_is_json_or_null(rows):
    for r in rows.values():
        assert r["extra"] is None or isinstance(json.loads(r["extra"]), dict)
    assert json.loads(rows[10]["extra"]) == {"advantage": True}
    assert json.loads(rows[9]["extra"]) == {"technique": {"id": 93, "name": "Normal"}}  # no freeze_frame
    assert json.loads(rows[8]["extra"])["inswinging"] is True
    assert rows[5]["extra"] is None  # carry: everything promoted


def test_ts_seconds_resets_per_period(rows):
    assert rows[3]["ts_seconds"] == 1.25
    assert rows[11]["ts_seconds"] == 900.0 and rows[11]["minute"] == 60


@pytest.mark.parametrize(
    ("full", "nick", "expected"),
    [
        ("Bernardo Mota Veiga de Carvalho e Silva", "Bernardo Silva", "Bernardo Silva"),
        ("Bernardo Mota Veiga de Carvalho e Silva", None, "Bernardo Silva"),
        ("Harry Kane", None, "Harry Kane"),
        ("Rodri", "", "Rodri"),
        (None, None, None),
    ],
)
def test_display_name(full, nick, expected):
    assert display_name(full, nick) == expected


def test_flatten_lineups():
    rows = {r["player_id"]: r for r in flatten_lineups(str(FIXTURES / "mini_lineups.json"), MINI_MATCH_ID)}
    assert len(rows) == 10
    assert rows[109]["display_name"] == "Nine" and rows[109]["started"] and rows[109]["appeared"]
    assert rows[114]["display_name"] == "Fourteen Sub"
    assert rows[114]["started"] is False and rows[114]["appeared"] is True
    assert rows[130]["appeared"] is False and rows[130]["first_position"] is None
    assert rows[201]["team_id"] == 9002 and rows[201]["first_position"] == "Goalkeeper"


def test_flatten_matches_optional_keys():
    with open(FIXTURES / "mini_matches.json", encoding="utf-8") as fh:
        (m,) = flatten_matches(json.load(fh))
    assert m["stadium"] is None and m["referee"] is None and m["match_week"] is None
    assert m["has_360"] is False  # "scheduled" is not "available"
    assert m["stage"] == "Final" and m["match_date"].isoformat() == "2030-06-01"
    assert m["max_period"] is None and m["decided_by"] is None
