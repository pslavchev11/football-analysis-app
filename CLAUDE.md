# ScoutIQ: rules for agents

ScoutIQ is a local-first opponent-analysis workstation for football coaches and analysts. It runs
entirely on localhost and must be fully useful with deterministic analytics. A local language model
is optional: it only rewords findings, and every screen works with it switched off.
Plans live in `Fable 5.2 plans/`.

## Layout

```
backend/scoutiq/
  config.py     paths (read as config.X so tests can repoint them)
  store.py      in-memory DuckDB with views over Parquet
  ingest/       StatsBomb JSON -> Parquet (the only writer of data/parquet)
  analytics/    scope prelude, team metrics, baseline, players, charts, profile
  findings/     rule table, pure engine, deterministic report
  live/         match day: provider adapters, SQLite cache and budgets, replay, halftime insight
  llm/          optional model wording: client, grounding validator, playbook retrieval, report, ask
  api/          FastAPI app, routers under /api
backend/playbook/   coaching notes (P01.md ...) the model may cite; general advice, never data
backend/tests/  offline tests on synthetic fixtures + `data`-marked tests on real Euro 2024
backend/scripts/    record_fixture.py (real provider responses), llm_bench.py, llm_eval.py
frontend/src/
  styles/tokens.css   the design tokens (the only place colours and sizes are defined)
  lib/                pitch geometry, formatting, sorting, API types; unit-tested
  components/         shell/ (frame), ui/ (primitives), pitch/ (Pitch and its layers), live/, llm/
  pages/              route components; Kit.tsx is the kitchen sink at /kit
  fixtures/kit.ts     real Euro 2024 values for the kit
data/           gitignored: raw/statsbomb (downloaded JSON), parquet/, app.db (live cache, SQLite)
models/         gitignored: the embedder's files, and the model file when LLAMA_CACHE points here
```

## Conventions

- API prefix `/api`, backend on `127.0.0.1:8000`, frontend dev server on `5173` with a Vite proxy for `/api`,
  `llama-server` on `127.0.0.1:8081` (never assume its default port; it has changed between versions).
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

## Live rules

- **Provider keys stay server-side.** They are read through `live/settings.py` (environment, then
  `.env`), sent as headers, never put in a URL (the URL is the cache key), never returned by the
  API and never logged. The browser only talks to `/api/live/*`.
- **Every provider request goes through `HttpCache.get_or_fetch`**, which checks the budget and
  falls back to the stale body. Do not call `httpx` directly from an adapter. TTLs come from
  `live/policy.py` and depend on what the response contains.
- **`TeamSide.score` never includes shootout kicks.** Feeds differ: OpenLigaDB stores kicks as
  goals with a running total, football-data.org adds them to `fullTime`. Each adapter has a
  shootout test; add one for any new adapter before trusting a score field.
- **Write a mapper against a recorded response** (`scripts/record_fixture.py`), not from memory.
  `football_data.py` and `api_football.py` are documentation-only so far and say so; their
  recorded-fixture tests skip until a key is available. Provider tests never touch the network
  (`httpx.MockTransport`), and `fixtures/live` holds response bodies only, never headers or keys.
- A provider never raises on unexpected JSON: `map_all` skips the one bad match and marks the
  provider degraded. A failing provider is an entry in `errors`, never a failed request.
- **Do not link live fixtures to StatsBomb teams.** Nobody shares IDs and names differ; a wrong
  fuzzy match would attach the wrong opponent profile.
- `app.db` is SQLite with one connection per thread (`live/db.py`). Never share a connection.
- Replay state is derived from the wall clock (`match_time`); nothing runs in the background.
  Pass match time in (`snapshot(match_id, t)`) and never sleep in a test. A replay's analytics
  use a scope with `max_t`; its `kickoff_utc` is null because StatsBomb kick-offs are venue-local.
- Minute labels come from an event's own period and minute (`45+2'`), never from `t_abs`, and
  count from 1 (StatsBomb minute 46 is the 47th minute).
- Halftime insight compares first half with first halves (`max_period = 1` for the match, the
  team's **earlier** matches and the baseline), and needs at least two earlier matches.
- A live UTC kick-off is shown on the user's clock (`lib/time.ts`); the frontend sends its local
  day as a UTC range. This is the opposite of StatsBomb's `kick_off`, which is never converted.
- `LiveDot` pulses only for a real match in play on a source that is neither delayed nor stale
  (`lib/live.ts` `isPulsing`); a replay says "Replay 67'" and never pulses or reads as "Live".
  A finished replay is not listed as a fixture (it would give away the ending). One `EventSource` per page, closed on unmount and at full time.

## Model rules

- **The model never computes and never retrieves match data.** It selects, orders and phrases
  facts it is handed (findings, or the fact sentences `llm/ask.py` builds from templates).
- **Every model-written line goes through `grounding.validate_line`** before it is shown: numbers,
  formations and capitalised names must come from the sources cited **on that line**. Never loosen
  the number check to raise a pass rate; fix the prompt, or add a real football term to
  `FOOTBALL_TERMS`.
- **Do not change `findings/report.py` to help the model.** It is the fallback and the baseline.
  The caveats section never reaches the model.
- Schemas for constrained output are plain dicts (`llm/schemas.py`), never pydantic: `$ref` breaks
  llama.cpp's grammar converter silently. The server does not show the schema to the model, so the
  system message ends with the shape; an `enum` cannot be empty.
- Bump `PROMPT_VERSION` on every prompt change (it is part of the report cache key), then re-run
  `make llm-eval` and update the measured numbers in the README.
- A user's question only ever goes into a user message, and routing output is enum-constrained.
- One generation at a time: hold `llm_client.slot()` for a whole job. `LLMBusy` is HTTP 409 for
  ask and an `error` event on the report stream (an `EventSource` cannot read a failed response).
- `/health` 503 "Loading model" is `loading`, not `down`. The cache key uses the file the server
  loaded (`/props` `model_path`), because the alias stays the same when the model is swapped.
- Playbook notes are files in `backend/playbook`; `playbook.lint` enforces 60 to 160 words, no
  digits, the closing disclaimer sentence and known finding IDs. Tags are matched before vectors.
  Changing the embedder, the SQLite backend or any note rebuilds the index by itself.
- **Tests never need a model or a download.** `conftest.py` installs a `FakeClient` that is down
  and the `HashEmbedder`; only `test_llm_live.py` (marker `llm`) talks to a real server.
- UI: the model's text looks like the rest of the report. No typing cursor, no gradient or glow,
  no sparkle icon. Finding chips lead to evidence; playbook chips open advice and say so.

## Frontend and design rules

`frontend/` is a Vite + React + TypeScript SPA styled with Tailwind 4. `DESIGN.md` is the design
system and `PRODUCT.md` the product context; read both before any UI work. `/kit` (dev only) shows
every primitive on real Euro 2024 values.

- **Screens are assembled from `components/shell`, `components/ui` and `components/pitch`.** Add a
  primitive (and show it in `pages/Kit.tsx`) rather than styling one-off markup in a page.
- **Tokens only.** All colours, sizes and radii come from `frontend/src/styles/tokens.css`, which
  removes Tailwind's stock palette, type ramp and radii. No hex, `oklch()` or pixel font size in a
  component; the only literals are SVG geometry in `components/pitch`. Token names are final.
- No data fetching inside `ui/` or `pitch/`. Props mirror the API shapes in `lib/types.ts`.
- Named exports for components; default exports for pages only.
- Metric direction goes through `lib/metric.ts` (`standing`, `rankPhrase`): volt is good and unusual only, and a rank is never shown bare (the API's rank 1 is the highest value, not the best).
- Every comparable number uses the `num` utility. 12px is the smallest text. One breakpoint, `desk`.
- **Pitch orientation is fixed.** Horizontal: attack left to right, the attacking team's left wing
  at the top. Vertical: attack bottom to top, left wing on the left. Map coordinates only through
  `lib/pitch.ts`; markings are in StatsBomb units, not metres.
- Kit fixtures (`fixtures/kit.ts`) are real values read from the local API. Never invent numbers.
- There is no `tailwind.config.js` or PostCSS config: tokens are `@theme` in CSS, custom utilities
  use `@utility`. The stack is Vite 8, React 19, TypeScript 7, Tailwind 4, react-router 8, vitest 5;
  read current docs instead of downgrading.

Two design tools govern UI work. Precedence: `DESIGN.md`, then Impeccable's detector, then Taste
Skill defaults. Start every UI session with:

```
/design-taste-frontend-v1
Dials for this project: DESIGN_VARIANCE 3, MOTION_INTENSITY 3, VISUAL_DENSITY 8.
Project overrides (these win over the skill's defaults): stack is Vite + React SPA, not Next.js/RSC;
fonts are Archivo Variable and JetBrains Mono Variable; the app shell is full-width (no max-w container);
skill sections 4, 8 and 9 (magnetic physics, creative arsenal, motion-engine bento) do not apply;
all colours, sizes and radii come from frontend/src/styles/tokens.css and DESIGN.md.
```

Use the classic `design-taste-frontend-v1` only. Never install `design-taste-frontend` (v2): it is
a website builder whose Stop hook blocks completion on rules this app must break. Do not run
`/impeccable init`; `PRODUCT.md` already answers its interview.

**Definition of done for any UI change:** `npm run build`, `npm test`, and `make design-check` all
pass with the model stopped; no literal colours or font sizes in components. `make design-check` needs `make web` running and runs the
detector from the repo root (it reads `.impeccable/config.json` from the working directory, so a run
from `frontend/` silently drops the ignores);
the only pre-approved detector ignores are the pitch SVG (`shape-assembled-illustration`: it is a
data graphic) and `LiveDot` (`pulsing-dot`: tied to live data, on the kit and under `/live`). The
detector cannot scan a page with an open event stream (it waits for the network to go idle), so
`design-check` scans a replay that is already at full time.

## Working here

- Commands are in the Makefile; the README has the equivalents for machines without `make` or `uv`.
- New ingest columns need an explicit entry in `ingest/schema.py`; never rely on type inference.
- Tests that need real data carry `@pytest.mark.data` and are skipped when Euro 2024 is not ingested.
  Anything that can be tested on the synthetic fixtures should be.
- **Run `make test` before finishing**, and `make lint`.

## Reverse engineering with REA

- REA (`mcp__rea__*`) is for questions about **shipped artifacts** (binaries, Electron/JS
  bundles, .NET, APKs, web bundles, HAR captures). For our own source, use normal tools.
- Delegate REA work to the `rea-analyst` subagent; never pull complete Evidence into the
  main context. Summary first (`"detail": "summary"`), then `inspect_analysis_view` pages.
- Analyze only targets we own or are authorized to examine. Ask for the exact path if unclear.
- Findings live in `docs/re/<slug>/findings.md`; specs in `docs/re/<slug>/spec.md`.
  Raw Evidence goes in `.rea/` (git-ignored) — never commit third-party binaries or Evidence.
- Implementation works from `spec.md` only. Never paste decompiled or third-party
  code into our codebase; rebuild behavior in our own design.
- Every finding is labeled observed / inferred / unknown with an Evidence ID.
- Workflow: `/rea-investigate` → `/rea-spec` → `/rea-build`; `/rea-compare` for version
  diffs; `/rea-audit` before releasing desktop/web builds.
