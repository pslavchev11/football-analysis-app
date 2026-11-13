"""Offline end-to-end build over the synthetic fixtures (raw files are pre-seeded, so no network)."""

import pyarrow.parquet as pq
import pytest

from scoutiq import config, store
from scoutiq.ingest.build import IngestError, build_competition_season, decided_by, season_dir
from scoutiq.ingest.schema import COMPETITION_SCHEMA, EVENT_SCHEMA, LINEUP_SCHEMA, MATCH_SCHEMA

from .conftest import MINI, MINI_MATCH_ID


def test_build_writes_typed_parquet(mini_ingested):
    assert (mini_ingested.matches, mini_ingested.events, mini_ingested.missing) == (1, 16, [])
    for table, schema in [("events", EVENT_SCHEMA), ("matches", MATCH_SCHEMA), ("lineups", LINEUP_SCHEMA)]:
        assert pq.read_schema(season_dir(table, *MINI) / "part-0.parquet").equals(schema)
    assert pq.read_schema(config.PARQUET_DIR / "competitions.parquet").equals(COMPETITION_SCHEMA)
    assert not (config.PARQUET_DIR / ".staging" / "999-1").exists()


def test_derived_match_columns(mini_ingested):
    (m,) = pq.read_table(season_dir("matches", *MINI) / "part-0.parquet").to_pylist()
    assert m["max_period"] == 5 and m["decided_by"] == "penalties"
    # the away side scored none of its kicks: must be 0, not null
    assert (m["shootout_home"], m["shootout_away"]) == (1, 0)


def test_competitions_row(mini_ingested):
    (c,) = store.fetch_dicts("SELECT * FROM competitions")
    assert (c["competition_id"], c["season_id"], c["n_matches"], c["n_teams"]) == (999, 1, 1, 2)
    assert c["competition_name"] == "Test Cup" and c["international"] is False
    # with a single match both teams appear in 100% of matches, so it reads as single-team coverage
    assert c["coverage"] == "single_team" and c["focus_team_id"] in (9001, 9002)


def test_rebuild_is_idempotent(mini_ingested):
    again = build_competition_season(*MINI)
    assert (again.matches, again.events) == (1, 16)
    assert store.fetch_dicts("SELECT count(*) AS n FROM events")[0]["n"] == 16
    assert store.fetch_dicts("SELECT count(*) AS n FROM competitions")[0]["n"] == 1


def test_views_expose_partition_columns(mini_ingested):
    (r,) = store.fetch_dicts("SELECT DISTINCT competition_id, season_id, match_id FROM events")
    assert (r["competition_id"], r["season_id"], r["match_id"]) == (999, 1, MINI_MATCH_ID)


def test_unknown_pair_lists_valid_ones(mini_raw):
    with pytest.raises(IngestError, match=r"\(999, 1\)"):
        build_competition_season(1, 2)


@pytest.mark.parametrize(
    ("period", "expected"),
    [(1, "regular"), (2, "regular"), (3, "extra_time"), (4, "extra_time"), (5, "penalties")],
)
def test_decided_by(period, expected):
    assert decided_by(period) == expected
