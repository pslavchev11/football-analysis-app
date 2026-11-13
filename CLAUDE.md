# ScoutIQ: rules for agents

ScoutIQ is a local-first opponent-analysis workstation for football coaches and analysts. It runs
entirely on localhost and must be fully useful with deterministic analytics; there is no LLM in it.
Plans live in `Fable 5.2 plans/`.

## Layout

```
backend/scoutiq/
  config.py     paths (read as config.X so tests can repoint them)
  store.py      in-memory DuckDB with views over Parquet
  ingest/       StatsBomb JSON -> Parquet (the only writer of data/parquet)
  api/          FastAPI app, routers under /api
backend/tests/  offline tests on synthetic fixtures + `data`-marked tests on real Euro 2024
data/           gitignored: raw/statsbomb (downloaded JSON), parquet/
```

## Conventions

- API prefix `/api`, backend on `127.0.0.1:8000`, frontend dev server on `5173` with a Vite proxy for `/api`.
- Pitch coordinates are StatsBomb's: x 0 to 120 (length), y 0 to 80 (width). **Every team always
  attacks toward x = 120.** y = 0 is the attacking team's left touchline.
- IDs are StatsBomb integer IDs (`match_id`, `team_id`, `player_id`, `competition_id`, `season_id`).
- A "competition-season" is the pair `(competition_id, season_id)`. Dev default is Euro 2024 =
  `(55, 282)`. The realistic opponent-analysis set is Premier League 2015/16 = `(2, 27)`.

## Data rules

- **Sort events by `idx`.** The match clock overlaps between periods (first-half stoppage time runs
  past minute 45 and the second half restarts at 45), and `ts_seconds` resets every period.
- **Exclude `period = 5` from all match statistics.** Shootout kicks are stored as ordinary shots.
- Goals for a team = shots with `outcome = 'Goal'` and `period < 5`, plus `Own Goal For` rows.
  Own goals have no shot event.
- **Never write to `data/parquet` outside `scoutiq.ingest`.** Parquet is the store; DuckDB only reads it.
- Never open a DuckDB database file: it takes an exclusive lock and would block ingest and API
  from running together. Use `store.cursor()` / `store.fetch_dicts()`; one cursor per request.
- Do not hard-code matches per team or per season. Most league seasons in the open data are one
  club's matches; check `competitions.coverage` (`full` or `single_team`) and `focus_team_id`.
- Do not compute minutes played from lineup position intervals; they are unreliable. Derive from events.
- Administrative events (`Starting XI`, `Half Start`, `Half End`, `Substitution`, `Tactical Shift`, ...)
  have null `x`/`y`, some have no `player_id`, and several are duplicated per team.
- `kick_off` is venue-local time with no timezone. Show it as given; never convert it.
- `events.extra` is a JSON string in Parquet; the events endpoint serves it as an object.
- In DuckDB SQL, `minutes`, `seconds`, `hours` are keywords: alias as `match_min`, not `minutes`.
- Never clone the StatsBomb open-data repository and never commit its files. Test fixtures in
  `backend/tests/fixtures` are synthetic and hand-authored.
- The stack uses current majors (DuckDB 2, PyArrow 26, FastAPI 0.162, pydantic 2.14, pytest 9).
  Read the current docs instead of downgrading to match memory.

## Working here

- Commands are in the Makefile; the README has the equivalents for machines without `make` or `uv`.
- New ingest columns need an explicit entry in `ingest/schema.py`; never rely on type inference.
- Tests that need real data carry `@pytest.mark.data` and are skipped when Euro 2024 is not ingested.
  Anything that can be tested on the synthetic fixtures should be.
- **Run `make test` before finishing**, and `make lint`.
