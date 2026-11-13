# PLAN-analytics-findings

**Rank: 2 of 5.** This is the product's actual value: turning 190,000 raw events into a dozen statements a coach can act on.
**Depends on:** PLAN-data-foundation (complete, Euro 2024 ingested). **Unblocks:** PLAN-opponent-hub, and the halftime feature in PLAN-live-match-centre.
**Can run in parallel with:** PLAN-design-system (they touch different directories).
**Size:** about 2 to 3 working days.

Every SQL statement in this plan was run on Euro 2024 on 2026-11-13. The "expected" numbers are real outputs.

---

## 0. Shared ground truth (identical in all five plans)

**Product.** ScoutIQ is a local-first opponent-analysis workstation for football coaches and analysts. Three jobs: (1) profile an opponent from event data, (2) show the evidence behind every claim, (3) follow a match day. It runs entirely on localhost. There is no LLM in these five plans: the app must be fully useful with deterministic analytics first.

**Repo layout:** `backend/scoutiq/{config.py, store.py, ingest/, analytics/, findings/, live/, api/}`, `backend/tests/`, `frontend/`, `data/` (gitignored: `raw/`, `parquet/`, `app.db`).

**Stack (verified 2026-11-13):** Python 3.12, FastAPI 0.162, DuckDB 2.0, PyArrow 26, pytest 9.2, `uv`. Frontend: Vite 8.3, React 19.3, TypeScript 7.0, Tailwind 4.3. Several of these majors are newer than most training data; read current docs rather than downgrading.

**Conventions.**
- API prefix `/api`, backend on `127.0.0.1:8000`.
- StatsBomb pitch: x 0 to 120, y 0 to 80. **Every team always attacks toward x = 120.** y = 0 is the attacking team's left touchline.
- Competition-season = `(competition_id, season_id)`. Dev default Euro 2024 = `(55, 282)`. Spain is `team_id = 772`, England is `768`.
- Sort events by `idx`. Exclude `period = 5` (shootouts) from every statistic.
- DuckDB access goes through `scoutiq.store.cursor()`; tables available: `events` (41 columns, see PLAN-data-foundation 4.1), `matches`, `lineups`, `competitions`.

---

## 1. Goal

Given a team, a competition-season and a sample (all matches, last N, home/away, or "first half only"), the backend returns:

1. a **profile**: about 20 team metrics, each with its competition baseline, z-score, rank and direction;
2. **findings**: rule-based statements with stable IDs (`F01`...), a severity, a confidence, a coach-facing implication, and a pointer to the chart that proves it;
3. **player rows**: minutes, per-90 output, and six derived 1 to 20 attributes;
4. **chart data**: shot maps, pressure grid, pass network, zone entries, xG timeline;
5. a **deterministic report** that arranges the findings into a game plan.

Out of scope: any LLM, any frontend, 360 data.

---

## 2. Files to touch

| File | New/edit | Purpose |
|---|---|---|
| `backend/scoutiq/analytics/__init__.py` | new | empty |
| `backend/scoutiq/analytics/scope.py` | new | resolves a sample, builds the SQL prelude |
| `backend/scoutiq/analytics/team.py` | new | team metrics query + metric catalogue |
| `backend/scoutiq/analytics/setpieces.py` | new | set-piece attribution |
| `backend/scoutiq/analytics/baseline.py` | new | competition baseline, cached |
| `backend/scoutiq/analytics/players.py` | new | minutes, per-90s, attributes |
| `backend/scoutiq/analytics/charts.py` | new | chart payloads |
| `backend/scoutiq/findings/__init__.py` | new | empty |
| `backend/scoutiq/findings/rules.py` | new | rule table |
| `backend/scoutiq/findings/engine.py` | new | evaluates rules |
| `backend/scoutiq/findings/report.py` | new | deterministic report |
| `backend/scoutiq/api/routers/teams.py` | new | endpoints |
| `backend/scoutiq/api/main.py` | edit | include the router; clear baseline cache in `/api/admin/refresh` |
| `backend/tests/test_team_metrics.py` | new | marked `data` |
| `backend/tests/test_players.py` | new | marked `data` |
| `backend/tests/test_findings.py` | new | offline, synthetic profiles |
| `backend/tests/test_teams_api.py` | new | marked `data` |

---

## 3. Core building blocks (tested SQL)

### 3.1 The scope prelude

Every analytics query starts from the same `WITH` prelude so that "which matches, up to which period" is decided in one place. `scope.py` exposes:

```python
@dataclass(frozen=True)
class Scope:
    competition_id: int
    season_id: int
    pairs: tuple[tuple[int, int], ...]   # (team_id, match_id)
    max_period: int = 4                  # 1 = first half only, 2 = regulation, 4 = incl. extra time

def team_scope(team_id, cid, sid, last_n=None, venue=None, max_period=4) -> Scope
def competition_scope(cid, sid, max_period=4) -> Scope     # every (team, match) pair
def match_scope(match_id, max_period=4) -> Scope           # both teams of one match
def prelude(scope) -> str
```

`team_scope` picks matches where the team is home or away (filtered by `venue` in `{"home","away",None}`), ordered by `match_date DESC, kick_off DESC`, limited to `last_n`. If it finds zero matches, raise `LookupError` (the router turns that into a 404).

`prelude(scope)` returns this text (pairs inlined as a `VALUES` list; they are integers from our own database, so inlining is safe):

```sql
WITH sample(team_id, match_id) AS (VALUES (772, 3930158), ...),
period_len AS (
  SELECT match_id, period, max(ts_seconds) AS len
  FROM events
  WHERE period <= {max_period} AND period < 5
    AND match_id IN (SELECT match_id FROM sample)
  GROUP BY 1, 2),
period_offset AS (
  SELECT match_id, period,
         coalesce(sum(len) OVER (PARTITION BY match_id ORDER BY period
                  ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS off
  FROM period_len),
match_len AS (SELECT match_id, sum(len) / 60.0 AS match_min FROM period_len GROUP BY 1),
ev AS (
  SELECT e.*, o.off + e.ts_seconds AS t_abs
  FROM events e JOIN period_offset o USING (match_id, period))
```

`ev` is therefore already restricted to the sampled matches, to `period <= max_period`, and never contains period 5. `t_abs` is seconds since kick-off on a continuous clock. `match_min` is real playing time including stoppage and extra time.

### 3.2 Team metrics query

Append this to the prelude. It returns one row per team in the sample. Runtime on all 24 Euro 2024 teams: 0.45 s.

```sql
, own AS (
  SELECT s.team_id, e.match_id,
    coalesce(sum(shot_xg) FILTER (WHERE type='Shot' AND sub_type<>'Penalty'), 0) AS npxg,
    count(*) FILTER (WHERE type='Shot' AND sub_type<>'Penalty') AS np_shots,
    count(*) FILTER (WHERE type='Shot' AND outcome='Goal')
      + count(*) FILTER (WHERE type='Own Goal For') AS goals,
    count(*) FILTER (WHERE type='Pass') AS passes,
    count(*) FILTER (WHERE type='Pass' AND outcome='Complete') AS passes_completed,
    count(*) FILTER (WHERE type='Pass' AND x>=80) AS f3_passes,
    count(*) FILTER (WHERE x>=48 AND (type IN ('Interception','Foul Committed','Dribbled Past')
                                      OR (type='Duel' AND sub_type='Tackle'))) AS def_actions_high60,
    count(*) FILTER (WHERE x>=80 AND (type IN ('Ball Recovery','Interception')
        OR (type='Duel' AND sub_type='Tackle' AND outcome IN ('Won','Success In Play','Success Out')))) AS high_regains,
    count(*) FILTER (WHERE type='Pressure') AS pressures,
    count(*) FILTER (WHERE type='Pressure' AND x>=80) AS pressures_f3,
    count(*) FILTER (WHERE type='Pass' AND sub_type='Goal Kick') AS goal_kicks,
    count(*) FILTER (WHERE type='Pass' AND sub_type='Goal Kick' AND pass_length>=35) AS goal_kicks_long,
    count(*) FILTER (WHERE type='Pass' AND pass_cross AND sub_type IS NULL) AS crosses,
    count(*) FILTER (WHERE type='Pass' AND sub_type IS NULL AND end_x-x>=10) AS fwd_passes,
    count(*) FILTER (WHERE type='Pass' AND sub_type IS NULL) AS op_passes,
    count(*) FILTER (WHERE type IN ('Pass','Carry') AND x<80 AND end_x>=80
        AND (type='Carry' OR outcome='Complete') AND end_y<26.67) AS ent_left,
    count(*) FILTER (WHERE type IN ('Pass','Carry') AND x<80 AND end_x>=80
        AND (type='Carry' OR outcome='Complete') AND end_y BETWEEN 26.67 AND 53.33) AS ent_centre,
    count(*) FILTER (WHERE type IN ('Pass','Carry') AND x<80 AND end_x>=80
        AND (type='Carry' OR outcome='Complete') AND end_y>53.33) AS ent_right
  FROM sample s JOIN ev e ON e.match_id=s.match_id AND e.team_id=s.team_id
  GROUP BY 1, 2),
opp AS (
  SELECT s.team_id, e.match_id,
    coalesce(sum(shot_xg) FILTER (WHERE type='Shot' AND sub_type<>'Penalty'), 0) AS npxga,
    count(*) FILTER (WHERE type='Shot' AND sub_type<>'Penalty') AS np_shots_against,
    count(*) FILTER (WHERE type='Shot' AND outcome='Goal')
      + count(*) FILTER (WHERE type='Own Goal For') AS goals_against,
    count(*) FILTER (WHERE type='Pass') AS opp_passes,
    count(*) FILTER (WHERE type='Pass' AND x>=80) AS opp_f3_passes,
    count(*) FILTER (WHERE type='Pass' AND x<=72
        AND coalesce(sub_type,'') NOT IN ('Goal Kick','Corner','Free Kick','Throw-in','Kick Off')) AS opp_buildup_passes
  FROM sample s JOIN ev e ON e.match_id=s.match_id AND e.team_id<>s.team_id AND e.team_id IS NOT NULL
  GROUP BY 1, 2),
j AS (SELECT o.*, p.* EXCLUDE (team_id, match_id), ml.match_min
      FROM own o JOIN opp p USING (team_id, match_id) JOIN match_len ml USING (match_id))
SELECT team_id, count(*) AS matches, sum(match_min) AS mins,
  sum(goals) AS goals, sum(goals_against) AS goals_against,
  sum(npxg)*90/sum(match_min) AS npxg_p90,
  sum(npxga)*90/sum(match_min) AS npxga_p90,
  sum(np_shots)*90/sum(match_min) AS shots_p90,
  sum(npxg)/nullif(sum(np_shots),0) AS npxg_per_shot,
  100.0*sum(passes)/nullif(sum(passes)+sum(opp_passes),0) AS pass_share,
  100.0*sum(passes_completed)/nullif(sum(passes),0) AS pass_completion,
  100.0*sum(f3_passes)/nullif(sum(f3_passes)+sum(opp_f3_passes),0) AS field_tilt,
  sum(opp_buildup_passes)*1.0/nullif(sum(def_actions_high60),0) AS ppda,
  sum(high_regains)*90/sum(match_min) AS high_regains_p90,
  sum(pressures)*90/sum(match_min) AS pressures_p90,
  100.0*sum(pressures_f3)/nullif(sum(pressures),0) AS pressure_f3_share,
  100.0*sum(goal_kicks_long)/nullif(sum(goal_kicks),0) AS goal_kick_long_pct,
  sum(crosses)*90/sum(match_min) AS crosses_p90,
  100.0*sum(fwd_passes)/nullif(sum(op_passes),0) AS forward_pass_pct,
  100.0*sum(ent_left)/nullif(sum(ent_left)+sum(ent_centre)+sum(ent_right),0) AS entries_left_pct,
  100.0*sum(ent_centre)/nullif(sum(ent_left)+sum(ent_centre)+sum(ent_right),0) AS entries_centre_pct,
  100.0*sum(ent_right)/nullif(sum(ent_left)+sum(ent_centre)+sum(ent_right),0) AS entries_right_pct
FROM j GROUP BY 1
```

### 3.3 Set-piece attribution (append to the prelude; one row per team)

```sql
, sp AS (
  SELECT match_id, possession, team_id, min(t_abs) AS t0
  FROM ev WHERE type='Pass' AND sub_type IN ('Corner','Free Kick') GROUP BY 1, 2, 3),
sp_shots AS (
  SELECT e.match_id, e.team_id, e.shot_xg
  FROM ev e JOIN sp ON sp.match_id=e.match_id AND sp.possession=e.possession AND sp.team_id=e.team_id
  WHERE e.type='Shot' AND e.sub_type='Open Play' AND e.t_abs - sp.t0 BETWEEN 0 AND 15
  UNION ALL
  SELECT match_id, team_id, shot_xg FROM ev WHERE type='Shot' AND sub_type IN ('Free Kick','Corner'))
SELECT team_id, count(*) AS sp_shots, sum(shot_xg) AS sp_xg FROM sp_shots GROUP BY 1
```

`setpieces.py` runs this for "for" and, by joining `sample` on `e.team_id <> s.team_id`, for "against". Convert to per 90 using `mins` from 3.2. Metric keys: `sp_xg_p90`, `sp_xga_p90`.

### 3.4 Metric catalogue (`team.py`)

A list of dicts; the API returns it so the frontend never hard-codes labels.

| key | label | unit | higher_is | decimals |
|---|---|---|---|---|
| `npxg_p90` | Non-penalty xG | per 90 | better | 2 |
| `npxga_p90` | Non-penalty xG against | per 90 | worse | 2 |
| `shots_p90` | Shots | per 90 | better | 1 |
| `npxg_per_shot` | Shot quality | xG/shot | better | 2 |
| `pass_share` | Pass share | % | neutral | 1 |
| `pass_completion` | Pass completion | % | neutral | 1 |
| `field_tilt` | Field tilt | % | neutral | 1 |
| `ppda` | PPDA | passes | neutral | 1 |
| `high_regains_p90` | High regains | per 90 | better | 1 |
| `pressures_p90` | Pressures | per 90 | neutral | 0 |
| `pressure_f3_share` | Pressures in final third | % | neutral | 1 |
| `goal_kick_long_pct` | Long goal kicks | % | neutral | 0 |
| `forward_pass_pct` | Forward passes | % | neutral | 1 |
| `crosses_p90` | Open-play crosses | per 90 | neutral | 1 |
| `entries_left_pct` / `entries_centre_pct` / `entries_right_pct` | Final-third entries left / centre / right | % | neutral | 0 |
| `sp_xg_p90` | Set-piece xG | per 90 | better | 2 |
| `sp_xga_p90` | Set-piece xG against | per 90 | worse | 2 |

Label "Pass share" must not be called "possession": it is a pass-count proxy.

### 3.5 Player minutes (derive from events, not from lineup intervals)

```sql
, offs AS (SELECT match_id, player_id, min(t_abs) AS t_off FROM ev
           WHERE type='Substitution' OR card IN ('Red Card','Second Yellow') GROUP BY 1, 2),
ons  AS (SELECT match_id, replacement_id AS player_id, min(t_abs) AS t_on FROM ev
         WHERE type='Substitution' GROUP BY 1, 2),
player_minutes AS (
  SELECT l.match_id, l.team_id, l.player_id,
    (coalesce(offs.t_off, ml.match_min*60) - CASE WHEN l.started THEN 0 ELSE ons.t_on END) / 60.0 AS mins
  FROM lineups l JOIN match_len ml USING (match_id)
  LEFT JOIN offs USING (match_id, player_id) LEFT JOIN ons USING (match_id, player_id)
  WHERE l.started OR ons.t_on IS NOT NULL)
```

Verified invariants on Euro 2024: 1,122 starters; every player with `appeared = true` gets minutes; team minutes divided by match minutes is between 10.19 and 11.00; only two team-matches fall below 10.99 (Czech Republic v Turkey at 10.19 and Scotland v Germany at 10.42, both red cards).

---

## 4. Implementation order

**Step 1. `scope.py`** as in 3.1. *Check:* `team_scope(772, 55, 282)` has 7 pairs; `last_n=3` has 3; `competition_scope(55, 282)` has 102.

**Step 2. `team.py`.** `team_metrics(scope) -> dict[int, dict]` runs 3.2, merges 3.3, and returns `{team_id: {key: value}}`. `METRICS` is the catalogue. *Check:* the Spain row matches section 7.

**Step 3. `baseline.py`.** `get_baseline(cid, sid, max_period=4) -> Baseline`. It computes `team_metrics(competition_scope(...))`, keeps teams with `matches >= 3`, and stores per metric: `mean`, population `sd`, the sorted values, and `n_teams`. Cache in a module-level dict keyed `(cid, sid, max_period)`; expose `clear()`. `Baseline.valid` is false when `competitions.coverage == 'single_team'` or `n_teams < 8`. Helpers: `z(key, value)` (null when `sd == 0` or baseline invalid) and `rank(key, value)` (1 = highest).

**Step 4. `players.py`.**
- `player_table(scope_for_team, baseline_scope) -> list[dict]`.
- Per player in the team sample: `display_name`, `jersey_number`, `position_group`, `matches`, `starts`, `mins`, and per-90 values: `npxg`, `xa`, `prog_actions`, `pressures`, `ball_wins`, plus `pass_completion`.
- `xa`: `SUM(s.shot_xg)` over shots `s` joined to passes `p` on `p.event_id = s.shot_key_pass_id`, grouped by `p.player_id`.
- `prog_actions`: completed passes or carries with `end_x - x >= 10 AND end_x >= 60`.
- `ball_wins`: `Interception` + `Ball Recovery` + tackles with outcome in (`Won`, `Success In Play`, `Success Out`).
- Position group from the player's most frequent `position` string in scope: contains `Goalkeeper` gives GK; contains `Center Back` gives CB; contains `Back` (anything else, including wing backs) gives FB; contains `Defensive Midfield` or `Center Midfield` gives CM; contains `Attacking Midfield`, `Wing` or is `Left Midfield`/`Right Midfield` gives AMW; contains `Forward` or `Striker` gives ST. Test in that order.
- **Attributes (1 to 20).** For each of the six measures, take the player's percentile among all players *in the whole competition-season* with the same position group and at least 180 minutes; attribute = `max(1, ceil(percentile * 20))`. Names: `Threat` (npxg), `Creativity` (xa), `Progression` (prog_actions), `Pressing` (pressures), `Ball winning` (ball_wins), `Retention` (pass_completion). Players under 180 competition minutes get `attributes: null` and `"low_minutes": true`. Every payload carries `"attributes_note": "Derived from event data percentiles by position. Not scouting grades."`

**Step 5. `charts.py`.** Each function takes a scope and returns JSON-ready data.

| name | payload |
|---|---|
| `shots` (param `side` = `for`/`against`) | `[{x, y, xg, outcome, sub_type, body_part, play_pattern, minute, period, match_id, player}]`, penalties included but flagged by `sub_type` |
| `pressure_grid` | 12 x 8 grid (10 x 10 yard cells) of the team's `Pressure` counts per 90: `{"cols":12,"rows":8,"cells":[...96 numbers, row-major, row 0 = y 0..10]}` |
| `pass_network` | nodes keyed by **position name** (not player) with mean `x`,`y` of completed open-play passes and `count`; edges between passer position and recipient position with `count >= 3 * matches`. The recipient's position is that player's most frequent `position` in that match: `SELECT match_id, player_id, mode(position) FROM ev WHERE position IS NOT NULL GROUP BY 1, 2`, joined on `pass_recipient_id` (tested: Spain's top edge is Left Center Back to Right Center Back, 112 passes over 7 matches) |
| `entries` | `{left, centre, right}` counts and percentages |
| `formations` | `[{"formation":"4-2-3-1","starts":7}]` from `Starting XI` rows, plus `"shifts":[{"match_id","minute","from","to"}]` from `Tactical Shift` rows **where the formation actually changed** |
| `xg_timeline` (match scope only) | per team, a step series `[{"t_min": float, "xg_cum": float, "goal": bool, "player": str}]` |

Formation formatting: join the digits with hyphens (`4231` becomes `4-2-3-1`, `41212` becomes `4-1-2-1-2`).

**Step 6. `findings/rules.py` and `engine.py`.** See section 5.

**Step 7. `findings/report.py`.** `build_report(profile, findings, players) -> dict` with four sections in this order: `how_they_play` (categories shape, build-up, pressing, territory), `where_they_hurt_you` (attack, set pieces for, key players), `where_to_hurt_them` (defence, set pieces against, build-up weaknesses), `caveats` (sample size, confidence, coverage). Each section is a list of `{"text": str, "finding_ids": [str]}`. Text comes only from the findings' `implication` strings; the report adds no new claims. If there are no findings for a section, include one line: "Nothing stands out from the competition average in this sample."

**Step 8. `api/routers/teams.py`.** All endpoints accept `competition_id`, `season_id` (required), `last_n`, `venue`, `max_period` (default 4).

| Endpoint | Response |
|---|---|
| `GET /api/teams/{team_id}/profile` | `{"team":{"id","name"}, "sample":{"matches","minutes","match_ids","confidence","max_period"}, "baseline":{"valid","n_teams","reason"}, "metrics":[{"key","label","unit","higher_is","decimals","value","mean","sd","z","rank","of"}], "record":{"goals","goals_against"}}` |
| `GET /api/teams/{team_id}/findings` | `[Finding]` (section 5) |
| `GET /api/teams/{team_id}/players` | `{"attributes_note", "players":[...]}` |
| `GET /api/teams/{team_id}/charts/{name}` | chart payload; unknown name is 404 |
| `GET /api/teams/{team_id}/report` | report dict |
| `GET /api/matches/{match_id}/summary?max_period=` | both teams' metric rows for that one match plus `xg_timeline` (used by the match page and by halftime mode) |

`sample.confidence`: `high` for 8 or more matches, `medium` for 4 to 7, `low` for 3 or fewer.

**Step 9. Tests** (section 7), then `make test` and `make lint`.

---

## 5. Findings

```python
@dataclass
class Finding:
    id: str            # stable, e.g. "F01"
    category: str      # shape | build_up | pressing | territory | attack | defence | set_pieces | players
    severity: str      # "strong" (|z| >= 1.5) or "notable" (|z| >= 1.0); absolute rules state their own
    title: str         # <= 60 chars
    detail: str        # one sentence with the numbers
    implication: str   # one sentence telling the coach what to do
    metric_keys: list[str]
    evidence: dict     # {"chart": "<name>", "params": {...}, "tab": "<hub tab>"}
    confidence: str    # copied from sample.confidence
```

Rules. `z` means the baseline z-score of the named metric. A z-rule is **skipped entirely when the baseline is invalid** or the metric is null.

| ID | Category | Fires when | Title | Implication template | Evidence chart / tab |
|---|---|---|---|---|---|
| F01 | pressing | `z(ppda) <= -1` | Presses high | "Expect pressure on your build-up; have a longer outlet ready." | `pressure_grid` / pressing |
| F02 | pressing | `z(ppda) >= 1` | Sits off | "You will get time on the ball in your own half; the problem is breaking the block." | `pressure_grid` / pressing |
| F03 | pressing | `z(high_regains_p90) >= 1` | Wins the ball high | "Avoid risky passes across your own third." | `pressure_grid` / pressing |
| F04 | build_up | `goal_kick_long_pct >= 65` (absolute) | Goes long from goal kicks | "Win the first and second ball; a high press on goal kicks gains little." | `entries` / build-up |
| F05 | build_up | `goal_kick_long_pct <= 30` (absolute) | Builds short from goal kicks | "Their goal kicks are pressable: {100 - value:.0f}% go short." | `entries` / build-up |
| F06 | build_up | `z(forward_pass_pct) >= 1` | Plays direct | "Protect the space behind your back line." | `pass_network` / build-up |
| F07 | attack | `abs(entries_left_pct - entries_right_pct) >= 10` (absolute) | Attacks down the {left/right} | "Double up on your {right/left} side." (their left is your right) | `entries` / build-up |
| F08 | attack | `z(crosses_p90) >= 1` | Cross-heavy | "Defend the box: track runners and win first contact." | `shots` for / chances |
| F09 | attack | `z(npxg_p90) >= 1` | Creates good chances | "They average {value:.2f} npxG per 90 (rank {rank} of {of})." | `shots` for / chances |
| F10 | attack | `z(npxg_p90) <= -1` | Struggles to create | "Low chance creation; a compact block should hold." | `shots` for / chances |
| F11 | defence | `z(npxga_p90) >= 1` | Concedes good chances | "They allow {value:.2f} npxG per 90; commit numbers forward." | `shots` against / chances |
| F12 | defence | `z(npxga_p90) <= -1` | Hard to create against | "Chances will be scarce; set pieces and transitions matter more." | `shots` against / chances |
| F13 | set_pieces | `z(sp_xg_p90) >= 1` | Dangerous from set pieces | "Avoid cheap fouls and corners." | `shots` for (set-piece filter) / set pieces |
| F14 | set_pieces | `z(sp_xga_p90) >= 1` | Vulnerable at set pieces | "Prepare routines; they concede {value:.2f} set-piece xG per 90." | `shots` against / set pieces |
| F15 | territory | `z(field_tilt) >= 1` | Pins teams back | "Expect long spells without the ball; plan your outlets." | `entries` / overview |
| F16 | territory | `z(field_tilt) <= -1` | Cedes territory | "They defend deep and break; guard against the counter when you commit." | `entries` / overview |
| F17 | shape | exactly one distinct starting formation and `matches >= 3` | Settled in {formation} | "Started {formation} in all {n} matches." | `formations` / overview |
| F18 | shape | two or more distinct starting formations | Changes shape | "Used {k} starting formations in {n} matches: {list}." | `formations` / overview |
| F19 | players | one player has `>= 35%` of the team's (npxG + xA) in the sample and `mins >= 180` | Threat runs through {display_name} | "{share:.0f}% of their chance output involves {display_name}." | `shots` for / players |

F17, F18 and F19 are absolute and fire even when the baseline is invalid.

Sorting: `strong` before `notable`, then by `abs(z)` descending, then by ID. The engine never returns two findings that contradict each other (F01/F02, F04/F05, F09/F10, F11/F12, F15/F16 are mutually exclusive by construction; assert it in a test).

---

## 6. Edge cases found while exploring (a weaker model will miss these)

**A1. PPDA needs a coordinate flip, and getting it wrong still produces plausible numbers.** Because every team attacks toward x = 120, the *opponent's* build-up zone (their defensive 60%) is `x <= 72` in the opponent's rows, while the *pressing team's* defensive actions in that same physical zone are at `x >= 48` in their own rows (120 − 72 = 48). Filtering both sides with `x <= 72` gives values near 8 to 12 for everyone and looks fine. The correct query gives Austria 10.09 (most aggressive) to Slovenia 24.00 (least).

**A2. `play_pattern` describes the whole possession, not the shot.** At Euro 2024, of 1,316 shots, 243 are tagged `From Free Kick`, 231 `From Throw In` and 224 `From Corner`. Calling those "set-piece shots" makes more than half of all shots set pieces. Use the 15-second window in 3.3.

**A3. Per-90 must use real minutes.** Spain's seven matches lasted 715.1 minutes, England's 736.9 (two extra times). Dividing by `matches * 90` understates England's denominator by 17%.

**A4. Shootouts.** Already excluded by the prelude (`period < 5`). Do not query `events` directly from analytics code; always go through `ev`.

**A5. Penalties distort xG.** Each is worth about 0.78. All team attacking/defending metrics here are non-penalty (`sub_type <> 'Penalty'`). The goals columns still include penalty goals because they must match the scoreline.

**A6. Own goals.** `Own Goal For` carries the benefiting team's `team_id`. Goals = shot goals + `Own Goal For`. This totals 117 for Euro 2024, equal to the sum of all stored scores.

**A7. Tournament samples are tiny.** Teams have 3 to 7 matches. With 24 teams the baseline standard deviations are wide (PPDA sd 3.52, field tilt sd 14.78), so z-rules fire rarely, which is correct. Always return `confidence`; never hide it.

**A8. Single-team seasons invalidate the baseline.** In Bundesliga 2023/24 every other team's "profile" is two matches against Leverkusen. `Baseline.valid = false` there; return metrics without `z`/`rank`, and set `baseline.reason` to "This dataset covers one club's matches only, so there is no league average to compare against."

**A9. Minutes from lineup intervals are wrong.** The `positions[].from/to` data contains impossible intervals. Use 3.5.

**A10. Null denominators.** A first-half-only sample or a single match can have zero goal kicks. `nullif` makes the metric null; the engine skips null metrics; the API returns `null`, not 0 and not NaN (FastAPI cannot serialise NaN to valid JSON; convert any NaN to `None` before returning).

**A11. Halftime mode changes the clock.** With `max_period = 1`, `match_len` must come from period 1 only. The prelude already does this; do not "optimise" by caching `match_len` across different `max_period` values. The baseline for a halftime comparison must also be computed with `max_period = 1` (first halves have systematically different rates), which is why the cache key includes it.

**A12. `Dribbled Past` belongs to the defender's team**, so it counts as a (failed) defensive action for the pressing side. `Foul Won` belongs to the fouled team; do not count it as a defensive action.

**A13. Aerial duels are not all in `Duel` rows.** A lost aerial is `type='Duel', sub_type='Aerial Lost'` with no outcome; a won aerial is a flag `aerial_won` inside `extra` on the Pass, Clearance, Shot or Miscontrol that followed. That is why no aerial metric is in v1.

**A14. Pass network by player breaks across matches.** Line-ups change, so a multi-match network keyed by player is a hairball with 20 nodes. Key by position name.

**A15. `Tactical Shift` rows often repeat the same formation** (a substitution triggers one). In Portugal v Slovenia all five shifts kept the same formation. Only report a shift when the number changes.

**A16. "Their left is your right."** F07's implication must flip sides. Test both directions.

**A17. DuckDB keyword aliases.** `minutes`, `seconds`, `hours` cannot be bare column aliases. Use `AS mins`, `AS match_min`.

**A18. The focus team is part of its own baseline.** Acceptable with 20+ teams; state it in a code comment so nobody "fixes" it into a leave-one-out that changes every number.

---

## 7. Tests and acceptance criteria

### 7.1 `test_team_metrics.py` (marked `data`; tolerance ±0.02 unless stated)

Spain (772), Euro 2024, full sample:

| metric | expected |
|---|---|
| matches / mins | 7 / 715.1 (±0.2) |
| goals / goals_against | 15 / 4 |
| npxg_p90 | 1.33 |
| npxga_p90 | 0.71 |
| shots_p90 | 15.48 |
| pass_share | 58.15 |
| pass_completion | 87.86 |
| field_tilt | 67.50 |
| ppda | 11.04 |
| high_regains_p90 | 17.24 |
| pressures_p90 | 141.72 |
| goal_kick_long_pct | 47.06 |
| crosses_p90 | 10.82 |
| forward_pass_pct | 28.07 |
| entries left / centre / right | 46.47 / 19.50 / 34.02 |

England (768): matches 7, mins 736.9, goals 8, goals_against 6, npxg_p90 0.71, ppda 17.68, goal_kick_long_pct 71.15, entries_right_pct 48.12.

Competition checks: lowest PPDA is Austria at 10.09; highest is Slovenia at 24.00; baseline means are npxg_p90 0.95, ppda 15.75, field_tilt 47.58 (±0.05); sum of `goals` over all teams is 117; the set-piece query in 3.3 ranks Portugal first (27 shots, 2.54 xG), then Turkey (19, 2.05), then Spain (21, 1.99).

Scope checks: `last_n=3` for Spain returns exactly the three latest matches by date (final, semi-final, quarter-final); with `max_period=1` every match contributes between 45.0 and 50.9 minutes and Spain's total is 329.7 (±0.5).

### 7.2 `test_players.py` (marked `data`)

The four invariants from 3.5; top two competition xA are Lamine Yamal (2.15) and Cody Gakpo (1.76); every attribute is an integer from 1 to 20 or null; no player with under 180 competition minutes has attributes.

### 7.3 `test_findings.py` (offline, synthetic)

Build fake profiles and a fake baseline by hand. Assert: each rule fires at its threshold and not just below it; mutually exclusive pairs never co-fire; with `baseline.valid = false` only F04, F05, F07, F17, F18, F19 can fire; null metrics never fire a rule; F07 says "left" and "your right" when `entries_left_pct` leads, and the reverse.

### 7.4 Manual acceptance

1. `curl -s "localhost:8000/api/teams/772/profile?competition_id=55&season_id=282"` returns 19 or more metrics, each with `value`, `mean`, `z`, `rank`, and `"confidence": "medium"`.
2. `curl -s "localhost:8000/api/teams/768/findings?competition_id=55&season_id=282"` includes **F04** (England, 71% long goal kicks) and **F07** naming the **right** (48% of entries). Read the list: every finding's numbers appear in the profile.
3. `.../teams/772/findings...` includes **F07** naming the **left** (46% of entries) and **F18** "Changes shape" listing 4-2-3-1 (5 starts) and 4-3-3 (2 starts). England's list also has F18, with 4-2-3-1 (5) and 3-4-2-1 (2). Both must agree with `.../charts/formations`.
4. `.../teams/772/report...` has the four sections, and every line's `finding_ids` exist in the findings response.
5. `.../teams/772/profile?...&max_period=1` returns `sample.minutes` between 315 and 364.
6. `.../teams/99999/profile?...` is a 404 with a readable message.
7. Ingest `--competition 9 --season 281` (Bundesliga 2023/24, Leverkusen only), refresh, and request any team's profile there: `baseline.valid` is `false` with the reason text, and no z-based finding appears.
8. Profile endpoint responds in under 300 ms on the second call (baseline cached).
9. `make test` and `make lint` pass.
