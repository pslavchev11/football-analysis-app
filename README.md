# ScoutIQ

A local-first opponent-analysis workstation for football coaches and analysts. It profiles an
opponent from event data, shows the evidence behind every claim, and follows a match day.
Everything runs on localhost.

**Status:** the data foundation, the analytics and findings API, and the design system (tokens,
app shell, primitives, the pitch) are in place. The opponent screens and the live match centre
come next.

## Quick start

Requires Python 3.12 and either [uv](https://docs.astral.sh/uv/) or nothing else (a plain venv is
used when `uv` is not installed).

```
make setup
make ingest SET=euro2024
make api
```

Then:

```
curl -s localhost:8000/api/health
curl -s localhost:8000/api/competitions/55/282/teams
```

Interactive API docs are at <http://127.0.0.1:8000/docs>.

### Without make (for example on Windows)

The Makefile only wraps these commands. Run them from `backend/`:

| Task | With uv | With a plain venv (Windows shown; use `.venv/bin/python` elsewhere) |
|---|---|---|
| setup | `uv sync` | `py -3.12 -m venv .venv` then `.venv\Scripts\python -m pip install -e . --group dev` |
| ingest | `uv run python -m scoutiq.ingest --set euro2024` | `.venv\Scripts\python -m scoutiq.ingest --set euro2024` |
| api | `uv run python -m uvicorn scoutiq.api.main:app --reload --port 8000` | `.venv\Scripts\python -m uvicorn scoutiq.api.main:app --reload --port 8000` |
| test | `uv run python -m pytest` | `.venv\Scripts\python -m pytest` |
| lint | `uv run python -m ruff check .` | `.venv\Scripts\python -m ruff check .` |

`pip install --group` needs pip 25.1 or newer (`python -m pip install --upgrade pip`).

## Ingesting data

```
python -m scoutiq.ingest --set euro2024        # Euro 2024, 51 matches, the dev default
python -m scoutiq.ingest --set wc2022          # World Cup 2022, 64 matches
python -m scoutiq.ingest --set pl1516          # Premier League 2015/16, 380 matches, about 1.1 GB raw
python -m scoutiq.ingest --competition 11 --season 27
python -m scoutiq.ingest --list                # every available competition-season
```

- Downloads are resumable: files already in `data/raw` are skipped, so re-running is cheap.
  `--refresh` downloads them again; `--workers N` sets the parallelism.
- Each competition-season is rebuilt whole and swapped into place, so re-ingesting one never
  touches another.
- The API can stay up during an ingest. Afterwards run
  `curl -X POST localhost:8000/api/admin/refresh` (or restart it) to see the new data.
- Most league "seasons" in the open data cover a single club's matches (for example Bundesliga
  2023/24 is Bayer Leverkusen only). `GET /api/competitions` reports this as
  `coverage: "single_team"` with a `focus_team_id`.

Data lives under `data/` (gitignored); set `SCOUTIQ_DATA_DIR` to move it.

```
data/
├─ raw/statsbomb/        downloaded JSON, kept so builds are repeatable offline
└─ parquet/
   ├─ competitions.parquet
   ├─ matches/competition_id=55/season_id=282/part-0.parquet
   ├─ lineups/competition_id=55/season_id=282/part-0.parquet
   └─ events/competition_id=55/season_id=282/part-0.parquet
```

## API

| Method and path | Returns |
|---|---|
| `GET /api/health` | `{"status", "data_ready", "competition_seasons"}` |
| `GET /api/competitions` | ingested competition-seasons |
| `GET /api/competitions/{cid}/{sid}/teams` | `[{"team_id", "name", "n_matches"}]`, sorted by name |
| `GET /api/competitions/{cid}/{sid}/matches?team_id=` | matches, newest first |
| `GET /api/matches/{match_id}` | the match plus the lineups of players who appeared |
| `GET /api/matches/{match_id}/events?types=&team_id=&period=&limit=` | events ordered by `idx` |
| `GET /api/matches/{match_id}/summary?max_period=` | both teams' metrics for that match and the xG timeline (`max_period=1` is halftime) |
| `POST /api/admin/refresh` | re-reads what is on disk and clears the cached baselines |

### Opponent analysis

Every team endpoint takes `competition_id` and `season_id` (required) and the sample filters
`last_n`, `venue` (`home`/`away`) and `max_period` (1 = first halves only, 2 = regulation, 4 = all).

| Endpoint | Returns |
|---|---|
| `GET /api/teams/{team_id}/profile` | about 20 metrics, each with the competition mean, sd, z-score and rank, plus the sample and its confidence |
| `GET /api/teams/{team_id}/findings` | rule-based statements with stable IDs (`F01`...), severity, implication and the chart that proves each |
| `GET /api/teams/{team_id}/players` | minutes, per-90 output and six 1 to 20 attributes (percentiles by position, not scouting grades) |
| `GET /api/teams/{team_id}/charts/{name}` | `shots` (`side=for\|against`), `pressure_grid`, `pass_network`, `entries`, `formations` |
| `GET /api/teams/{team_id}/report` | the findings arranged into a game plan; it adds no claims of its own |

```
curl -s "localhost:8000/api/teams/768/findings?competition_id=55&season_id=282"
```

In a single-club dataset there is no league average: `baseline.valid` is `false`, metrics come
without z-scores, and only the findings that need no baseline are returned.

## Frontend

Requires Node 22 or newer. The dev server runs on <http://localhost:5173> and proxies `/api` to
the backend on port 8000.

| Task | With make | Without (from `frontend/`) |
|---|---|---|
| install | `make web-setup` | `npm install` |
| dev server | `make web` | `npm run dev` |
| production build | `make web-build` | `npm run build` |
| tests and lint | `make web-test` | `npm test` then `npm run lint` |

<http://localhost:5173/kit> (dev only) shows every primitive on real Euro 2024 values.

## Design

`DESIGN.md` is the design system (tokens, type, density, components, pitch orientation) and
`PRODUCT.md` is the product context. Read both before any UI work. Two tools are installed in
`.claude/skills` and are used the same way every time:

- **Taste Skill v1** is opt-in and must be called by name at the start of a UI session:

  ```
  /design-taste-frontend-v1
  Dials for this project: DESIGN_VARIANCE 3, MOTION_INTENSITY 3, VISUAL_DENSITY 8.
  Project overrides (these win over the skill's defaults): stack is Vite + React SPA, not Next.js/RSC;
  fonts are Archivo Variable and JetBrains Mono Variable; the app shell is full-width (no max-w container);
  skill sections 4, 8 and 9 (magnetic physics, creative arsenal, motion-engine bento) do not apply;
  all colours, sizes and radii come from frontend/src/styles/tokens.css and DESIGN.md.
  ```

  Use the classic v1 only. The current `design-taste-frontend` release is a website builder and
  must not be installed here.

- **Impeccable** provides `/impeccable critique`, `/impeccable audit` and a deterministic detector.
  With the API (`make api`) and the dev server running, check a UI change with `make design-check`,
  or without make, from the **repo root** (the detector reads `.impeccable/config.json` and
  `DESIGN.md` from the working directory):

  ```
  curl -f http://127.0.0.1:8000/api/health
  npx -y impeccable detect frontend/src/
  npx -y impeccable detect http://localhost:5173/kit
  npx -y impeccable detect http://localhost:5173/c/55/282
  npx -y impeccable detect http://localhost:5173/c/55/282/team/772
  npx -y impeccable detect http://localhost:5173/c/55/282/team/772/chances
  npx -y impeccable detect http://localhost:5173/match/3943043
  ```

  The app routes need the API: without it they render their error state and pass trivially, so the
  check refuses to run. The kit's `LiveDot` exception is keyed to port 5173.

  Exit code 0 is clean, 2 means findings, 1 means a target could not be scanned. The source scan is
  regex only; the URL scan is the real check and needs Chrome or Edge. Detector exceptions live in
  `.impeccable/config.json`, each with a written reason.

A UI change is done when `npm run build`, `npm test` and the design check all pass.

## Tests

`make test` runs everything. Tests that need real data are marked `data` and are skipped until
Euro 2024 is ingested; the rest run offline against small synthetic fixtures.

## Data

Data: StatsBomb Open Data (github.com/statsbomb/open-data). Read their LICENSE.pdf before any commercial use; attribution is required wherever the data is shown.
