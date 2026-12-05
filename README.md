# ScoutIQ

A local-first opponent-analysis workstation for football coaches and analysts. It profiles an
opponent from event data, shows the evidence behind every claim, and follows a match day.
Everything runs on localhost.

**Status:** the data foundation, the analytics and findings API, the design system, the opponent
screens, the live match centre and the optional model wording are in place.

**The app works without the model.** Every screen, the report included, is built from
deterministic analytics. A local language model can reword the report and answer questions, but it
is an extra: nothing needs it, and nothing breaks when it is not running.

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

| playbook index | `uv run python -m scoutiq.llm.playbook` | `.venv\Scripts\python -m scoutiq.llm.playbook` |
| model evaluation | `uv run python scripts/llm_eval.py` | `.venv\Scripts\python scripts\llm_eval.py` |

`pip install --group` needs pip 25.1 or newer (`python -m pip install --upgrade pip`).
`make llm` is one command; it is written out under [Local model](#local-model).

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
| `GET /api/matches/{match_id}/stats` | box score per team: goals, xG, non-penalty xG, shots, on target, big chances (xG ≥ 0.30), passes, pass accuracy, pass share |
| `GET /api/matches/{match_id}/pressing` | per team: PPDA, pressures and successful ones (ball won within 5 s), counterpresses, regains, high turnovers, by third and on a 12 x 8 grid of counts |
| `GET /api/matches/{match_id}/players` | per team, every player who played: minutes from events, goals, assists, xG, xA, key passes, progressive passes and carries, pressures, tackles, interceptions |
| `GET /api/matches/{match_id}/shots` | both teams' shots in match order with player names, `on_target`, `big_chance` and `set_piece` |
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

### Model wording

All optional. With no model running, the grounded report still answers with the rule-based text.

| Endpoint | Returns |
|---|---|
| `GET /api/llm/status` | `{"state": "ready"\|"loading"\|"down", "model", "local", "playbook_notes", "embedder"}`. `local` is false when the model URL points off this machine |
| `GET /api/teams/{team_id}/report/grounded` (sample parameters as above, plus `refresh=1`) | Server-Sent Events: `event: section` four times, then `event: done`. Each section says whether its `source` is `model` or `rule_based` and, if rule-based, why. A model that is busy is `event: error` with `code: "busy"` |
| `POST /api/teams/{team_id}/ask` body `{"question", "competition_id", "season_id", "last_n"?, "venue"?, "max_period"?}` | `{"intent", "lines": [{"text", "fact_ids"}], "facts": [{"id", "text"}], "source"}`. 503 when the model is not running, 409 when it is busy |
| `GET /api/playbook/{note_id}` | `{"id", "title", "applies_to", "body"}` |
| `POST /api/llm/feedback` body `{"cache_key", "section", "line_index", "rating": 1\|-1, "comment"?}` | `{"ok": true}` |

```
curl -s localhost:8000/api/llm/status
curl -N "localhost:8000/api/teams/772/report/grounded?competition_id=55&season_id=282"
```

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

## Local model

The Report tab has a "Model wording" switch and the hub has an Ask tab. Both use a language model
that runs on this machine through `llama-server`, part of
[llama.cpp](https://github.com/ggml-org/llama.cpp). Nothing is sent anywhere.

### What the model does and does not do

- **It never computes and never looks anything up.** It is handed the findings (and, for a
  question, fact sentences the backend built) and only selects, orders and phrases them.
- **Every line is checked before it is shown.** A line must cite a finding. Every number in it,
  formations included, must appear in a finding cited **on that line**, and so must every
  capitalised name that is not a team. A line that fails is sent back once with the reasons; if
  the second attempt fails too, that section shows the rule-based text and says so.
- **Caveats are never reworded.** Sample size and confidence are always stated by rule.
- **Playbook notes are advice, not data.** The model may attach one of 18 short coaching notes
  (`backend/playbook`) to a line that also cites a finding. They are labelled as general guidance
  wherever they appear.
- **What the check cannot catch:** a number written out in words ("two thirds") and an invented
  claim with no number or name in it ("weak in the air"). The prompt forbids both; the thumbs under
  each line record what slips through, with the prompt and the output, in `data/app.db`
  (`llm_feedback`, `llm_log`). Read a report against the findings rail before trusting the wording.

### Installing llama-server

| System | Command |
|---|---|
| Windows | `winget install ggml.llamacpp` |
| macOS, Linux | `brew install llama.cpp` |
| anything | a release binary from <https://github.com/ggml-org/llama.cpp/releases> |

Verified with build 12428 (`llama-server --version`). Then:

```
make llm
```

or, without make:

```
llama-server -hf bartowski/mistralai_Ministral-3-8B-Instruct-2512-GGUF:Q4_K_M --no-mmproj --host 127.0.0.1 --port 8081 -c 8192 -np 1 --alias scoutiq-llm
```

- **The first run downloads one file of about 5.2 GB** and needs internet once; add `--offline`
  afterwards. Set `LLAMA_CACHE=./models` to keep the file inside the repository folder (it is
  gitignored). The first report also downloads the playbook embedding model (about 67 MB, into
  `models/fastembed`). After that, reports and questions work with no connection.
- While the file loads, `/api/llm/status` says `loading` and the app says "Model is loading".
  That is not an error; wait for `ready`.
- The port is always passed explicitly. The default port of `llama-server` has changed between
  versions.
- `--no-mmproj` skips the vision projector, which `-hf` would otherwise download as well.
- Windows: after `winget install`, open a new terminal so `llama-server` is on the PATH.

### Choosing a model

| Model | Licence | Q4_K_M file | Use it when |
|---|---|---|---|
| **Ministral 3 8B Instruct (2512)** | Apache 2.0 | 5.2 GB | the default; fits a 16 GB machine next to the app |
| Ministral 3 3B Instruct (2512) | Apache 2.0 | 2.15 GB | 8 GB machines; expect plainer wording and more fallbacks |
| Ministral 3 14B Instruct (2512) | Apache 2.0 | not measured | 32 GB machines |

```
make llm SCOUTIQ_LLM_REPO=bartowski/mistralai_Ministral-3-3B-Instruct-2512-GGUF SCOUTIQ_LLM_QUANT=Q4_K_M
```

Use an **Instruct** variant, not a Reasoning one (a thinking phase costs CPU time and fights the
constrained output). **Do not use "Ministral 8B Instruct 2410"**, the older release most search
results point at: it is under the Mistral Research Licence, which does not allow this use. Check the
licence field of any repository you switch to. A report written by one model is never shown for
another: the cache is keyed on the model file the server actually loaded.

Settings (`.env`, see `.env.example`): `SCOUTIQ_LLM_URL` (default `http://127.0.0.1:8081`),
`SCOUTIQ_LLM_MODEL`, `SCOUTIQ_LLM_API_KEY`, `SCOUTIQ_LLM_TIMEOUT` (seconds per call, default 180).

**Hosted option, off by default.** Any OpenAI-compatible API works if `SCOUTIQ_LLM_URL` and
`SCOUTIQ_LLM_API_KEY` point at it. **That sends the findings off this machine**, which is the
opposite of local-first: the status endpoint then reports `"local": false` and the app labels the
model "Not local".

### Measured

Measured on 2026-12-04/05 on a Windows 11 laptop: Intel i7-1165G7 (4 cores), 16 GB RAM, no
discrete GPU. Model Ministral 3 8B Instruct Q4_K_M, llama.cpp build 12428, `PROMPT_VERSION`
`2026-11-b`, the grounded report for all 24 Euro 2024 teams (`make llm-eval`).

| | |
|---|---|
| Sections sent to the model | 49 (sections with no findings never reach it) |
| Passed validation on the first attempt | 48 |
| Passed after one retry | 1 |
| Fell back to the rule-based wording | 0 |
| **Sections using the model's wording** | **100%** (target: 80%) |
| Seconds per report, median (range) | 76 (22 to 162) |
| Generation speed | about 5.7 tokens/s; prompt processing about 58 tokens/s |

The only validator rejections were four finding IDs written into the text (`id_in_text`) in one
section, which the retry fixed. A section with four lines takes about a minute on this CPU; the
shared prompt prefix is cached by the server, so the second and third sections start faster.

Keep the machine awake during `make llm-eval`. A laptop that sleeps mid-call turns that call into a
timeout and a fallback, which says nothing about the model. On 16 GB, close other large programs
(another local model server in particular) first: the model needs about 6 GB.

`make llm-eval` writes `data/llm_eval.json`; `python scripts/llm_eval.py --team Spain` evaluates one
team into `data/llm_eval.spain.json` instead.

**What the check cannot catch.** The validator rejects any number, formation or capitalised name
that is not in the findings cited on that line. It does not catch spelled-out numbers ("two
thirds"), and it cannot catch an invented qualitative claim ("weak in the air"). The prompt rules
forbid both, and the thumbs up or down on each line is logged with the prompt and output; read a
model-worded report against its findings before relying on it.

### Adding a playbook note

Create `backend/playbook/P19.md` (the next free number):

```markdown
---
id: P19
title: Defending a back-post overload
applies_to: [F08]
---
Between 60 and 160 words of plain advice, with no digits anywhere (write "back five", not "5-3-2").

General coaching guidance, not derived from this opponent's data.
```

- `applies_to` lists the findings the note answers (`F01` to `F19`). It may be empty: such a note
  is found by meaning instead, through the vector index.
- The body must end with the "General coaching guidance" sentence, exactly.
- `make playbook-index` checks every note and rebuilds the index; it reports 18 notes (19 after
  yours) and dimension 384. The index also rebuilds itself when a note changes, and reports written
  with the old notes are regenerated rather than served from the cache.

Retrieval is tags first (a note tagged to a finding that fired), then nearest notes by embedding
to fill up to four. With the shipped notes the tags do nearly all the work; vectors start to
matter once you add untagged notes of your own. Vectors live in `data/app.db` through `sqlite-vec`.
On a Python built without SQLite extension loading (the system Python on macOS), they are ranked
in Python instead, with the same results.

### Tests against a real model

`make test` never needs the model or any download. With `make llm` running, the two tests marked
`llm` also run: they check that the server enforces the citation schema and that every line the
model writes for Spain passes the validator.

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
  npx -y impeccable detect http://localhost:5173/c/55/282/team/772/report
  npx -y impeccable detect http://localhost:5173/c/55/282/team/772/ask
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
Euro 2024 is ingested; tests that need a running model are marked `llm` and are skipped until
`make llm` answers. The rest run offline against small synthetic fixtures, a scripted model and a
hash embedder.

## Data

Data: StatsBomb Open Data (github.com/statsbomb/open-data). Read their LICENSE.pdf before any commercial use; attribution is required wherever the data is shown.
