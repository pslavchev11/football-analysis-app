# PLAN-live-match-centre

**Rank: 5 of 5.** It makes the product feel alive and proves the in-match idea, but nothing else depends on it, and free live data is shallow.
**Depends on:** PLAN-data-foundation, PLAN-analytics-findings, PLAN-design-system; reuses the match page from PLAN-opponent-hub.
**Size:** about 3 working days.

**Honesty note about verification.** The planning environment could not reach the live providers (its network allowlist only covers package registries and GitHub). Provider limits and prices below come from provider and comparison pages read on 2026-11-13; exact response shapes come from documentation and are marked "record first". Everything about the **replay provider** was verified against real data.

---

## 0. Shared ground truth (identical in all five plans)

**Product.** ScoutIQ is a local-first opponent-analysis workstation for football coaches and analysts. Three jobs: (1) profile an opponent from event data, (2) show the evidence behind every claim, (3) follow a match day. It runs entirely on localhost. There is no LLM in these five plans.

**Repo layout:** `backend/scoutiq/{ingest,analytics,findings,live,api}/`, `frontend/src/{api,components,lib,pages,styles}/`, `data/` (gitignored: `raw/`, `parquet/`, `app.db`).

**Stack (verified 2026-11-13):** Python 3.12, FastAPI 0.162, DuckDB 2.0, httpx 0.28, SQLite (standard library). Frontend Vite 8.3, React 19.3, TypeScript 7.0, Tailwind 4.3, react-router 8.5, @tanstack/react-query 5.107. Read current docs for these majors; do not downgrade.

**Conventions.** API prefix `/api` on `127.0.0.1:8000`. StatsBomb pitch conventions as in the other plans. Euro 2024 = `(55, 282)`; the final is `match_id = 3943043` (Spain 772 v England 768). UI work follows the Taste Skill v1 invocation line and `make design-check`.

---

## 1. Goal

1. A **provider layer** that normalises fixtures, scores and match incidents from several sources behind one interface, with caching and hard request budgets.
2. A **replay provider** that plays any ingested StatsBomb match as if it were live, at 1x to 120x speed. It needs no network and no key, and it is the only source with event-level detail, so it carries the in-match analysis.
3. **Halftime insight**: when a replay reaches half-time, the three biggest deviations from the team's usual first-half profile, as plain statements.
4. A **Match Centre** UI: `/live` (fixtures by day) and a live match view that updates over Server-Sent Events.

Out of scope: push notifications, odds, betting data, scraping, linking live teams to StatsBomb teams automatically.

---

## 2. Live data options (the research)

No free or cheap source provides live event data with pitch coordinates. That exists only in licensed feeds. Free sources give fixtures, scores and, sometimes, goals, cards and substitutions.

| Source | Key | Free allowance | Live on free tier | Depth on free tier | Verdict |
|---|---|---|---|---|---|
| **Replay (ours)** | none | unlimited, offline | simulated | full events, xG, positions | **Default. Always on.** |
| **OpenLigaDB** (`api.openligadb.de`) | none | no published limit; be polite | community-entered during matches, latency varies | fixtures, results, goals with minute and scorer, tables; German leagues plus some cups | **On by default** as the keyless real-world source |
| **football-data.org** v4 | free key | 12 competitions (top five leagues, Champions League, Eredivisie, Primeira Liga, Championship, Brazilian Série A, World Cup, Euros), 10 requests/minute | **scores are delayed** on free | fixtures, results, tables, scorers. Line-ups, goals, cards, subs are paid "deep data"; real-time scores are a paid tier (sources quote about €12/month for livescores and €29/month for deep data; check the pricing page) | **On when a key is present.** Best free breadth; label as delayed |
| **API-Football** (api-sports.io) v3 | free key | **100 requests/day**, about 10/minute; all endpoints; "available seasons are limited" on free | yes | events, line-ups, match statistics, player stats | **Optional, on-demand only.** The daily cap cannot sustain polling. Paid from about $19/month |
| **Sportmonks** v3 | free key | two leagues only (Danish Superliga, Scottish Premiership) | yes | deep, including xG on paid | Not in v1; revisit if a paid feed is wanted (from about €29/month) |
| **ESPN site API** (`site.api.espn.com/.../soccer/{league}/scoreboard`) | none | undocumented | yes | scores, basic incidents, many leagues | **Off by default behind a flag.** Unofficial, can change or be withdrawn without notice |
| TheSportsDB | free test key | about 30 requests/minute | live scores are a paid feature | crowd-sourced metadata and results | Not used |
| SofaScore / FotMob private endpoints | none | n/a | yes, including live xG | richest | **Do not use.** Unofficial and against their terms |
| StatsBomb/Hudl, Opta, Wyscout, SkillCorner | contract | n/a | yes | event and tracking level | The real path for a club: "bring your own feed". Keep the provider interface ready for it |

Recommended chain: Replay + OpenLigaDB with no setup; add a free football-data.org key for the major leagues; add an API-Football key only for on-demand match detail.

---

## 3. Files to touch

### Backend

| File | New/edit | Purpose |
|---|---|---|
| `.env.example` | edit | `FOOTBALL_DATA_TOKEN=`, `API_FOOTBALL_KEY=`, `SCOUTIQ_ENABLE_ESPN=0` |
| `backend/scoutiq/live/__init__.py` | new | empty |
| `backend/scoutiq/live/models.py` | new | normalised pydantic models |
| `backend/scoutiq/live/db.py` | new | SQLite helpers (`data/app.db`) |
| `backend/scoutiq/live/cache.py` | new | HTTP response cache |
| `backend/scoutiq/live/budget.py` | new | per-provider request budgets |
| `backend/scoutiq/live/providers/base.py` | new | `Provider` protocol, registry |
| `backend/scoutiq/live/providers/replay.py` | new | StatsBomb replay |
| `backend/scoutiq/live/providers/openligadb.py` | new | keyless adapter |
| `backend/scoutiq/live/providers/football_data.py` | new | key adapter |
| `backend/scoutiq/live/providers/api_football.py` | new | optional, on-demand |
| `backend/scoutiq/live/providers/espn.py` | new | optional, flagged |
| `backend/scoutiq/live/service.py` | new | provider selection, TTL policy |
| `backend/scoutiq/live/insight.py` | new | halftime insight |
| `backend/scoutiq/analytics/scope.py` | edit | add `exclude_match_ids` to `team_scope` |
| `backend/scoutiq/api/routers/live.py` | new | endpoints, SSE |
| `backend/scoutiq/api/main.py` | edit | include router |
| `backend/scripts/record_fixture.py` | new | saves one real provider response to `tests/fixtures/live/` |
| `backend/tests/test_live_replay.py` | new | marked `data` |
| `backend/tests/test_live_cache_budget.py` | new | offline |
| `backend/tests/test_live_providers.py` | new | offline, `httpx.MockTransport` + recorded fixtures |
| `backend/tests/test_insight.py` | new | marked `data` |

### Frontend

| File | Purpose |
|---|---|
| `frontend/src/api/live.ts` | types, hooks, `useMatchStream` (EventSource) |
| `frontend/src/lib/time.ts` | UTC-to-local formatting, local-day-to-UTC range, minute labels |
| `frontend/src/pages/live/LiveIndex.tsx` | `/live` |
| `frontend/src/pages/live/LiveMatch.tsx` | `/live/:provider/:matchId` |
| `frontend/src/components/live/{ProviderStrip,FixtureList,IncidentTimeline,ReplayLauncher,HalftimeInsight}.tsx` | parts |
| `frontend/src/router.tsx` | edit: add routes |
| `frontend/src/lib/time.test.ts` | unit tests |

---

## 4. Design

### 4.1 Normalised model (`models.py`)

```python
Status = Literal["SCHEDULED", "LIVE", "HT", "FT", "POSTPONED", "CANCELLED", "UNKNOWN"]

class TeamSide(BaseModel):
    name: str
    short_name: str | None = None
    score: int | None = None            # goals in open play + extra time; never includes shootout kicks

class Incident(BaseModel):
    minute_label: str                    # "45+2'", "72'"
    sort_key: float                      # minutes on a continuous clock
    kind: Literal["goal", "own_goal", "penalty_goal", "yellow", "second_yellow", "red", "sub"]
    side: Literal["home", "away"]
    player: str | None = None
    detail: str | None = None            # e.g. substituted player

class LiveMatch(BaseModel):
    provider: str
    match_id: str                        # provider's ID as a string
    competition: str
    kickoff_utc: datetime | None         # None when the time is not fixed
    status: Status
    minute_label: str | None
    home: TeamSide
    away: TeamSide
    shootout: tuple[int, int] | None = None
    incidents: list[Incident] = []
    has_incidents: bool                  # False when the provider/tier cannot supply them
    delayed: bool                        # True for football-data.org free tier
    stale: bool = False                  # True when served from cache after a failed refresh
    fetched_at: datetime
    statsbomb_match_id: int | None = None  # set only by the replay provider
```

### 4.2 Provider protocol (`providers/base.py`)

```python
class Provider(Protocol):
    name: str
    label: str
    needs_key: bool
    capabilities: frozenset[str]   # subset of {"fixtures","live_scores","incidents","lineups","positional"}
    def enabled(self) -> bool: ...
    def list_matches(self, start_utc: datetime, end_utc: datetime) -> list[LiveMatch]: ...
    def get_match(self, match_id: str) -> LiveMatch: ...
```

Each network provider is constructed with an `httpx.Client`, the cache and the budget, so tests can inject `httpx.MockTransport`. A provider never raises on unexpected JSON: it logs, returns what it could parse, and sets `status = "UNKNOWN"` for fields it could not map.

### 4.3 Cache and budget (SQLite, `data/app.db`)

- Open with `PRAGMA journal_mode=WAL`; one connection per thread (`threading.local`).
- `http_cache(provider TEXT, url TEXT, fetched_at REAL, status INT, body BLOB, PRIMARY KEY (provider, url))`.
- `request_log(provider TEXT, ts REAL)` for budgets.
- `cache.get_or_fetch(provider, url, ttl_seconds, fetch)`: return the cached body if younger than `ttl`; otherwise check the budget; if allowed, fetch and store; **if the budget is exhausted or the fetch fails, return the stale cached body flagged `stale=True`**; only raise when there is nothing cached at all.
- Budgets (requests): `football_data` 8/minute (limit is 10; keep headroom); `api_football` 90/day and 8/minute; `openligadb` 20/minute; `espn` 10/minute.
- Honour `Retry-After` and 429: block that provider for the stated time (default 60 s).

TTL policy in `service.py`:

| Call | TTL |
|---|---|
| day list, no match LIVE or HT in it and none kicking off within 15 minutes | 600 s |
| day list with a LIVE/HT match | 60 s (`api_football`: 900 s) |
| day list entirely in the past and all FT | 24 h |
| single match LIVE/HT | 30 s (`football_data`: 60 s, `api_football`: 900 s) |
| single match FT | 24 h for the first day (corrections happen), then permanent |

### 4.4 Replay provider (verified design)

Stateless: a session is `{session_id, match_id, started_at (wall clock), speed}` stored in SQLite table `replay_session`. "Now" in match time is derived from wall-clock time on the continuous clock from PLAN-analytics-findings (`t_abs`); nothing runs in the background. Let `e = time.time() - started_at` (real seconds), `T1` = length of period 1 in match seconds, `H = 20` (the half-time hold, real seconds). Then: if `e * speed < T1`, `t = e * speed`; else if `e < T1/speed + H`, `t = T1` and status is HT (the match clock is **paused**, so no events are skipped); else `t = T1 + (e - T1/speed - H) * speed`. Put this in one pure function `match_time(e, speed, T1)` and test it.

- `match_id` for this provider is the session ID.
- Build the snapshot with the analytics prelude (`match_scope`), filtering `ev` to `t_abs <= t`:
  - score = goals so far (shot goals plus `Own Goal For`);
  - incidents = goals, cards (`card` column), substitutions;
  - status: `SCHEDULED` if `t < 0`; `HT` during the hold defined above; `LIVE` otherwise; `FT` once `t` passes the end of the last non-shootout period; shootout result attached at FT from `matches.shootout_*`.
  - `minute_label` from the latest event's own `period` and `minute`: period 1 beyond 45 is `45+N'`, period 2 beyond 90 is `90+N'`, likewise 105 and 120.
- `list_matches` returns active sessions; `capabilities` include `positional`.
- Extra endpoint data for replay only: `summary` = the same payload as `/api/matches/{id}/summary`, restricted to `t_abs <= t`, so the xG timeline grows.

### 4.5 Halftime insight (`insight.py`)

`halftime_insight(match_id, team_id) -> list[Insight]` (max 3), available once period 1 is over:

1. `now` = this team's metrics for this match with `max_period = 1`.
2. `usual` = this team's metrics over its **other** matches in the same competition-season with `max_period = 1` (`team_scope(..., exclude_match_ids=[match_id], max_period=1)`).
3. `spread` = the competition baseline standard deviation with `max_period = 1`.
4. For each metric in `ppda, field_tilt, pass_share, npxg_p90, npxga_p90, pressures_p90, forward_pass_pct, goal_kick_long_pct, entries_left_pct, entries_right_pct`: `score = (now - usual) / spread`. Skip nulls and zero spreads.
5. Return the three largest `abs(score)` with `abs(score) >= 0.75`, as `{metric_key, label, now, usual, direction, text}`. Text template: "{label} is {now} in this half against a usual {usual}." plus a fixed clause per metric and direction (for example PPDA up: "They are pressing less than normal."; field tilt down: "They are being pushed back more than normal.").
6. If the team has fewer than 2 other matches, return an empty list with reason "Not enough earlier matches to compare."

### 4.6 API (`routers/live.py`)

| Endpoint | Returns |
|---|---|
| `GET /api/live/providers` | `[{"name","label","enabled","needs_key","capabilities","delayed","budget":{"used","limit","window"},"note"}]` |
| `GET /api/live/matches?start=<ISO UTC>&end=<ISO UTC>&provider=` | `{"matches":[LiveMatch], "errors":[{"provider","message"}]}`; one failing provider never fails the whole call |
| `GET /api/live/matches/{provider}/{match_id}` | `LiveMatch` |
| `GET /api/live/stream/{provider}/{match_id}` | SSE: `event: snapshot` with the full `LiveMatch` JSON whenever it changes; `: keep-alive` comment every 15 s; closes after sending an FT snapshot |
| `POST /api/live/replay` body `{"match_id": int, "speed": 1..120, "start_minute": 0..120}` | `{"session_id"}` |
| `GET /api/live/replay/{session_id}/summary` | growing match summary |
| `GET /api/live/replay/{session_id}/insight?team_id=` | `{"available": bool, "insights": [...], "reason": str or null}` |

SSE implementation: an async generator that loops `snapshot = await run_in_threadpool(provider.get_match, id)`, yields only when the serialised snapshot differs from the last one sent, sleeps 2 s for replay and the single-match TTL for network providers, and exits when `await request.is_disconnected()` is true. Response headers: `Cache-Control: no-cache`, `X-Accel-Buffering: no`.

### 4.7 Frontend

- **`/live`**: `ProviderStrip` (one item per provider: name, "Live" / "Delayed" / "Key needed" / "Off", budget used); a day switcher (Yesterday / Today / Tomorrow and a date input); `FixtureList` grouped by competition, each row: kick-off time in the browser's timezone, home, score or "v", away, status (`LiveDot` + label). Rows from a delayed provider carry a `Tag tone="warn"` "Delayed". `ReplayLauncher` at the top: pick a competition-season and match from the ingested data, choose speed (1x, 10x, 60x) and a start minute, then go to the replay.
- **`/live/:provider/:matchId`**: header as on the match page; `IncidentTimeline` (vertical list, home incidents left, away right, minute in `num`); for replay sessions also the growing `XgTimeline`, both shot maps and, once available, `HalftimeInsight` for each team. When `has_incidents` is false, the timeline area says "This source does not provide goals and cards on the free tier." When `stale` is true, a line says "Showing the last update from {time}."
- `useMatchStream(provider, id)`: one `EventSource`, parses `snapshot` events into React Query's cache (`setQueryData`), closes on unmount and on FT.

---

## 5. Implementation order

**Step 1. Models, SQLite, cache, budget**, with offline tests (6.1). No provider yet.

**Step 2. Replay provider and its endpoints.** Add `exclude_match_ids` to `team_scope`. *Check:* the replay tests in 6.2 pass.

**Step 3. Halftime insight.** *Check:* 6.3.

**Step 4. SSE endpoint.** *Check:* `curl -N localhost:8000/api/live/stream/replay/<session>` prints snapshots whose score goes 0–0, 1–0, 1–1, 2–1 for the final at 60x.

**Step 5. OpenLigaDB adapter.** First run `uv run python scripts/record_fixture.py openligadb` to save real responses for the current matchday and one finished match into `tests/fixtures/live/`. **Write the mapper against the recorded JSON, not from memory.** Documented endpoints: `GET https://api.openligadb.de/getmatchdata/bl1/2026/{matchday}` (season is the start year: 2026 means 2026/27), `GET /getmatchdata/{matchId}`, `GET /getmatchdata/bl1` (current matchday). Leagues to list: `bl1`, `bl2`. Map: kick-off from the UTC datetime field; final score from the match-results entry that represents the end result; incidents from the goals array (minute, scorer, penalty and own-goal flags); status FT when the finished flag is true, LIVE when kick-off is in the past, the flag is false and kick-off was under 3 hours ago, else SCHEDULED or UNKNOWN.

**Step 6. football-data.org adapter** (skipped at runtime when `FOOTBALL_DATA_TOKEN` is empty). Record first with the user's key. Documented: base `https://api.football-data.org/v4`, header `X-Auth-Token`, `GET /matches?dateFrom=YYYY-MM-DD&dateTo=YYYY-MM-DD` returns all subscribed competitions in one request. Status mapping: `SCHEDULED`/`TIMED` to SCHEDULED; `IN_PLAY`, `EXTRA_TIME`, `PENALTY_SHOOTOUT` to LIVE; `PAUSED` to HT; `FINISHED`/`AWARDED` to FT; `POSTPONED`/`SUSPENDED` to POSTPONED; `CANCELLED` to CANCELLED; anything else UNKNOWN. Set `delayed = True` and `has_incidents = False` unless the recorded response actually contains goals or bookings.

**Step 7. Optional adapters.** `api_football.py`: only `get_match` (events, line-ups), called when the user opens a match and presses "Load detail"; never polled. First call `GET /status` and one fixtures call for the current season to confirm the free plan can see it; if not, the provider reports `enabled = False` with the note "Free plan does not include the current season." `espn.py`: only when `SCOUTIQ_ENABLE_ESPN=1`; wrap all parsing in defensive code; any schema surprise marks the provider degraded.

**Step 8. Service and `/api/live/*`.** Provider tests with `httpx.MockTransport` (6.1).

**Step 9. Frontend** in order: `lib/time.ts` and tests; `api/live.ts`; `/live`; replay launcher; live match page; SSE hook; halftime insight. Start with the Taste Skill v1 line; finish with `make design-check` extended to `/live`, then `/impeccable critique the match centre` and `/impeccable harden the match centre`.

**Step 10.** README: a "Live data" section with the table from section 2, how to get each key, and the sentence "Free live sources provide scores and incidents only; tactical analysis during a match needs an event feed, which the replay demonstrates."

---

## 6. Edge cases found while exploring (a weaker model will miss these)

**L1. The daily-quota arithmetic rules out polling API-Football.** One match polled every 60 s for two hours is 120 requests; the free plan allows 100 per day. Hence on-demand only, 15-minute TTL, 90/day budget.

**L2. "Free" does not mean "live".** football-data.org's free scores are delayed. Showing a pulsing live dot on delayed data misleads a coach. `delayed: true` must reach the UI as a visible label, and `LiveDot` must not pulse for delayed providers.

**L3. Today may have no football.** This plan is dated 13 November 2026, in the usual mid-November international window, so top-league fixture lists can be empty for days. No acceptance criterion may depend on a real match being in progress; the replay covers all live behaviour.

**L4. A user's "today" spans two UTC dates.** The frontend converts the local day to a UTC `[start, end)` range and sends that; providers that only accept dates get both dates and the result is filtered. This is the opposite of StatsBomb match dates, which are venue-local strings and must never be converted.

**L5. Shootout goals inflate scores in some feeds.** Providers differ on whether "full time" includes extra time and shootout kicks. `TeamSide.score` excludes shootout kicks by definition; write a test from a recorded knockout fixture before trusting any field. Verified reference from our own data: Portugal 0–0 Slovenia with a 3–0 shootout; a naive sum would print 3–0.

**L6. Kick-off can be null.** Fixtures with an unconfirmed time exist. Sort them last within the day and show "TBC".

**L7. No shared identity with StatsBomb.** Team names differ between providers ("Bayern München", "FC Bayern", "Bayern Munich") and nobody shares IDs. Do not try to link live fixtures to StatsBomb teams in this plan; a wrong fuzzy match would attach the wrong opponent profile.

**L8. API keys must stay server-side.** The browser only talks to `/api/live/*`. Keys are read from the environment, never returned by `/api/live/providers`, never logged, and `.env` is gitignored. Calling providers from the frontend would also fail on CORS.

**L9. A dead provider must not blank the page.** `list_matches` aggregates per provider inside `try/except`, returns partial results plus an `errors` list, and falls back to stale cache.

**L10. SSE details.** Without a keep-alive comment, idle connections are dropped by proxies; without `request.is_disconnected()` the generator keeps polling a provider for a tab that was closed, silently burning the budget. Send full snapshots, not deltas, so a reconnect needs no replay logic. Browsers allow about six HTTP/1.1 connections per host: one stream per page, closed on unmount.

**L11. Replay half-time is instantaneous in data.** Period 2's clock restarts at 45:00 right after period 1 ends at 47:03, so a replay would never show HT. The 20-real-second HT hold in 4.4 exists for that. Minute labels must come from each event's own period and minute (`45+2'`), not from the continuous clock, which would read 47' and then jump back to 45'.

**L12. First halves are not half of a match statistically.** Comparing a first-half value with a full-match average produces false "deviations" (pressing is higher early, long balls rise late). Insight compares first half with first halves (`max_period = 1` on both sides and on the baseline).

**L13. Tiny reference samples.** A tournament team in its second match has one earlier game. Insight needs at least two; say so instead of printing noise.

**L14. SQLite and threads.** FastAPI runs sync handlers in a thread pool. A single shared `sqlite3` connection raises "objects created in a thread can only be used in that same thread". Use per-thread connections and WAL.

**L15. Finished is not final.** Community and official feeds correct scorers and minutes after the whistle; refetch FT matches once after 24 hours before caching permanently.

**L16. OpenLigaDB specifics from its documentation.** The "current matchday" switches halfway between two matchdays, so a Monday request can already return next weekend. Data entry is by volunteers; a match can be over while the finished flag is still false, hence the 3-hour rule in step 5.

**L17. Tests must not touch the network.** CI and other developers have no keys. All provider tests run on recorded fixtures through `httpx.MockTransport`; a provider with no recorded fixture has its tests skipped with a clear message, not silently passed.

**L18. Recorded fixtures may contain the key.** `record_fixture.py` saves the response body only, never headers or the request URL's query string if it carries a key (API-Football uses a header, but check).

---

## 7. Tests and acceptance criteria

### 7.1 Offline tests

- Cache: a second call within TTL does not invoke `fetch`; after TTL it does; when `fetch` raises and a cached body exists, the result is returned with `stale=True`; when nothing is cached, the error propagates.
- Budget: the 9th `football_data` request inside one minute is refused; the 91st `api_football` request inside one day is refused; a 429 with `Retry-After: 30` blocks for 30 s.
- Status mapping tables for each adapter, including an unknown string mapping to `UNKNOWN`.
- Each adapter parses its recorded fixtures into valid `LiveMatch` objects; a deliberately truncated JSON body yields an error entry, not an exception out of `list_matches`.
- `time.ts`: local day to UTC range for `America/Los_Angeles` and `Asia/Tokyo`; minute labels `45+2'` and `90+4'`.

### 7.2 Replay tests (marked `data`; the Euro 2024 final, 3,304 events)

Snapshots are computed by passing match time `t` directly (make it injectable; do not sleep in tests). Separately test `match_time`: with `speed = 60` and `T1 = 2823` s, `e = 30` gives 1800; `e = 50` gives 2823 (HT); `e = 67.05` gives 2823 (hold ends at 67.05); `e = 77.05` gives 3423.

| Match time `t` | Expected |
|---|---|
| 10 min | LIVE, 0–0, label `10'` or `11'` |
| 46 min (inside first-half stoppage; the half lasts 47.05 min) | LIVE, label starts with `45+` |
| 48.5 min | 1–0, one goal incident: Nico Williams, home |
| 75 min | 1–1, second goal: Cole Palmer, away |
| 89 min | 2–1, third goal: Mikel Oyarzabal, home |
| 97 min | FT, 2–1, `shootout` is null, 7 substitutions and 4 cards in the incident list |

Replay of match 3941020 at FT: 0–0 with `shootout == (3, 0)`.

### 7.3 Insight tests (marked `data`)

- First-half summary of the final (`max_period = 1`): Spain 5 shots, 0.34 xG; England 3 shots, 0.28 xG; Spain's pass share is 68.7% (327 passes to 149).
- `halftime_insight(3943043, 768)` returns between 0 and 3 items, each with `abs((now - usual) / spread) >= 0.75`, and every `now` value equals the corresponding first-half summary value.
- Calling it with `t` before the end of period 1 returns `available: false`.

### 7.4 Manual acceptance (no API keys needed for 1 to 7)

1. `curl -s localhost:8000/api/live/providers` lists `replay` and `openligadb` as enabled, `football_data` and `api_football` as disabled with "Key needed", `espn` as off. No key material appears anywhere in the output.
2. Open `/live`. The provider strip matches item 1. The fixture list shows Bundesliga matches for a matchday that has them (use the date control), with kick-off times in your local timezone, or an empty state reading "No matches on this day" during a break.
3. In the replay launcher choose UEFA Euro 2024, Spain v England, 60x. The match view opens; after about 70 seconds (47 s of first half, the 20 s half-time hold, then the 46th-minute goal) the score reads 1–0 with "Nico Williams" in the timeline; the xG chart grows without a page reload; the header shows HT for about 20 seconds before that goal; it ends at FT 2–1 roughly two minutes after starting.
4. During that replay the browser's network panel shows exactly one `stream` request of type `eventsource`. Navigating away closes it, and the backend stops logging replay queries within a few seconds.
5. At HT and afterwards the halftime insight panel shows up to three statements per team, each quoting a "this half" and a "usual" number.
6. Disconnect from the internet and reload `/live`: replay still works; OpenLigaDB shows its last data marked stale, or an inline error for that provider only; the page does not break.
7. `sqlite3 data/app.db "select provider, count(*) from request_log group by 1"` shows OpenLigaDB counts consistent with the TTL policy (a 10-minute idle page makes about 1 request, not 60).
8. With `FOOTBALL_DATA_TOKEN` set and the backend restarted: the provider shows "Delayed", fixtures for the free competitions appear with a "Delayed" tag, and leaving `/live` open for 10 minutes produces at most 10 football-data requests in `request_log`.
9. `make test`, `npm test`, `npm run build` and `make design-check` (now including `/live`) all pass.
