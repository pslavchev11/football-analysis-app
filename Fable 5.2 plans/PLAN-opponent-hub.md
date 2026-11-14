# PLAN-opponent-hub

**Rank: 4 of 5.** This is the first thing a coach can actually use: pick an opponent, read the findings, click through to the evidence.
**Depends on:** PLAN-data-foundation, PLAN-analytics-findings, PLAN-design-system (all complete). **Unblocks:** a usable v1; PLAN-live-match-centre reuses the match page.
**Size:** about 3 working days.

The "expected" values below were computed from Euro 2024 on 2026-11-13.

---

## 0. Shared ground truth (identical in all five plans)

**Product.** ScoutIQ is a local-first opponent-analysis workstation for football coaches and analysts. Three jobs: (1) profile an opponent from event data, (2) show the evidence behind every claim, (3) follow a match day. It runs entirely on localhost. There is no LLM in these five plans.

**Repo layout:** `backend/scoutiq/{ingest,analytics,findings,live,api}/`, `frontend/src/{components/{shell,ui,pitch},lib,pages,styles}/`, root `PRODUCT.md DESIGN.md CLAUDE.md Makefile`.

**Stack (verified 2026-11-13):** backend Python 3.12, FastAPI 0.162, DuckDB 2.0. Frontend Vite 8.3, React 19.3, TypeScript 7.0, Tailwind 4.3, react-router 8.5, @tanstack/react-query 5.107, d3-scale 4.0, vitest 5.1. Several majors are newer than most training data; read current docs, do not downgrade.

**Conventions.** API prefix `/api` on `127.0.0.1:8000`; dev server on `5173`. StatsBomb pitch: x 0 to 120, y 0 to 80, every team attacks toward x = 120, y = 0 is the attacking team's left touchline. Dev dataset Euro 2024 = `(55, 282)`; Spain = 772, England = 768, Portugal = 780.

**UI rules (from PLAN-design-system):** start every UI session with the Taste Skill v1 invocation line in `CLAUDE.md`; use only token utilities (no literal colours or font sizes); numbers use the `num` utility; definition of done is `npm run build`, `npm test` and `make design-check` all passing.

---

## 1. Goal

Four screens, all driven by the URL:

| Route | Screen |
|---|---|
| `/` | redirect to the first available competition-season, or an onboarding empty state |
| `/c/:cid/:sid` | **Competition table**: every team with key metrics, sortable |
| `/c/:cid/:sid/team/:teamId/:tab?` | **Opponent Hub** with eight tabs and a findings rail |
| `/match/:matchId` | **Match page**: score, xG timeline, shot maps, team comparison, line-ups |

The test of success: starting from `/`, a person can reach "England go long from goal kicks (71%)" and see the chart behind it in three clicks, with no number on screen that the API did not return.

Out of scope: editing, authentication, live data (PLAN-live-match-centre), tactics board, PDF export (the Report tab has a print stylesheet only).

---

## 2. Files to touch

### Backend (small additions)

| File | Change |
|---|---|
| `backend/scoutiq/api/routers/catalog.py` | add `GET /api/competitions/{cid}/{sid}/table` |
| `backend/scoutiq/analytics/charts.py` | add `from_set_piece: bool` to each row of the `shots` payload; add `"period_ends": [float]` (minutes on the continuous clock) to `xg_timeline` |
| `backend/tests/test_teams_api.py` | tests for both |

`/table` response: `{"metrics": [catalogue entries], "baseline": {"valid", "n_teams", "reason"}, "teams": [{"team_id", "name", "matches", "goals", "goals_against", "values": {key: number|null}}]}`. Implementation: `team_metrics(competition_scope(cid, sid))` joined to names. It is the same computation the baseline cache already holds, so reuse it.

`from_set_piece`: true when the shot is in the `sp_shots` set from PLAN-analytics-findings 3.3 (within 15 s of a corner or free-kick pass in the same possession, or a direct free kick).

### Frontend (all new unless marked)

| File | Purpose |
|---|---|
| `frontend/src/api/client.ts` | `apiGet<T>(path, params)`; throws `ApiError {status, message}` |
| `frontend/src/api/types.ts` | TypeScript types for every response used |
| `frontend/src/api/queries.ts` | one React Query hook per endpoint |
| `frontend/src/lib/sample.ts` | parse/serialise sample params from the URL |
| `frontend/src/lib/date.ts` | timezone-safe date formatting |
| `frontend/src/lib/pitch.ts` | **edit:** add `toDefensiveFrame(x, y)` |
| `frontend/src/components/pitch/Pitch.tsx` | **edit:** add `half="defending"` (crops to x 0..60) |
| `frontend/src/components/charts/XgTimeline.tsx` | step chart |
| `frontend/src/components/hub/{HubHeader,SampleControl,FindingsRail,MetricGroup,BaselineNotice,ChartFigure}.tsx` | hub building blocks |
| `frontend/src/pages/Home.tsx` | redirect / onboarding |
| `frontend/src/pages/CompetitionTable.tsx` | team table |
| `frontend/src/pages/hub/Hub.tsx` | layout, tab routing |
| `frontend/src/pages/hub/{Overview,Pressing,BuildUp,Chances,SetPieces,Players,Matches,Report}Tab.tsx` | tabs |
| `frontend/src/pages/Match.tsx` | match page |
| `frontend/src/router.tsx` | **edit:** routes above |
| `frontend/src/main.tsx` | **edit:** `QueryClientProvider` |
| `frontend/src/lib/sample.test.ts`, `date.test.ts`, `pitch.test.ts` (edit) | unit tests |

---

## 3. Screen specifications

### 3.1 URL is the state

- Sample parameters live in the query string: `n` (last N matches; absent means all), `venue` (`home` or `away`; absent means both). `lib/sample.ts` exports `readSample(searchParams)` and `sampleToApi(sample)` (which produces `{last_n, venue}`), and drops invalid values rather than throwing.
- The selected finding is `?f=F07`.
- Changing tab keeps the query string. Changing team resets `f` but keeps `n` and `venue`.
- An unknown `:tab` renders Overview.

### 3.2 Competition table (`/c/:cid/:sid`)

- `PageHeader` title = competition name and season ("UEFA Euro 2024"); meta = "24 teams, 51 matches". A competition-season `Segmented` or select in the `TopBar` lists everything from `/api/competitions`.
- `DataTable` from `/table`. Columns: team (`TeamBadge` + name), MP, GF, GA, npxG/90, npxGA/90, PPDA, field tilt, long goal kicks %, set-piece xG/90. Labels and decimals come from the catalogue in the response, not from frontend constants. Default sort: npxG/90 descending. Row click goes to the hub.
- When `baseline.valid` is false, show `BaselineNotice` above the table with the API's `reason` text, and sort by MP descending so the focus club is first.

### 3.3 Opponent Hub layout

```
┌ TopBar: Opponents / UEFA Euro 2024 / Spain                      [sample control] ┐
├ HubHeader: [badge] SPAIN   7 matches · 715 min · confidence: medium              │
│            Stat row: GF 15 | GA 4 | npxG/90 1.33 | npxGA/90 0.71 | PPDA 11.0     │
├ Tabs: OVERVIEW PRESSING BUILD-UP CHANCES SET PIECES PLAYERS MATCHES REPORT       │
├───────────────────────────────────────────────┬──────────────────────────────────┤
│ tab content (scrolls)                         │ FindingsRail (22rem, scrolls)    │
└───────────────────────────────────────────────┴──────────────────────────────────┘
```

- **`SampleControl`**: `Segmented` with All / Last 5 / Last 3, and a second with Both / Home / Away. Options that exceed the team's match count are disabled (a team with 4 matches cannot pick "Last 5"). For international tournaments "home/away" is nominal; keep the control but it needs no special handling.
- **`HubHeader`**: values come from `/profile` (`sample`, `record`, metrics). Confidence is shown as text, with a `Tag tone="warn"` when it is `low`.
- **`FindingsRail`**: the list from `/findings`, already sorted by the API. Each is a `FindingRow`. Clicking one sets `?f=<id>` **and** navigates to `evidence.tab`. The selected finding has `bg-raised`. Above the list, one line: "N findings from M matches". Empty list: "Nothing stands out from the competition average in this sample." The rail is hidden on the Report tab and below 1280 px it moves under the tab content.
- **`ChartFigure`**: wraps every chart in `<figure>` with a `<figcaption>` holding a title and a **one-sentence text summary computed from the same data** (for example "46% of final-third entries come down the left, 20% through the centre, 34% down the right."). When `?f=` points at a finding whose `evidence.chart` matches this figure's `chartName`, the figure gets a 1 px accent outline and is scrolled into view once.

### 3.4 Tabs

Every tab shows, at the top, the findings whose `category` belongs to it (same `FindingRow`, compact), then the charts, then the relevant metrics as `MetricRow`s.

| Tab | Finding categories | Charts (endpoint) | Metrics |
|---|---|---|---|
| Overview | all (top 5) | formations list (`charts/formations`); entries `ZoneLayer` (`charts/entries`) | all catalogue metrics in four `MetricGroup`s: Attack, Defence, Pressing, Build-up |
| Pressing | pressing | `HeatGridLayer` on a full horizontal pitch (`charts/pressure_grid`) | ppda, high_regains_p90, pressures_p90, pressure_f3_share |
| Build-up | build_up, territory | `NetworkLayer` on a full vertical pitch (`charts/pass_network`); entries zones | goal_kick_long_pct, forward_pass_pct, pass_completion, pass_share, field_tilt, entries |
| Chances | attack, defence | two half-pitches side by side: "Shots they take" (`charts/shots?side=for`, attacking half, accent) and "Shots they concede" (`side=against`, **defending half, flipped**, series-2) | npxg_p90, shots_p90, npxg_per_shot, npxga_p90, crosses_p90 |
| Set pieces | set_pieces | the same two half-pitches filtered to `from_set_piece` | sp_xg_p90, sp_xga_p90 |
| Players | players | none | `DataTable`: #, name, position group, MP, starts, minutes, npxG/90, xA/90, then six `AttributeCell` columns. Default sort minutes descending. The `attributes_note` from the API is shown as a line of `text-xs text-ink-3` under the table |
| Matches | none | none | `DataTable`: date, stage, opponent (with H/A), score, result (W/D/L as text). Row click goes to `/match/:id` |
| Report | none | none | the four sections from `/report`, each line followed by its finding IDs as `num text-xs`; a Print button (`window.print()`) and a `@media print` block that hides the rail, nav and top bar and switches to dark text on white |

**The defensive flip.** Shots in the `against` payload are in the *shooter's* frame (shooter attacks toward x = 120, y = 0 is the shooter's left). To show them on the goal the scouted team defends, from the scouted team's point of view, map each with `toDefensiveFrame(x, y) = (120 - x, 80 - y)` and draw on `half="defending"`. After the flip, y = 0 is the scouted team's own left, so "they concede down their left" reads correctly.

### 3.5 Match page (`/match/:matchId`)

- Header: both `TeamBadge`s, names in `display`, score in `num text-3xl`, stage and date as meta. Score formatting: `2–1`; after extra time `1–1 (aet)`; after a shootout `1–1 (5–3 pens)`.
- `XgTimeline` from `/api/matches/{id}/summary`: an SVG step chart built with `d3-scale` only. X is minutes on the continuous clock; vertical 1 px lines at each `period_ends` value, labelled HT, FT, ET HT; home in accent, away in series-2; goals are filled dots with a `<title>`. Fixed height 220 px, responsive width via `viewBox`.
- Two half-pitch shot maps (each team's shots, attacking half).
- Team comparison: a two-column list of the catalogue metrics for this match (home value, label, away value).
- Line-ups: two columns from `/api/matches/{id}`, starters then substitutes, jersey number in `num`.

### 3.6 Loading, empty, error (every query)

- Loading: `Skeleton` rows that match the final layout height. No spinners, no layout jump.
- 404 for a team or match: `ErrorState` with the API's `detail` text and a link back to the competition table.
- Network failure: `ErrorState` "Cannot reach the ScoutIQ API on port 8000. Start it with `make api`." with Retry.
- `/api/health` says `data_ready: false`: `Home` shows `EmptyState` titled "No match data yet" with the command `make ingest SET=euro2024` in `num` and a Refresh button that calls `POST /api/admin/refresh` then refetches.

---

## 4. Implementation order

**Step 1. Backend additions** (section 2) and their tests. *Check:* `curl -s localhost:8000/api/competitions/55/282/table | python -m json.tool | grep -c team_id` prints 24.

**Step 2. `api/client.ts`, `types.ts`, `queries.ts`.** Write the types by reading real responses (`curl` each endpoint once and type what is there, including `null`s). Query keys are arrays that include **every** parameter: `["profile", teamId, cid, sid, sample.n ?? "all", sample.venue ?? "both"]`. Set `staleTime: 5 * 60_000` and `retry: 1` globally; do not retry on 404.

**Step 3. `lib/sample.ts`, `lib/date.ts`, pitch edits**, with tests (section 6.1).

**Step 4. Router and `Home`.** Routes from section 1. `Home` reads `/api/health` and `/api/competitions`.

**Step 5. `CompetitionTable`.** *Check:* 24 rows; sorting PPDA ascending puts Austria first.

**Step 6. Hub frame:** `Hub`, `HubHeader`, `SampleControl`, `FindingsRail`, tab routing, `ChartFigure`. Tabs render placeholders. *Check:* clicking a finding changes the tab and the URL.

**Step 7. Tabs** in this order: Overview, Chances, Pressing, Build-up, Set pieces, Players, Matches, Report. After each tab: `npm run build`, then `npx impeccable detect "http://localhost:5173/c/55/282/team/772/<tab>"`.

**Step 8. Match page** and `XgTimeline`.

**Step 9. Review loop.** Extend `make design-check` to also scan `/c/55/282`, `/c/55/282/team/772`, `/c/55/282/team/772/chances` and `/match/3943043`. Run `/impeccable critique the opponent hub`, fix P0/P1; `/impeccable harden the opponent hub` (long names, empty and error states, overflow); `/impeccable audit the opponent hub`, fix accessibility P0/P1.

**Step 10.** Walk the manual acceptance list in 6.2 against the single-club dataset too (`make ingest` with `--competition 9 --season 281`).

---

## 5. Edge cases found while exploring (a weaker model will miss these)

**H1. Date-only strings shift by a day.** `new Date("2024-07-14")` is parsed as UTC midnight; formatted in any timezone west of UTC it displays 13 July. `lib/date.ts` must split the string and build the label from its parts (`14 Jul 2024`) without constructing a timezone-dependent `Date`. `kick_off` is venue-local with no timezone: show it as given ("19:00"), never convert.

**H2. Conceded shots are in the shooter's frame.** Drawn unflipped they appear at the same end as the team's own shots and mirror left and right. See the defensive flip in 3.4. This is the single easiest way to tell a coach the wrong flank.

**H3. Missing query-key parameters show the wrong sample.** If `n` or `venue` is left out of a React Query key, switching from "All" to "Last 3" keeps showing the cached full-sample numbers with no error. Every hook takes the sample and puts it in the key.

**H4. Small samples change what is valid.** With "Last 3", `confidence` becomes `low`; with one match some metrics are `null` (no goal kicks, zero denominators). `formatMetric(null)` renders an en dash; `MetricRow` hides its track when `value`, `mean` or `sd` is null; charts with zero rows render the empty pitch plus "No shots in this sample." Never render `NaN`, `null` or `undefined` as text.

**H5. Single-club datasets.** In Bundesliga 2023/24 every team except Bayer Leverkusen has two matches. `baseline.valid` is false: the table shows the notice, `MetricRow`s show values without rank or track, and only absolute findings appear. Do not hide the dataset; it is the most recent club season available.

**H6. Shootouts and extra time in scores.** Portugal v Slovenia is stored as 0–0 and must read `0–0 (3–0 pens)`. England v Switzerland is `1–1 (5–3 pens)`. In the Matches tab the result letter for a shootout is `D` with "(pens W)" or "(pens L)". A match with `decided_by = "extra_time"` appends `(aet)`.

**H7. Long names.** Half the players have no nickname, so `display_name` can still be long. Table name cells truncate with an ellipsis and carry the full name in `title`. Team names such as "Brighton & Hove Albion WFC" must not wrap the header onto three lines: `display` type, single line, truncation.

**H8. Shot markers overlap at the penalty spot.** Penalties are excluded from both shot maps by default (they are non-penalty maps, consistent with npxG). Say so in the figure summary: "Penalties not shown."

**H9. Selected finding without matching chart.** F17, F18 and F19 point at charts on Overview or Players. If the chart for `?f=` is not on the current tab, do nothing visible; never throw. If `?f=` names an ID that is not in the current findings list (because the sample changed), drop the parameter silently.

**H10. Scroll-into-view fights the user.** Highlighting must scroll once when `f` changes, not on every re-render or refetch. Key the effect on the finding ID.

**H11. The pass network payload is keyed by position.** There are up to 25 StatsBomb position names. Abbreviate for labels with a fixed map (Goalkeeper GK, Left Center Back LCB, Right Wing Back RWB, Center Defensive Midfield CDM, Left Center Forward LCF, and so on); unknown names fall back to their initials. Draw the network on a **vertical** pitch so left is left.

**H12. `DataTable` identity.** Use `team_id`, `player_id`, `match_id` for row keys. Player names are not unique.

**H13. react-router 8 and React 19.** APIs differ from v6-era examples (data routers, typed params, `use` for promises). Follow the installed version's docs. `useSearchParams` updates must use the functional form so two controls changing different params in the same tick do not overwrite each other.

**H14. Detector scans of app routes need data.** `npx impeccable detect <url>` renders the page in headless Chrome; if the backend is not running the scan checks the error state and passes trivially. `make design-check` must first `curl -f localhost:8000/api/health`.

**H15. Print view.** Dark backgrounds do not print. The Report tab's print CSS sets white background and dark text using print-only overrides in `tokens.css`, which is the one sanctioned place for extra literal colours; declare them in `DESIGN.md` so the drift rule stays quiet.

**H16. Home/away in tournaments.** "Home" is whichever side StatsBomb lists first; Spain is "home" in the final in Berlin. Label the control "Listed first / Listed second" when the competition row has `international: true`, otherwise "Home / Away". Use that flag, not `country_name` (the Euros are `"Europe"`, the same as the Champions League).

---

## 6. Tests and acceptance criteria

### 6.1 Unit tests (`npm test`)

- `readSample("?n=3&venue=home")` is `{n: 3, venue: "home"}`; `?n=abc&venue=x` is `{}`; `sampleToApi({})` yields no `last_n` key.
- `formatDate("2024-07-14")` is `"14 Jul 2024"` regardless of `process.env.TZ` (run the test with `TZ=America/Los_Angeles`).
- `toDefensiveFrame(110, 10)` is `(10, 70)`.
- `formatScore` for `{home: 0, away: 0, decided_by: "penalties", shootout: {home: 3, away: 0}}` is `"0–0 (3–0 pens)"`; regular `2–1`; extra time `"1–1 (aet)"` style.
- Position abbreviation map: `"Left Center Back"` is `"LCB"`; an unknown `"Left Inverted Wing Back"` is `"LIWB"`.

### 6.2 Manual acceptance (Euro 2024 ingested, `make api` and `make web` running)

1. `/` redirects to `/c/55/282`. The table has 24 rows. Sorting PPDA ascending: Austria 10.1 at the top, Slovenia 24.0 at the bottom.
2. Click Spain. The URL is `/c/55/282/team/772`. The header reads 7 matches, 715 min, confidence medium; the stat row reads GF 15, GA 4, npxG/90 1.33, npxGA/90 0.71, PPDA 11.0.
3. The findings rail contains F07 "Attacks down the left" and F18 "Changes shape". Clicking F07 goes to the Build-up tab with `?f=F07`, and the entries figure is outlined, showing 46% left, 20% centre, 34% right, with the 46% lane on the **left** of the vertical pitch.
4. Chances tab: "Shots they take" shows 123 markers on the right-hand (attacking) half; "Shots they concede" shows 75 markers on the left-hand (defending) half. Hovering a marker shows player, minute and xG.
5. Switch the sample to Last 3: the URL gains `?n=3`, the header reads 3 matches and confidence **low** with a warning tag, and every number on the page changes. Reload the page: the same state is restored.
6. Go to `/c/55/282/team/768` (England): the rail contains F04 "Goes long from goal kicks" with 71%, and F07 naming the **right**.
7. Players tab for Spain: Lamine Yamal's row is present with attributes; at least one player shows en dashes with the "Under 180 minutes" tooltip; sorting by any attribute keeps those players at the bottom in both directions.
8. Matches tab for Spain: 7 rows, the first is 14 Jul 2024, Final, England, 2–1, W. Clicking it opens `/match/3943043` with score 2–1, an xG timeline with an HT and an FT line, and two shot maps.
9. `/match/3941020` shows `0–0 (3–0 pens)` and the timeline has four period lines (HT, FT, ET HT, end).
10. `/c/55/282/team/99999` shows the error state with a link back; nothing crashes.
11. Stop the backend and reload: the "Cannot reach the ScoutIQ API" state appears with a working Retry once the backend is back.
12. With Bundesliga 2023/24 ingested: its table shows the baseline notice; Bayer Leverkusen's hub shows metric values without ranks and no z-based findings.
13. Report tab: four sections; every line ends with finding IDs that exist in the rail; print preview is black on white with no navigation.
14. Set the system clock's timezone to Los Angeles and reload the Matches tab: the final is still 14 Jul 2024.
15. `npm run build`, `npm test`, `make test` and `make design-check` all pass. No text on any hub tab is under 12 px, and `grep -rEn "#[0-9a-fA-F]{3,8}\b|oklch\(" frontend/src/pages frontend/src/components/hub frontend/src/components/charts` returns nothing.
