# Findings: what the shipped ScoutIQ frontend uses and shows

- **Target:** ScoutIQ frontend production build — `frontend/dist` (Vite build of this branch's parent, `2aab6ed`)
- **Question:** Which API operations does the shipped UI actually call, what does it leak, and where
  does it show the same information twice or show fields nobody needs?
- **Authorization:** our own product.
- **REA version:** 7.0.0 (CLI, global install) · **Provider:** javascript, HAR adapter, OpenAPI contract
- **Evidence:** kept locally in `.rea/self-audit/` and `.rea/release-gate/` (git-ignored, per the kit's rules).
  A HAR of a full click-through (every hub tab, a match page, the match centre) was recorded with
  Playwright against `make api` + `make web` on Euro 2024.

## Answer

The build leaks nothing REA can see. Of the 21 API operations the backend declares, 14 were called
in a full click-through; the other 7 are the empty-data refresh button, the match-centre replay and
stream (not exercised in this capture) and one catalogue endpoint no screen calls. REA's static pass
recovered the route table but not the API calls, because the client builds its URLs at runtime, so
the traffic capture is the evidence for what is used. The redundancy is in the UI itself: every hub
tab put each of its findings on screen twice, Overview listed all findings twice, and the match
comparison showed two rows that are the other team's numbers mirrored.

## Ledger

| # | Claim | Type | Evidence ID | Confidence | Search boundary |
|---|-------|------|-------------|------------|-----------------|
| 1 | No release exposure at or above `high`; no debug companions, no extractable payload | observed | `ev_3ebb79be…35f2` | high | `audit-release-exposure` on `frontend/dist` |
| 2 | Source-map and credential-marker checks are `unknown`, not clean (no `.map` files shipped; Vite's default) | observed | `ev_3ebb79be…35f2` | medium | same |
| 3 | The bundle declares 8 client routes: `/`, `/c/:cid/:sid`, `…/team/:teamId/:tab?`, `/match/:matchId`, `/live`, `/live/:provider/:matchId`, `*` (and `/kit` in dev only) | observed | `ev_ae663dc3…3d11` (route inventory) | high | static, one JS asset, 285 modules |
| 4 | Static request extraction found **0** API endpoints: URLs are template strings joined at runtime | observed | `ev_ae663dc3…3d11` (request family: 0 relations) | high | static only; absence of static facts is not absence of calls |
| 5 | The backend declares 21 operations | observed | `ev_3bad657a…795a` | high | `inspect-api-contract` on `/openapi.json` |
| 6 | 14 of the 21 were called in the click-through (92 HAR records) | observed | `ev_721f0b89…7b79` | high | one session; the live replay was not started |
| 7 | `GET /api/competitions/{cid}/{sid}/teams` has no caller in the UI; backend tests use it | observed (capture) + source grep | `ev_721f0b89…7b79` | high | kept: documented API, used by tests |
| 8 | `POST /admin/refresh`, `/live/matches/{p}/{id}`, `/live/stream/…`, `/live/replay*` were not called in this session but have callers in `api/queries.ts` / `api/live.ts` | inferred | `ev_721f0b89…7b79` + source | high | not removed |
| 9 | The match comparison's `npxga_p90` and `sp_xga_p90` rows equal the other team's `npxg_p90` and `sp_xg_p90` exactly | observed (API response) | — (HAR body of `/api/matches/3943043/summary`) | high | one match checked; true by definition |
| 10 | Overview showed up to 5 findings at its top and every finding again in the rail; each category tab showed its findings at its top and again in the rail | observed (screenshots) | — | high | all eight hub tabs |
| 11 | `TabSection` in `pages/hub/shared.tsx` is exported and never used | observed (source) | — | high | `frontend/src` |

## Unknowns and next probes

- [ ] Static endpoint map: REA cannot resolve `apiGet(\`/teams/${id}/…\`)`. → Re-run
  `analyze-javascript-application` with a higher `semantic_precision.alias_selections`, or keep the
  HAR comparison as the check.
- [ ] Live/replay coverage: start a replay in the capture to confirm the 5 live operations are used.

## Status per question

- What the UI calls: answered (for everything outside the live replay).
- What it leaks: answered (nothing at `high`; two checks `unknown`).
- What is shown twice or not needed: answered (#9 to #11).
