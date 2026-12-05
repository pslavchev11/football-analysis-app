---
name: ScoutIQ
description: Dense dark workstation. Green-black ground, one volt accent, condensed display type, monospace numerals, sharp corners. The pitch is the chart.
colors:
  ground: "oklch(0.17 0.015 165)"
  panel: "oklch(0.21 0.017 165)"
  raised: "oklch(0.25 0.018 165)"
  line: "oklch(0.33 0.018 165)"
  line-strong: "oklch(0.54 0.018 165)"
  ink: "oklch(0.96 0.008 165)"
  ink-2: "oklch(0.80 0.012 165)"
  ink-3: "oklch(0.68 0.014 165)"
  accent: "oklch(0.88 0.19 125)"
  accent-ink: "oklch(0.20 0.04 125)"
  series-2: "oklch(0.76 0.14 55)"
  bad: "oklch(0.70 0.17 25)"
  warn: "oklch(0.83 0.14 85)"
  pitch: "oklch(0.27 0.035 155)"
  pitch-line: "oklch(0.55 0.03 155)"
typography:
  scale:
    "12": "0.75rem"
    "13": "0.8125rem"
    "14": "0.875rem"
    "16": "1rem"
    "20": "1.25rem"
    "28": "1.75rem"
    "40": "2.5rem"
  display:
    fontFamily: "Archivo Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 700
    lineHeight: 1.15
  body:
    fontFamily: "Archivo Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.43
  numeric:
    fontFamily: "JetBrains Mono Variable, ui-monospace, monospace"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.4
rounded:
  none: "0"
  sm: "2px"
  md: "4px"
spacing:
  unit: "4px"
---

# Design System: ScoutIQ

The tokens above are the source of truth and are implemented once, in
`frontend/src/styles/tokens.css`. Token names are final. Every primitive is on show at `/kit`
(`make web`, then <http://localhost:5173/kit>) with real Euro 2024 values.

## 1. Overview

ScoutIQ is a workstation for coaches and analysts who read it for hours, often in a dim room next
to video. It is dark, dense and quiet: a green-black ground, one loud accent, sharp corners, and
numbers typeset so they can be compared down a column. It takes patterns from Football Manager
(dense sortable tables, 1 to 20 attributes in colour bands, a persistent side rail, pros and cons
as scouting bullets) and from EA Sports FC (condensed display type, large numerals, one accent on a
dark ground). It takes no assets from either: no logos, card frames, fonts, crests or photographs.
The one signature move is that **the pitch is the chart**: a tactical claim that has a location is
drawn on a pitch, never as a bar chart about zones.

## 2. Colors

Surfaces step up in lightness from `ground` (the app background) through `panel` (rail, table
header) to `raised` (hover, selected, inputs); `line` is the 1px divider and `line-strong` the
border of inputs and quiet buttons, at 3:1 or better on all three surfaces so a control's edge is
visible without its label. Text is `ink`, `ink-2` (secondary) and `ink-3` (tertiary and
labels); every text colour passes WCAG AA on every surface, the lowest being `ink-3` on `raised` at
5.55:1. `accent` (volt) is the only accent, with `accent-ink` as the text on it. `series-2` is the
other team or the comparison series, `bad` is errors, red cards and weaknesses, and `warn` is
cautions, yellow cards and low confidence. `pitch` and `pitch-line` belong to the pitch alone.

**Accent budget.** Volt is for the focus state, the primary action, the scouted team's data
series, and the scouted team's advantage: elite attribute values (16 to 20), a metric that is
unusually good, a finding that is a strength. If more than about a tenth of a screen is volt,
something is wrong.

**Volt on data means good and unusual, never just unusual.** A metric at least one standard
deviation out on its good side is volt; on its bad side it is `bad`; on a metric with no good side
(PPDA, field tilt) it is bold `ink` and no colour. Which side is good comes from the metric's
`higher_is`, through `lib/metric.ts`. Ranks are worded with their direction ("3rd best of 24",
"3rd lowest of 24"), never shown as a bare "22 of 24": the API's rank 1 is the highest value, which
is the worst place to be for xG against.

The one derived colour is the `TeamBadge` ground, `oklch(0.42 0.07 H)` with the hue H taken from
the team id (`team_id * 47 mod 360`); it lives in the `team-hue` utility in `tokens.css`. Tailwind's
stock palette is removed from the theme, so a colour that is not a token does not compile.

**Print.** Dark grounds do not print. A `@media print` block at the end of `tokens.css` (the one
sanctioned place for extra literal colours) redefines the surface, line and ink tokens for paper:
ground, panel and raised `#ffffff`; line `#cccccc`, line-strong `#888888`; ink `#000000`, ink-2
`#333333`, ink-3 `#555555`. The rail, top bar, hub tabs and findings rail are `print:hidden`, so
the Report tab prints as black text on white with no navigation.

## 3. Typography

Two families. Archivo Variable is the interface and the display face; JetBrains Mono Variable is
for numbers. **Display** (the `display` utility: Archivo at 75% width, weight 700) is for team
names, page titles and big numerals only. **Body** is Archivo at 14px. **Numeric** (the `num`
utility: monospace, tabular figures) is for every number that can be compared with another number,
because Archivo's default figures are not tabular and misalign in a column. The ramp is 12, 13, 14,
16, 20, 28, 40 and nothing else. **12px is the floor**: density comes from row height and from
removing boxes, never from shrinking type. Uppercase is allowed only on table column headers and
tab labels, with tracking of at most 0.04em.

## 4. Layout and Density

The shell is a fixed frame: a 13rem rail on the left, a 3rem top bar, and a content area that is
the only thing that scrolls. It is full-width; there is no centred max-width container. Below the
one breakpoint, `desk` (1025px), the rail collapses to 3.5rem of icons and the data attribution
moves to the top bar. Table rows are 36px and headers 32px, with 12px of horizontal cell padding.
Panels are separated by 1px lines and spacing, not by cards: a bordered box never contains another
bordered box. Spacing is on a 4px unit. Motion is limited to hover, focus and active transitions of
about 150ms. Two things loop, both tied to state and both stopped under `prefers-reduced-motion`:
the live-match dot while a match is in play, and loading skeletons while data is on its way. A
table wider than its container scrolls sideways with its first column pinned and says so under the
table; it never clips silently.

## 5. Components

Shell (`frontend/src/components/shell`):

- `AppShell`: the grid frame; takes the rail, the top bar and the page.
- `NavRail`: wordmark, icon-and-label links (active is a filled `raised` background), attribution.
- `TopBar`: breadcrumb on the left, a slot on the right, 1px bottom line.
- `PageHeader`: the page `h1` in display type, with meta beside or under it and actions on the right.

Primitives (`frontend/src/components/ui`):

- `Tabs`: uppercase tab strip, arrow-key navigation, active tab marked by a 2px bottom line in accent. On a narrow screen the strip scrolls sideways rather than clipping a tab.
- `Segmented`: a small exclusive choice (`radiogroup`), such as All / Last 5 / Last 3; the chosen segment is inverted (`ink-2` ground).
- `Button`: `primary` (accent ground, one per screen) and `quiet` (1px border); 28px and 32px high.
- `Tag`: an inline 12px label with a 1px border; tones neutral, strong, accent, warn, bad.
- `TeamBadge`: a two-to-three-letter monogram on a hue from the team id; stands in for a crest.
- `Stat` / `StatRow`: a big numeral with its label below, in rows split by vertical rules.
- `MetricRow`: label, value, a 120px track (tick at the competition mean, marker at the value, a caret when the value is past the end), and the rank in words. From one standard deviation out the value is volt, `bad` or bold by direction. Without a baseline it shows the value alone.
- `AttributeCell`: a derived 1 to 20 value in four bands (dim, grey, white, volt); an en dash under 180 minutes.
- `DataTable`: a dense client-sorted table; sortable headers are buttons, clickable rows open on Enter, nulls sort last both ways. Abbreviated headers carry their full name, and with `showKey` a column key under the table spells every one out (the competition and players tables use it); the first column can be pinned; columns out of view are announced under the table. With `renderExpanded` a clicked row opens its detail under it (`aria-expanded`), pinned to the left edge while the table scrolls sideways; the match page's player card uses it.
- `FindingRow`: in briefing order: the kind as an icon and a word (Strength in volt, Weakness in `bad`, Tendency), the title, the implication, then the numbers; a "Clear" or "Notable" tag, confidence with the sample size (always shown, `warn` when low), stable ID; a button when it leads to evidence. Full width in the main column (tags under the text), compact in the rail.
- `ComparisonBar`: two sides of one metric as shares of a 4px track, the first side in volt from the left and the other in `series-2`; it says which number is larger, never which is better, so the numbers stay at both ends. Used in the match page's team comparison.
- `ComparisonTable`: two teams side by side, one metric per row: both numbers at the ends, the label and unit with a `ComparisonBar` between them. A metric neither side has a value for is left out, never shown as zero.
- `EmptyState`, `ErrorState`, `Skeleton` / `SkeletonRows`: one line and one action; the message and Retry; placeholders at real row height, no spinners.
- `LiveDot`: an 8px dot that pulses only while a match is live, always with a text label.
- `Field`, `Select`, `TextInput`: a form control with its label always visible above it; 32px high,
  `raised` ground, `line-strong` border. Numbers and dates are set in the numeric face.

Opponent hub (`frontend/src/components/hub`):

- `SampleControl`: the top bar's two radio groups, each with its label visible ("Sample", "Venue").
- `FindingsRail`: the findings the page does not already list, headed "Other findings" with a count, so no finding is on screen twice. Overview has no rail: it groups every finding under the report's three headings (How they play, Where they hurt you, Where to hurt them), each with a count, and an empty group says so.

Match page (`frontend/src/components/match`, panels in `pages/match`): `/match/:id/:tab?` with Overview, Pressing, Chances and Players; every panel has its own skeleton, error and empty state.

- `PlayerCard`: one player's match under their table row, on `panel` with no border: the numbers in four groups (Shooting, Creating, On the ball, Defending) and their shots on a half pitch when they had any.

Match centre (`frontend/src/components/live`):

- `ProviderStrip` (below the fixtures: it is diagnostics, not content): one item per data source: name, state as a tag (Live, Ready, On demand, Delayed, Key needed, Off), request budget used, a one-line note.
- `FixtureList`: the day's fixtures under a `panel` heading per competition; kick-off on the user's clock, home right-aligned to the score, state at the row's end. A row is a link.
- `MatchStatus`: `LiveDot` with the state in words. It pulses only for a real match in play on a source that is neither delayed nor stale; a replay in play reads "Replay 67'" and does not pulse.
- `IncidentTimeline`: goals, cards and substitutions in match order (newest first while in play), home left of the minute and away right; each says what it is in words, with an icon.
- `HalftimeInsight`: up to three statements for one team, each with this half's number and the usual one; says so when there are too few earlier matches.
- `ReplayLauncher`: competition, match, speed, start minute and the screen's one primary button.

Model wording (`frontend/src/components/llm`), all optional and all quiet: the model's text is set
exactly like the rest of the report, with no cursor, glow, gradient or sparkle to mark it.

- `ModelStatus`: whether the language model can be used, as a tag and one sentence: "Model ready" with the file name, "Model loading", or "Model off" with how to start it. A hosted model wears a `warn` "Not local" tag.
- `CitationChips`: what a report line rests on. A finding ID is a small bordered button that opens the evidence, as the rail does; a playbook ID carries a book icon and opens the note. The two never look the same, because one is data and the other is advice.
- `PlaybookNote`: a note opened under the line that cites it, on `panel` with no border: a "Playbook" tag, the title, the advice at a readable measure, and its "general coaching guidance" sentence set apart in `ink-3`.
- `LineFeedback`: two 24px icon buttons per model-written line with `aria-pressed`; a thumbs-down opens one optional field for what was wrong. Hidden in print.
- `Segmented` options can be disabled; the reason is always written beside the control.

## 6. The Pitch

`Pitch` and its layers (`frontend/src/components/pitch`) draw in StatsBomb units: x 0 to 120 along
the length, y 0 to 80 across, and the team always attacks toward x = 120. These are data units,
not metres: the penalty area is 18 deep and 44 wide. There are exactly two orientations.
**Horizontal** (the default) attacks left to right with the attacking team's left wing at the
**top**. **Vertical** attacks bottom to top with the left wing on the **left**. `half="attacking"`
crops to x 60 to 120. Every pitch shows an "Attack" arrow, and all mapping goes through
`lib/pitch.ts` (`toSvg`, `rectToSvg`, `binIndex`), which is unit-tested against a lopsided sample
because a flipped axis is invisible on symmetric data. The layers are `ShotLayer` (size is xG,
goals filled, others rings, penalties off by default; with `colorBy="outcome"` a goal is the one
filled volt mark, a save a white ring, a miss a grey ring and a block a dashed grey ring, keyed by
`ShotLegend`), `HeatGridLayer` (accent opacity carries the value), `ThirdsLayer` (the three thirds
along the length with share and count, the busiest in accent), `NetworkLayer` (positions as nodes,
passes as line width) and `ZoneLayer` (the three lanes
of the final third, the largest in accent). Lines keep a 1px stroke at any size and labels stay at
12 to 13px on screen.

## 7. Do and Do Not

- **Do** use Archivo Variable and JetBrains Mono Variable. **Do not** use Geist, Inter, Roboto, Space Grotesk, Plus Jakarta Sans, Fraunces or any serif.
- **Do** animate hover, focus and active states, pulse the live-match dot, and pulse loading skeletons. **Do not** add looping, decorative or entrance motion anywhere else.
- **Do** use one accent, volt, on the green-black ground. **Do not** use purple, cyan, gradients or coloured glows.
- **Do** put a stat's label below or beside its value, in normal case, in a non-heading element. **Do not** stack a small tracked uppercase label above a number or heading.
- **Do** get density from 32 to 36px rows and from removing boxes. **Do not** set text under 12px or leave less than 8px between text and a visible edge.
- **Do** show severity and state as a text label with an icon. **Do not** use a thick single-side border as a marker, including on the active nav item.
- **Do** let the shell fill the window. **Do not** wrap pages in a centred max-width container or build full-height heroes.
- **Do** keep uppercase to table headers and tab labels at 0.04em tracking or less. **Do not** set sentences or long runs in capitals.
- **Do** separate panels with 1px lines and space. **Do not** nest a bordered box inside a bordered box.
- **Do** style components with the theme utilities only. **Do not** write a hex value, `oklch()` or a pixel font size in a component; the only literals are SVG geometry in `components/pitch`.
- **Do** print the number wherever colour ranks it. **Do not** let colour be the only carrier of meaning.
- **Do** keep volt on data for what is good and unusual for the scouted team, and word every rank with its direction. **Do not** colour a value volt only because it is far from the mean, or show a bare rank.
- **Do** draw anything with a location on a pitch in the fixed orientation. **Do not** chart zones as bars.
