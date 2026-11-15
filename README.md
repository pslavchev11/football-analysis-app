# ScoutIQ

A local-first opponent-analysis workstation for football coaches and analysts. It profiles an
opponent from event data, shows the evidence behind every claim, and follows a match day.
Everything runs on localhost.

**Status:** the data foundation, the analytics and findings API, the design system, the opponent
screens and the live match centre are in place.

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

### Match day

| Endpoint | Returns |
|---|---|
| `GET /api/live/providers` | every source: whether it is on, what it can do, how much of its request budget is used. Never any key material |
| `GET /api/live/matches?start=&end=&provider=` | fixtures in a UTC range from every enabled source, plus an `errors` list: one failing source never fails the call |
| `GET /api/live/matches/{provider}/{match_id}` | one match in the normalised shape |
| `GET /api/live/stream/{provider}/{match_id}` | Server-Sent Events: a full `snapshot` whenever the match changes; closes after full time |
| `POST /api/live/replay` body `{"match_id", "speed": 1..120, "start_minute": 0..120}` | `{"session_id"}`: an ingested match played as if live |
| `GET /api/live/replay/{session_id}/summary` | the match summary as it stands in the replay (the xG timeline grows) |
| `GET /api/live/replay/{session_id}/insight?team_id=` | halftime insight: the first half against the team's earlier first halves |

```
curl -s -X POST localhost:8000/api/live/replay -H "Content-Type: application/json" -d '{"match_id": 3943043, "speed": 60}'
curl -N localhost:8000/api/live/stream/replay/<session_id>
```

## Live data

The match centre is at <http://localhost:5173/live>. It works with no setup: the replay and
OpenLigaDB need no key. Free live sources provide scores and incidents only; tactical analysis
during a match needs an event feed, which the replay demonstrates.

| Source | Key | Free allowance | Live on the free tier | What it gives | In ScoutIQ |
|---|---|---|---|---|---|
| **Replay** (ours) | none | unlimited, offline | simulated | full events, xG, positions, halftime insight | always on |
| **OpenLigaDB** | none | no published limit; ScoutIQ stays under 20 requests a minute | entered by volunteers during matches, so it can lag | fixtures, results, goals with minute and scorer; Bundesliga, 2. Bundesliga, DFB-Pokal | on by default |
| **football-data.org** v4 | free | 12 competitions, 10 requests a minute | **scores are delayed** | fixtures and results; goals, cards and line-ups are paid | on when `FOOTBALL_DATA_TOKEN` is set; everything from it is labelled "Delayed" |
| **API-Football** v3 | free | 100 requests a day | yes | events, line-ups | on when `API_FOOTBALL_KEY` is set; one fixture at a time, by ID, never polled |
| **ESPN site API** | none | undocumented | yes | scores, goals, cards | off unless `SCOUTIQ_ENABLE_ESPN=1`; unofficial, can change or stop without notice |

Not used: SofaScore and FotMob private endpoints (against their terms), TheSportsDB (live scores
are paid), Sportmonks (two leagues on the free plan). A club with a licensed event feed (StatsBomb,
Opta, Wyscout) would add it as one more provider behind the same interface.

**Keys.** Put them in `.env` at the repo root (see `.env.example`) or in the environment, then
restart the API. They are read by the backend only: the browser talks to `/api/live/*` and no key
is ever returned or logged.

- football-data.org: register at <https://www.football-data.org/client/register>; the token arrives by email.
- API-Football: create an account at <https://dashboard.api-football.com>; the key is on the dashboard.

**What is verified.** The replay, OpenLigaDB and ESPN adapters were written against real responses
(`backend/tests/fixtures/live/`). The football-data.org and API-Football adapters follow their
documentation and have not been run against a real response, because no key was available. After
setting a key, record one and run the tests; the two skipped tests then check the real shape:

```
cd backend
python scripts/record_fixture.py football_data
python scripts/record_fixture.py api_football <fixture id>
```

**Request budgets.** Responses are cached in `data/app.db` (SQLite) for as long as their content
allows: a day with nothing in play is refetched every ten minutes, a live match every 30 to 60
seconds, a finished one once more a day later and then never. When a budget is spent, a source
answers 429 or the network is down, the last response is shown and marked as not updating.
To see what was spent:

```
sqlite3 data/app.db "select provider, count(*) from request_log group by 1"
```

**Replay.** Pick a competition and a match, a speed (1x, 10x, 60x) and a start minute. At 60x a
match takes about two minutes, including a 20-second hold at half-time. Scores and incidents
arrive over one event stream; the xG chart and shot maps grow; from half-time on, each team gets
up to three statements about where its first half departs from its earlier first halves.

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
  npx -y impeccable detect http://localhost:5173/live
  npx -y impeccable detect http://localhost:5173/live/replay/<session_id>
  ```

  For the last one, start a replay first (`make design-check` starts one at the 119th minute so
  the page is at full time and shows every panel).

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
