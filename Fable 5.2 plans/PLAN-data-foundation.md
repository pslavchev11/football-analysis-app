# PLAN-data-foundation

**Rank: 1 of 5. Do this first.** Nothing else can be built or tested without it.
**Depends on:** nothing. **Unblocks:** all four other plans.
**Size:** about 1 to 2 working days for a careful executor.

Everything in this plan was prototyped on 2026-11-13 against the live StatsBomb open-data repository. Numbers quoted as "expected" are real results, not estimates.

---

## 0. Shared ground truth (identical in all five plans)

**Product.** ScoutIQ is a local-first opponent-analysis workstation for football coaches and analysts. Three jobs: (1) profile an opponent from event data, (2) show the evidence behind every claim, (3) follow a match day. It runs entirely on localhost. There is no LLM in these five plans: the app must be fully useful with deterministic analytics first.

**Repo layout (create exactly this):**

```
scoutiq/
├─ README.md  Makefile  .gitignore  .env.example  CLAUDE.md
├─ PRODUCT.md  DESIGN.md                (written in PLAN-design-system)
├─ backend/
│  ├─ pyproject.toml
│  ├─ scoutiq/
│  │  ├─ config.py  store.py
│  │  ├─ ingest/      (this plan)
│  │  ├─ analytics/   (PLAN-analytics-findings)
│  │  ├─ findings/    (PLAN-analytics-findings)
│  │  ├─ live/        (PLAN-live-match-centre)
│  │  └─ api/         main.py + routers/
│  └─ tests/
├─ frontend/                            (PLAN-design-system, PLAN-opponent-hub)
└─ data/                                (gitignored) raw/  parquet/  app.db
```

**Stack, with versions verified on npm/PyPI on 2026-11-13.** Use these majors. Several are newer than most training data, so read the package's current docs before writing code against them; do not downgrade to an older major to match memory.

| Layer | Choice |
|---|---|
| Backend | Python 3.12, FastAPI 0.162, DuckDB 2.0, PyArrow 26, httpx 0.28, uvicorn 0.54, pydantic 2.14, pytest 9.2, ruff 0.17, `uv` 0.13 as package manager |
| Frontend | Vite 8.3, React 19.3, TypeScript 7.0, Tailwind CSS 4.3 (`@tailwindcss/vite`), react-router 8.5, @tanstack/react-query 5.107, vitest 5.1 |

**Conventions.**
- API prefix `/api`, backend on `127.0.0.1:8000`, frontend dev server on `5173` with a Vite proxy for `/api`.
- Pitch coordinates are StatsBomb's: x 0 to 120 (length), y 0 to 80 (width). **Every team always attacks toward x = 120.** y = 0 is the attacking team's left touchline.
- IDs are StatsBomb integer IDs (`match_id`, `team_id`, `player_id`, `competition_id`, `season_id`).
- A "competition-season" is the pair `(competition_id, season_id)`. Dev default is Euro 2024 = `(55, 282)`. The realistic opponent-analysis set is Premier League 2015/16 = `(2, 27)`.

---

## 1. Goal

A fresh clone can run three commands and get a working data API:

```
make setup
make ingest SET=euro2024
make api
```

After that, `GET /api/competitions/55/282/teams` returns 24 teams, and DuckDB can answer any analytics query over a flat, typed `events` table in milliseconds.

Out of scope: any analytics beyond row counts (that is PLAN-analytics-findings), any UI, 360 freeze-frame data, tracking data.

---

## 2. Files to touch

All paths are relative to the repo root. All are new.

| File | Purpose |
|---|---|
| `.gitignore` | ignore `data/`, `.venv/`, `node_modules/`, `dist/`, `__pycache__/`, `.env`, `*.duckdb` |
| `.env.example` | `SCOUTIQ_DATA_DIR=./data` |
| `README.md` | quick start, data attribution (see step 9) |
| `CLAUDE.md` | agent rules (see step 9) |
| `Makefile` | `setup`, `ingest`, `api`, `test`, `lint` |
| `backend/pyproject.toml` | package + deps + pytest config |
| `backend/scoutiq/__init__.py` | empty |
| `backend/scoutiq/config.py` | paths from env |
| `backend/scoutiq/ingest/__init__.py` | empty |
| `backend/scoutiq/ingest/schema.py` | PyArrow schemas for every table |
| `backend/scoutiq/ingest/download.py` | resumable downloader |
| `backend/scoutiq/ingest/flatten.py` | JSON to rows |
| `backend/scoutiq/ingest/build.py` | orchestrates one competition-season into Parquet |
| `backend/scoutiq/ingest/__main__.py` | CLI |
| `backend/scoutiq/store.py` | DuckDB connection + views over Parquet |
| `backend/scoutiq/api/__init__.py` | empty |
| `backend/scoutiq/api/main.py` | FastAPI app |
| `backend/scoutiq/api/routers/catalog.py` | competitions, teams, matches |
| `backend/scoutiq/api/routers/matches.py` | match detail, events |
| `backend/tests/conftest.py` | fixtures, `data` marker |
| `backend/tests/fixtures/mini_match.json` | hand-written synthetic events (step 8) |
| `backend/tests/test_flatten.py` | offline unit tests |
| `backend/tests/test_ingest_euro2024.py` | integration tests, marked `data` |
| `backend/tests/test_api.py` | API tests, marked `data` |

---

## 3. Data source facts you must design around

Source: `https://raw.githubusercontent.com/statsbomb/open-data/master/data/`

| Path | Content |
|---|---|
| `competitions.json` | 80 competition-season rows (index last updated 2026-05-26) |
| `matches/{competition_id}/{season_id}.json` | match list for one competition-season |
| `events/{match_id}.json` | about 3,500 to 4,300 events, about 2.9 MB each |
| `lineups/{match_id}.json` | two teams, full squads with position intervals |
| `three-sixty/{match_id}.json` | about 7 MB each. **Do not download in this plan.** |

Measured sizes: Euro 2024 is 51 matches, 102 files, 161 MB raw, and downloads in under 5 seconds with 8 workers. It flattens to 187,924 event rows in about 4 seconds and an 8 to 9 MB zstd Parquet file. Premier League 2015/16 is 380 matches, so expect about 1.1 GB raw and about 65 MB Parquet.

**Do not `git clone` the open-data repository.** It is several GB with history. Fetch individual files.

---

## 4. Target schema

Parquet is the store. DuckDB only reads it.

```
data/parquet/
├─ competitions.parquet
├─ matches/competition_id=55/season_id=282/part-0.parquet
├─ lineups/competition_id=55/season_id=282/part-0.parquet
└─ events/competition_id=55/season_id=282/part-0.parquet
```

One directory per competition-season means re-ingesting a season is an atomic directory swap and never touches other seasons.

### 4.1 `events` (41 columns)

Use exactly this PyArrow schema. An explicit schema is mandatory (see edge case E7).

```python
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
```

Column meanings that are not obvious:
- `idx` is StatsBomb's `index`, monotonic across the whole match. **It is the only safe sort key.**
- `ts_seconds` is seconds since the start of *that period* (it resets every period).
- `outcome` and `sub_type` are the `outcome.name` and `type.name` of the event's detail object (`pass`, `shot`, `duel`, ...). For passes and ball receipts with no outcome object, store the literal string `Complete`.
- `extra` is a compact JSON string of every detail key that was not promoted to a column (for example `{"aerial_won":true}` or `{"technique":{"id":108,"name":"Through Ball"}}`). Null when empty.
- `formation` is an integer such as `4231`, `442`, `41212`; only set on `Starting XI` and `Tactical Shift` rows.

### 4.2 `matches`

`match_id int32, match_date date32, kick_off string, stage string, match_week int16, home_team_id int32, home_team_name string, away_team_id int32, away_team_name string, home_score int16, away_score int16, stadium string, referee string, has_360 bool, max_period int8, decided_by string, shootout_home int16, shootout_away int16`

- `has_360` is true only when `match_status_360 == "available"`.
- `max_period`, `decided_by`, `shootout_home`, `shootout_away` are **derived from the events** during the build (see step 6).
- `decided_by` is `regular` when `max_period <= 2`, `extra_time` when it is 3 or 4, `penalties` when it is 5.

### 4.3 `lineups`

`match_id int32, team_id int32, player_id int32, player_name string, player_nickname string, display_name string, jersey_number int16, started bool, appeared bool, first_position string`

- `started` is true if any entry in `positions` has `start_reason == "Starting XI"`.
- `appeared` is true if `positions` is non-empty.
- `first_position` is `positions[0].position` or null.
- `display_name`: nickname if present; else the full name if it has two tokens or fewer; else first token + last token.

### 4.4 `competitions`

One row per ingested competition-season: `competition_id, season_id, competition_name, season_name, country_name, international, gender, n_matches, n_teams, coverage, focus_team_id`.

- `international` is the source's `competition_international` boolean. Do not infer it from `country_name`: the Euros have `country_name = "Europe"`, the World Cup `"International"`, and the Champions League is also `"Europe"` but not international.

- `coverage` is `single_team` when one team appears in more than 90% of the matches, otherwise `full`. `focus_team_id` is that team's ID or null.

---

## 5. Reference flattener (tested, use as is)

Put this in `backend/scoutiq/ingest/flatten.py`. It reproduced 187,924 rows with zero duplicate `event_id`s on Euro 2024.

```python
import json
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
```

---

## 6. Implementation order

Do the steps in order. Each ends with a check you can run.

**Step 1. Scaffold.**
Create the layout from section 0. `backend/pyproject.toml`: project name `scoutiq`, `requires-python = ">=3.12"`, dependencies `fastapi>=0.162,<1`, `uvicorn[standard]>=0.54`, `duckdb>=2.0,<3`, `pyarrow>=26`, `httpx>=0.28`, `pydantic>=2.14`; dev group `pytest>=9.2`, `ruff>=0.17`. Pytest config: `testpaths = ["tests"]`, `markers = ["data: needs ingested Euro 2024 Parquet"]`.
Makefile: `setup` runs `cd backend && uv sync`; `ingest` runs `cd backend && uv run python -m scoutiq.ingest --set $(SET)`; `api` runs `cd backend && uv run uvicorn scoutiq.api.main:app --reload --port 8000`; `test` runs `cd backend && uv run pytest`; `lint` runs `cd backend && uv run ruff check .`. If `uv` is not installed, fall back to `python3.12 -m venv .venv && .venv/bin/pip install -e ".[dev]"` and say so in the README.
*Check:* `make setup` exits 0.

**Step 2. `config.py`.**
`DATA_DIR = Path(os.environ.get("SCOUTIQ_DATA_DIR", <repo root>/data)).resolve()`, plus `RAW_DIR = DATA_DIR/"raw"/"statsbomb"`, `PARQUET_DIR = DATA_DIR/"parquet"`. Compute the repo root from `__file__`, not from the current working directory.

**Step 3. `schema.py`.**
`EVENT_SCHEMA` from 4.1 plus `MATCH_SCHEMA`, `LINEUP_SCHEMA`, `COMPETITION_SCHEMA` from 4.2 to 4.4.

**Step 4. `download.py`.**
`download(paths: list[str], workers: int = 8) -> DownloadReport`. For each relative path: skip if the target file exists and is non-empty; otherwise GET with a 60 s timeout, write to `<target>.part`, then `os.replace` to the final name. Retry up to 4 times with backoff of 1, 2, 4, 8 seconds on any exception or status of 429 or 5xx. A 404 is recorded as `missing`, not retried, and does not abort the run. Use one shared `httpx.Client` and a `ThreadPoolExecutor`.
*Check:* run it twice for `competitions.json`; the second run reports 0 downloaded, 1 skipped.

**Step 5. `flatten.py`.**
Paste the reference from section 5. Add `flatten_lineups(path, match_id) -> list[dict]` and `flatten_matches(json_list) -> list[dict]` following 4.2 and 4.3. In `flatten_matches`, read `stadium` and `referee` with `.get` (both keys can be absent) and leave the four derived columns null for now.

**Step 6. `build.py`.**
`build_competition_season(cid, sid, refresh=False)`:
1. Download `competitions.json` and `matches/{cid}/{sid}.json`. If the pair is not in `competitions.json`, raise a clear error listing valid pairs.
2. Download `events/{id}.json` and `lineups/{id}.json` for every match.
3. Write events with a streaming `pyarrow.parquet.ParquetWriter` (zstd), one `write_table` per match, into `PARQUET_DIR/events/competition_id={cid}/season_id={sid}.tmp/part-0.parquet`. Do not accumulate all matches in memory.
4. While streaming, collect per match: `max_period = max(period)`, and shootout goals per team = count of rows with `type == "Shot"`, `period == 5`, `outcome == "Goal"`. Fill the derived columns of the matches rows.
5. Write `matches` and `lineups` Parquet the same way.
6. Swap each `.tmp` directory into place (`shutil.rmtree` old, `os.replace` new).
7. Rebuild `competitions.parquet` from scratch by scanning every `matches/competition_id=*/season_id=*` directory that exists and joining names from `competitions.json`. Compute `coverage` and `focus_team_id` as defined in 4.4.
8. Print a summary: matches, events, missing files, elapsed seconds.

A match whose events file is `missing` is dropped from `matches` with a printed warning.

**Step 7. CLI (`__main__.py`).**
`python -m scoutiq.ingest --set euro2024` where named sets are `euro2024 = (55, 282)`, `pl1516 = (2, 27)`, `wc2022 = (43, 106)`. Also `--competition N --season N`, `--list` (prints the 80 available pairs with match counts where known), `--refresh` (re-download), `--workers N`.
*Check:* `make ingest SET=euro2024` prints `51 matches, 187924 events, 0 missing`.

**Step 8. `store.py`.**
- `get_connection()` returns a process-wide `duckdb.connect(":memory:")`, created once, with views built by `refresh_views()`.
- `refresh_views()` creates `events`, `matches`, `lineups` as `SELECT * FROM read_parquet('<dir>/*/*/*.parquet', hive_partitioning=true, union_by_name=true)` and `competitions` over the single file. **If a glob matches no files, create an empty table with the right columns instead** (`CREATE OR REPLACE TABLE events AS SELECT * FROM <empty arrow table with EVENT_SCHEMA plus competition_id/season_id BIGINT>`).
- `cursor()` returns `get_connection().cursor()`. Every request handler must use its own cursor.
- `data_ready()` returns true when `competitions` has at least one row.

**Step 9. API.**
`main.py`: create the app, call `refresh_views()` on startup, include routers under `/api`, add `POST /api/admin/refresh` that calls `refresh_views()` (so a new ingest shows up without a restart). Endpoints:

| Method and path | Returns |
|---|---|
| `GET /api/health` | `{"status":"ok","data_ready":bool,"competition_seasons":int}` |
| `GET /api/competitions` | list of `competitions` rows |
| `GET /api/competitions/{cid}/{sid}/teams` | `[{"team_id","name","n_matches"}]` sorted by name |
| `GET /api/competitions/{cid}/{sid}/matches?team_id=` | match rows, newest first, each shaped `{"match_id","date","kick_off","stage","match_week","home":{"id","name","score"},"away":{...},"decided_by","shootout":{"home","away"} or null,"has_360"}` |
| `GET /api/matches/{match_id}` | the match object plus `"lineups":{"home":[...],"away":[...]}` (only `appeared` players, starters first) |
| `GET /api/matches/{match_id}/events?types=&team_id=&period=&limit=` | event rows ordered by `idx`; `types` is comma-separated; `limit` default 5000, max 10000 |

Unknown IDs return 404 with `{"detail": "..."}`. When `data_ready` is false, catalogue endpoints return an empty list and `/api/health` says so; they never 500.

README must include: quick start; the line "Data: StatsBomb Open Data (github.com/statsbomb/open-data). Read their LICENSE.pdf before any commercial use; attribution is required wherever the data is shown."
`CLAUDE.md` must include: the conventions from section 0; "sort events by `idx`"; "exclude `period = 5` from all match statistics"; "never write to `data/parquet` outside `scoutiq.ingest`"; "run `make test` before finishing".

**Step 10. Tests.** See section 8.

---

## 7. Edge cases found while exploring (a weaker model will miss these)

**E1. Penalty shootouts are period 5 and look like normal shots.** In Portugal v Slovenia (match 3941020) the stored score is 0–0, yet summing `statsbomb_xg` over all shots gives 7.14; excluding period 5 gives 2.44. Three Euro 2024 matches have a period 5. Shootout kicks have `type = "Shot"`, `sub_type = "Penalty"`. Never count period 5 in goals, shots or xG.

**E2. The match clock overlaps between periods.** First-half stoppage time runs to minute 47, and the second half starts again at minute 45. `timestamp` resets to `00:00:00` each period. Sorting by `(minute, second)` interleaves the two halves. Sort by `idx`.

**E3. Own goals are two events with no shot.** `Own Goal For` (team that benefits) and `Own Goal Against` (team that conceded). Euro 2024 has 10 of each. Goals for a team = shots with `outcome = 'Goal'` and `period < 5`, plus `Own Goal For` rows. This reconciles with `home_score`/`away_score` for 51 of 51 matches.

**E4. Most league "seasons" in the open data are one club's matches.** Bundesliga 2023/24 is 34 matches, all Bayer Leverkusen. La Liga 2020/21 is 35 matches, all Barcelona. Ligue 1 2022/23 is 32, all PSG. MLS 2023 is 6, all Inter Miami. Bundesliga 2015/16 is also only 34. Every other team in those sets has at most 2 matches, both against the same opponent. Full leagues: Premier League 2015/16 (380), La Liga 2015/16 (380), Serie A 2015/16 (380), Ligue 1 2015/16 (**377, not 380**). That is why `competitions.coverage` exists, and why hard-coding "38 matches per team" is wrong.

**E5. `match_available_360` does not mean the 360 file exists.** Premier League 2015/16 matches carry `match_status_360` of `scheduled` or `processing`. Only `available` is real.

**E6. DuckDB takes an exclusive file lock.** A second process cannot open a `.duckdb` file while another holds it, even read-only (verified: `IO Error: Could not set lock on file`). So the API must not own a database file. In-memory connection plus Parquet views means ingest and API can run at the same time.

**E7. Per-match type inference breaks concatenation.** In a single match, `card` or `shot_end_z` can be entirely null, and PyArrow then infers a `null` type that will not append to the next match's `string`. Always pass `schema=EVENT_SCHEMA`.

**E8. `read_parquet` on an empty glob raises**, it does not return zero rows. A fresh clone with no data would crash the API at startup without the empty-table fallback in step 8.

**E9. Half the players have no nickname.** In one match, 26 of 51 squad members had `player_nickname = null`, and legal names are long ("Bernardo Mota Veiga de Carvalho e Silva"). Hence `display_name`.

**E10. Lineup position intervals are unreliable.** Seen in real data: an interval `from 116:53 (period 4)` `to 64:39 (period 2)`. Do not compute minutes played from `positions[].from/to`. PLAN-analytics-findings derives minutes from events instead.

**E11. Administrative events are duplicated per team and have no location.** `Half Start` and `Half End` appear once per team per period; `Starting XI` twice per match. `Half Start`, `Half End`, `Substitution`, `Tactical Shift`, `Injury Stoppage`, `Starting XI`, `Player On`, `Player Off`, `Bad Behaviour` have null `x`/`y`. 864 of 187,924 Euro 2024 events have no `player_id`.

**E12. Shot end locations are 3D, pass end locations are 2D.** Index `[2]` only when length is 3.

**E13. `kick_off` is venue-local time with no timezone.** Store it as a string and display it as given. Do not convert it.

**E14. DuckDB treats `minutes` (and other interval units such as `seconds`, `hours`) as keywords.** `SELECT sum(x)/60.0 minutes` is a parser error; write `AS match_min`. This bit during prototyping.

**E16. A team can score zero in a shootout.** Slovenia missed all three kicks against Portugal, so a `GROUP BY team` over period-5 goals returns no row for them. When `max_period = 5`, default both shootout counts to 0 (Portugal 3, Slovenia 0), and leave both null when there was no shootout. Other real values to test against: England 5, Switzerland 3; France 5, Portugal 3.

**E15. Missing optional keys.** `metadata.data_version` is absent on one Serie A 2015/16 match (verified), so match-level metadata is not uniform. Treat `referee`, `stadium`, `match_week` and everything under `metadata` as optional and read them with `.get`.

---

## 8. Tests and acceptance criteria

### 8.1 Offline unit tests (`make test` with no data present must pass)

`tests/fixtures/mini_match.json` is **hand-written** (do not copy a real StatsBomb file into the repo). It contains about 14 events in valid StatsBomb shape covering: `Starting XI` with `tactics.formation`; a completed pass (no `outcome` key); an incomplete pass; a pass with `type.name = "Corner"`; a carry; a pressure with top-level `counterpress: true`; an open-play shot with a 3-element `end_location` and `statsbomb_xg`; a period-5 penalty shot with `outcome.name = "Goal"`; an `Own Goal For`; a `Substitution` with `replacement`; a `Foul Committed` with a `card`; a `Half End` with no location.

`test_flatten.py` asserts, for that file: the table has the 41 schema columns in order; the completed pass has `outcome == "Complete"`; the corner has `sub_type == "Corner"`; the shot has `shot_end_z` not null and the pass has it null; the period-5 row keeps `period == 5`; `Half End` has null `x`; the card row has `card` set; `extra` is valid JSON or null.

`test_api.py` (non-data part): with `SCOUTIQ_DATA_DIR` pointed at an empty temp dir, `GET /api/health` is 200 with `data_ready == false` and `GET /api/competitions` is 200 with `[]`.

### 8.2 Integration tests (marked `data`, auto-skipped when Euro 2024 is not ingested)

Expected values as of 2026-11-13. If StatsBomb revises the data, small drifts in the xG figure are acceptable; the counts should hold.

| Assertion | Expected |
|---|---|
| rows in `matches` for (55, 282) | 51 |
| rows in `events` for (55, 282) | 187,924 |
| distinct `event_id` count equals row count | true |
| distinct teams | 24 |
| matches with `max_period = 5` | 3 |
| `decided_by = 'penalties'` matches | Portugal–Slovenia (0–0), Portugal–France (0–0), England–Switzerland (1–1) |
| shots with `period < 5` | 1,316 |
| rows with `card` not null | 232 |
| `Own Goal For` rows | 10 |
| goal reconciliation (E3) equals stored score | 51 of 51 matches |
| Spain (`team_id = 772`) sum of `shot_xg`, `period < 5` | 10.56 (±0.05) |
| `Starting XI` rows | 102 |
| `competitions.coverage` for (55, 282) | `full` |

### 8.3 Manual acceptance (what you verify by hand)

1. `make setup && make ingest SET=euro2024` finishes in under 2 minutes on a normal connection and prints `51 matches, 187924 events, 0 missing`.
2. Running `make ingest SET=euro2024` again downloads nothing and still succeeds.
3. `make api`, then `curl -s localhost:8000/api/competitions/55/282/teams | python -m json.tool | grep -c team_id` prints `24`.
4. `curl -s "localhost:8000/api/matches/3941020"` shows `"decided_by": "penalties"` and a `shootout` object whose two numbers sum to 3.
5. `curl -s "localhost:8000/api/matches/3941020/events?types=Shot&period=5"` returns exactly 6 rows.
6. With the API still running, `make ingest SET=wc2022` succeeds (proves E6), and after `curl -X POST localhost:8000/api/admin/refresh`, `/api/competitions` lists two competition-seasons.
7. `make test` passes, and `make lint` is clean.
8. `du -sh data/parquet` is under 30 MB with Euro 2024 and World Cup 2022 ingested.
