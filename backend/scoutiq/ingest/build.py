"""Build one competition-season from raw StatsBomb JSON into Parquet.

Layout: ``<PARQUET_DIR>/<table>/competition_id=N/season_id=N/part-0.parquet`` plus a single
``competitions.parquet``. A season is written into a staging directory and swapped in whole,
so a re-ingest never touches other seasons and readers never see a half-written one.
"""

import json
import os
import re
import shutil
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from .. import config
from .download import DownloadReport, download, raw_path
from .flatten import flatten_lineups, flatten_match_file, flatten_matches
from .schema import COMPETITION_SCHEMA, EVENT_SCHEMA, LINEUP_SCHEMA, MATCH_SCHEMA

TABLES = ("events", "matches", "lineups")
SINGLE_TEAM_SHARE = 0.9  # one team in more than this share of matches => "single_team" coverage


class IngestError(RuntimeError):
    pass


@dataclass
class BuildSummary:
    competition_id: int
    season_id: int
    matches: int
    events: int
    missing: list[str]
    seconds: float

    def __str__(self) -> str:
        return (f"{self.matches} matches, {self.events} events, {len(self.missing)} missing "
                f"({self.seconds:.1f}s)")


def _load_json(rel: str):
    with open(raw_path(rel), encoding="utf-8") as fh:
        return json.load(fh)


def _require(report: DownloadReport) -> None:
    if report.failed:
        shown = ", ".join(report.failed[:5]) + (" ..." if len(report.failed) > 5 else "")
        raise IngestError(f"{len(report.failed)} file(s) could not be downloaded after retries: {shown}. "
                          "Run the same command again to resume.")


def load_competition_index(workers: int = 8, refresh: bool = False) -> list[dict]:
    report = download(["competitions.json"], workers=workers, refresh=refresh)
    _require(report)
    if report.missing:
        raise IngestError("competitions.json was not found at the source")
    return _load_json("competitions.json")


def season_dir(table: str, cid: int, sid: int) -> Path:
    return config.PARQUET_DIR / table / f"competition_id={cid}" / f"season_id={sid}"


def decided_by(max_period: int | None) -> str | None:
    if max_period is None:
        return None
    if max_period <= 2:
        return "regular"
    return "extra_time" if max_period <= 4 else "penalties"


def _derive_from_events(table: pa.Table) -> tuple[int, Counter]:
    """(max period, shootout goals per team_id) for one match's events."""
    periods = table.column("period").to_pylist()
    goals: Counter = Counter()
    for period, type_, outcome, team_id in zip(
        periods, table.column("type").to_pylist(), table.column("outcome").to_pylist(),
        table.column("team_id").to_pylist(), strict=True,
    ):
        if period == 5 and type_ == "Shot" and outcome == "Goal":
            goals[team_id] += 1
    return max(periods, default=0), goals


def _swap_into_place(staged: Path, final: Path) -> None:
    final.parent.mkdir(parents=True, exist_ok=True)
    # On Windows a reader (the API) can briefly hold the old file open; retry a few times.
    for attempt in range(5):
        try:
            if final.exists():
                shutil.rmtree(final)
            os.replace(staged, final)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.5)


def build_competition_season(cid: int, sid: int, refresh: bool = False, workers: int = 8) -> BuildSummary:
    started = time.perf_counter()
    index = load_competition_index(workers=workers, refresh=refresh)
    if not any(c["competition_id"] == cid and c["season_id"] == sid for c in index):
        pairs = ", ".join(f"({c['competition_id']}, {c['season_id']})" for c in index)
        raise IngestError(f"({cid}, {sid}) is not a competition-season in StatsBomb open data. "
                          f"Valid pairs: {pairs}. Use --list to see their names.")

    matches_rel = f"matches/{cid}/{sid}.json"
    report = download([matches_rel], workers=workers, refresh=refresh)
    _require(report)
    if report.missing:
        raise IngestError(f"{matches_rel} is listed in competitions.json but missing at the source")
    match_rows = flatten_matches(_load_json(matches_rel))
    match_ids = [m["match_id"] for m in match_rows]

    files = [f"{kind}/{mid}.json" for mid in match_ids for kind in ("events", "lineups")]
    report = download(files, workers=workers, refresh=refresh)
    _require(report)
    missing = set(report.missing)
    print(f"download: {report}")

    # Staging lives outside the <table>/*/*/ globs so a running API never reads it.
    staging = config.PARQUET_DIR / ".staging" / f"{cid}-{sid}"
    if staging.exists():
        shutil.rmtree(staging)
    for table in TABLES:
        (staging / table).mkdir(parents=True)

    n_events = 0
    kept_matches, lineup_rows = [], []
    with pq.ParquetWriter(staging / "events" / "part-0.parquet", EVENT_SCHEMA, compression="zstd") as writer:
        for m in match_rows:
            mid = m["match_id"]
            if f"events/{mid}.json" in missing:
                print(f"warning: events/{mid}.json is missing at the source; dropping match {mid}")
                continue
            table = flatten_match_file(str(raw_path(f"events/{mid}.json")), mid)
            writer.write_table(table)  # one row group per match; never hold the season in memory
            n_events += table.num_rows

            max_period, shootout = _derive_from_events(table)
            m["max_period"] = max_period
            m["decided_by"] = decided_by(max_period)
            if max_period == 5:  # a team can score zero in a shootout, so default both to 0
                m["shootout_home"] = shootout.get(m["home_team_id"], 0)
                m["shootout_away"] = shootout.get(m["away_team_id"], 0)
            kept_matches.append(m)

            if f"lineups/{mid}.json" in missing:
                print(f"warning: lineups/{mid}.json is missing at the source; match {mid} has no lineups")
            else:
                lineup_rows.extend(flatten_lineups(str(raw_path(f"lineups/{mid}.json")), mid))

    pq.write_table(pa.Table.from_pylist(kept_matches, schema=MATCH_SCHEMA),
                   staging / "matches" / "part-0.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pylist(lineup_rows, schema=LINEUP_SCHEMA),
                   staging / "lineups" / "part-0.parquet", compression="zstd")

    for table in TABLES:
        _swap_into_place(staging / table, season_dir(table, cid, sid))
    shutil.rmtree(staging, ignore_errors=True)

    rebuild_competitions(index)
    summary = BuildSummary(cid, sid, len(kept_matches), n_events, sorted(missing),
                           time.perf_counter() - started)
    print(summary)
    return summary


def rebuild_competitions(index: list[dict]) -> None:
    """Rewrite competitions.parquet from scratch: one row per competition-season present on disk."""
    meta = {(c["competition_id"], c["season_id"]): c for c in index}
    rows = []
    pattern = re.compile(r"competition_id=(\d+)[\\/]season_id=(\d+)$")
    for d in sorted((config.PARQUET_DIR / "matches").glob("competition_id=*/season_id=*")):
        found = pattern.search(str(d))
        if not found or not (d / "part-0.parquet").exists():
            continue
        cid, sid = int(found.group(1)), int(found.group(2))
        t = pq.read_table(d / "part-0.parquet", columns=["home_team_id", "away_team_id"])
        appearances = Counter(t.column("home_team_id").to_pylist())
        appearances.update(t.column("away_team_id").to_pylist())
        n_matches = t.num_rows
        focus = None
        if appearances:
            team_id, count = appearances.most_common(1)[0]
            if count > SINGLE_TEAM_SHARE * n_matches:
                focus = team_id
        c = meta.get((cid, sid), {})
        rows.append({
            "competition_id": cid, "season_id": sid,
            "competition_name": c.get("competition_name"), "season_name": c.get("season_name"),
            "country_name": c.get("country_name"),
            # never infer this from country_name: the Champions League is "Europe" but not international
            "international": c.get("competition_international"),
            "gender": c.get("competition_gender"),
            "n_matches": n_matches, "n_teams": len(appearances),
            "coverage": "single_team" if focus is not None else "full", "focus_team_id": focus,
        })
    target = config.PARQUET_DIR / "competitions.parquet"
    part = target.with_name(target.name + ".part")
    pq.write_table(pa.Table.from_pylist(rows, schema=COMPETITION_SCHEMA), part, compression="zstd")
    os.replace(part, target)
