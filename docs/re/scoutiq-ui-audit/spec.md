# Spec: easier orientation for ScoutIQ, from the UI audit

Source: `docs/re/scoutiq-ui-audit/findings.md` (our own app; no third-party code involved).
Reference points are patterns, not assets: Football Manager's scout report (strengths and weaknesses
grouped as scouting bullets, every abbreviation spelled out) and the head-to-head match stats of
football video games (two numbers with one split bar between them). DESIGN.md still governs.

## Goal

A coach opening a team reads each finding once, grouped the way they would brief it, and can read
every table, control and comparison without hovering for a tooltip.

## Behavior requirements

| ID | Requirement | Basis | Validation |
|----|-------------|-------|------------|
| R1 | No finding appears twice on one screen. Category tabs list their own findings at the top; the rail lists only the rest, headed "Other findings" with a count. | #10 | unit test `railFindings`/`tabFindings` |
| R2 | Overview has no rail. It lists every finding once, grouped in the report's order (How they play, Where they hurt you, Where to hurt them), each group with a count, and an empty group says so. | #10 | unit test `groupBySection`; screenshot |
| R3 | Findings in the main column use the full-width row: title, then implication, detail and tags stacked, so text uses the width. | #10 | screenshot, design-check |
| R4 | The sample controls in the top bar carry visible labels ("Sample", "Venue"); "Listed first/second" explains itself on hover. | orientation | screenshot |
| R5 | Tables with abbreviated headers print a column key under the table (competition table, players). PPDA and field tilt are explained in words. | orientation | screenshot; `/kit` |
| R6 | The match comparison drops the two mirrored "against" rows and shows a split bar per metric; the bar shows which number is larger, never which is better. | #9 | screenshot; `/kit` |
| R7 | Dead code is removed (`TabSection`). | #11 | build, lint |

## Our design

- **Frontend:** `pages/hub/tabs.ts` (`tabFindings`, `railFindings`, `groupBySection`), `pages/hub/shared.tsx`
  (`TabFindings`, new `ScoutingSummary`), `pages/hub/Hub.tsx`, `components/hub/FindingsRail.tsx`,
  `components/hub/SampleControl.tsx`, `components/ui/DataTable.tsx` (`showKey`),
  `components/ui/FindingRow.tsx`, new `components/ui/ComparisonBar.tsx`, `pages/Match.tsx`, `pages/Kit.tsx`.
- **Boundary / Backend / Data:** unchanged. `/competitions/{cid}/{sid}/teams` stays (documented, tested).
- **Deliberate differences from the references:** no overall rating, no player cards, no club crests or
  photos (PRODUCT.md); bars are thin tracks on the existing tokens, not a game's styling.

## Risks

- R6 — a split bar on a "lower is better" or neutral metric (PPDA) can be read as dominance. Mitigated:
  the numbers stay on both ends and the bar is documented as magnitude only.

## Test plan

- [x] `tabs.test.ts`: no finding is in both the tab and the rail on any tab; rail keeps API order;
  sections keep the report's order and keep empty groups.
- [x] `npm run build`, `npm test`, `npm run lint`, `make test`, `make lint`, `make design-check`.

## Built

Shipped as specified (R1–R7). The scan of unused API operations led to no backend removal (see #7, #8).
