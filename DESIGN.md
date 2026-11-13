---
name: ScoutIQ
description: Dense dark workstation. Green-black ground, one volt accent, condensed display type, monospace numerals, sharp corners. The pitch is the chart.
colors:
  ground: "oklch(0.17 0.015 165)"
  panel: "oklch(0.21 0.017 165)"
  raised: "oklch(0.25 0.018 165)"
  line: "oklch(0.33 0.018 165)"
  line-strong: "oklch(0.45 0.018 165)"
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
border of inputs and quiet buttons. Text is `ink`, `ink-2` (secondary) and `ink-3` (tertiary and
labels); every text colour passes WCAG AA on every surface, the lowest being `ink-3` on `raised` at
5.55:1. `accent` (volt) is the only accent, with `accent-ink` as the text on it. `series-2` is the
other team or the comparison series, `bad` is errors, red cards and weaknesses, and `warn` is
cautions, yellow cards and low confidence. `pitch` and `pitch-line` belong to the pitch alone.

**Accent budget.** Volt is for the focus and selected state, the primary action, the scouted
team's data series, and elite attribute values (16 to 20). If more than about a tenth of a screen
is volt, something is wrong.

The one derived colour is the `TeamBadge` ground, `oklch(0.42 0.07 H)` with the hue H taken from
the team id (`team_id * 47 mod 360`); it lives in the `team-hue` utility in `tokens.css`. Tailwind's
stock palette is removed from the theme, so a colour that is not a token does not compile.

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
about 150ms; the single looping animation is the live-match dot, and it stops under
`prefers-reduced-motion`.

## 5. Components

Shell (`frontend/src/components/shell`):

- `AppShell`: the grid frame; takes the rail, the top bar and the page.
- `NavRail`: wordmark, icon-and-label links (active is a filled `raised` background), attribution.
- `TopBar`: breadcrumb on the left, a slot on the right, 1px bottom line.
- `PageHeader`: the page `h1` in display type, with meta beside or under it and actions on the right.

Primitives (`frontend/src/components/ui`):

- `Tabs`: uppercase tab strip, arrow-key navigation, active tab marked by a 2px bottom line in accent.
- `Segmented`: a small exclusive choice (`radiogroup`), such as All / Last 5 / Last 3.
- `Button`: `primary` (accent ground, one per screen) and `quiet` (1px border); 28px and 32px high.
- `Tag`: an inline 12px label with a 1px border; tones neutral, accent, warn, bad.
- `TeamBadge`: a two-to-three-letter monogram on a hue from the team id; stands in for a crest.
- `Stat` / `StatRow`: a big numeral with its label below, in rows split by vertical rules.
- `MetricRow`: label, value, a 120px track (tick at the competition mean, marker at the value, volt from one standard deviation out), and rank. Without a baseline it shows the value alone.
- `AttributeCell`: a derived 1 to 20 value in four bands (dim, grey, white, volt); an en dash under 180 minutes.
- `DataTable`: a dense client-sorted table; sortable headers are buttons, clickable rows open on Enter, nulls sort last both ways.
- `FindingRow`: icon for the kind, title, detail, severity tag, low-confidence tag, stable ID; a button when it leads to evidence.
- `EmptyState`, `ErrorState`, `Skeleton` / `SkeletonRows`: one line and one action; the message and Retry; placeholders at real row height, no spinners.
- `LiveDot`: an 8px dot that pulses only while a match is live, always with a text label.

## 6. The Pitch

`Pitch` and its layers (`frontend/src/components/pitch`) draw in StatsBomb units: x 0 to 120 along
the length, y 0 to 80 across, and the team always attacks toward x = 120. These are data units,
not metres: the penalty area is 18 deep and 44 wide. There are exactly two orientations.
**Horizontal** (the default) attacks left to right with the attacking team's left wing at the
**top**. **Vertical** attacks bottom to top with the left wing on the **left**. `half="attacking"`
crops to x 60 to 120. Every pitch shows an "Attack" arrow, and all mapping goes through
`lib/pitch.ts` (`toSvg`, `rectToSvg`, `binIndex`), which is unit-tested against a lopsided sample
because a flipped axis is invisible on symmetric data. The layers are `ShotLayer` (size is xG,
goals filled, others rings, penalties off by default), `HeatGridLayer` (accent opacity carries the
value), `NetworkLayer` (positions as nodes, passes as line width) and `ZoneLayer` (the three lanes
of the final third, the largest in accent). Lines keep a 1px stroke at any size and labels stay at
12 to 13px on screen.

## 7. Do and Do Not

- **Do** use Archivo Variable and JetBrains Mono Variable. **Do not** use Geist, Inter, Roboto, Space Grotesk, Plus Jakarta Sans, Fraunces or any serif.
- **Do** animate hover, focus and active states, and pulse the live-match dot. **Do not** add looping, decorative or entrance motion anywhere else.
- **Do** use one accent, volt, on the green-black ground. **Do not** use purple, cyan, gradients or coloured glows.
- **Do** put a stat's label below or beside its value, in normal case, in a non-heading element. **Do not** stack a small tracked uppercase label above a number or heading.
- **Do** get density from 32 to 36px rows and from removing boxes. **Do not** set text under 12px or leave less than 8px between text and a visible edge.
- **Do** show severity and state as a text label with an icon. **Do not** use a thick single-side border as a marker, including on the active nav item.
- **Do** let the shell fill the window. **Do not** wrap pages in a centred max-width container or build full-height heroes.
- **Do** keep uppercase to table headers and tab labels at 0.04em tracking or less. **Do not** set sentences or long runs in capitals.
- **Do** separate panels with 1px lines and space. **Do not** nest a bordered box inside a bordered box.
- **Do** style components with the theme utilities only. **Do not** write a hex value, `oklch()` or a pixel font size in a component; the only literals are SVG geometry in `components/pitch`.
- **Do** print the number wherever colour ranks it. **Do not** let colour be the only carrier of meaning.
- **Do** draw anything with a location on a pitch in the fixed orientation. **Do not** chart zones as bars.
