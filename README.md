# ScoutIQ

A local-first opponent-analysis workstation for football coaches and analysts. It profiles an
opponent from event data, shows the evidence behind every claim, and follows a match day.
Everything runs on localhost.

**Status:** the data foundation is in place: ingest of StatsBomb open data into Parquet, and a
read API over it. Analytics, findings, the UI and the live match centre come next.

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
| `POST /api/admin/refresh` | re-reads what is on disk |

## Tests

`make test` runs everything. Tests that need real data are marked `data` and are skipped until
Euro 2024 is ingested; the rest run offline against small synthetic fixtures.

## Data

Data: StatsBomb Open Data (github.com/statsbomb/open-data). Read their LICENSE.pdf before any commercial use; attribution is required wherever the data is shown.
