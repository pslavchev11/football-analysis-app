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
  analytics/    scope prelude, team metrics, baseline, players, charts, profile
  findings/     rule table, pure engine, deterministic report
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

## Analytics rules

- **Analytics SQL starts from `scope.prelude()` and reads `ev`, never `events`.** `ev` is already
  limited to the sample and to `period <= max_period`, never holds period 5, and carries `t_abs`
  (continuous seconds since kick-off). Use `scope.query(scope, sql)`.
- Per-90 values divide by real minutes (`match_len.match_min`), never by `matches * 90`.
- Team xG metrics are non-penalty. Goals keep penalties and own goals so they match the scoreline.
- PPDA: the opponent's build-up passes are `x <= 72` in their rows; the pressing team's defensive
  actions in that same zone are `x >= 48` in its own rows. Both sides with `x <= 72` looks plausible
  and is wrong.
- `play_pattern` describes the possession, not the shot. Set-piece shots come from
  `setpieces.SET_PIECE_CTES` (15-second window), nowhere else.
- The baseline is cached per `(competition_id, season_id, max_period)` and includes the focus team;
  do not turn it into leave-one-out. It is invalid for `single_team` coverage or fewer than 8 teams;
  then there are no z-scores, no ranks and no player attributes.
- `findings/engine.py` is pure (profile dict in, findings out) and tested offline. A new rule needs an
  entry in `findings/rules.py`, a stable new ID (never reuse or renumber), a report section, and a
  threshold test. Every number in a finding must come from the profile, chart or player payloads.
- The report only arranges findings' `implication` strings. It never adds a claim.
- The API returns `null` for a metric with a zero denominator; never 0 and never NaN.
- "Pass share" is a pass-count proxy. Do not label it possession.

## Working here

- Commands are in the Makefile; the README has the equivalents for machines without `make` or `uv`.
- New ingest columns need an explicit entry in `ingest/schema.py`; never rely on type inference.
- Tests that need real data carry `@pytest.mark.data` and are skipped when Euro 2024 is not ingested.
  Anything that can be tested on the synthetic fixtures should be.
- **Run `make test` before finishing**, and `make lint`.
