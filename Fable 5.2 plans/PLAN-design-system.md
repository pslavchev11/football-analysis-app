# PLAN-design-system

**Rank: 3 of 5.** Every screen built later inherits this. Done badly, each later plan re-invents colours, tables and pitches; done well, the other UI plans are assembly.
**Depends on:** the repo scaffold from PLAN-data-foundation step 1 (the backend does not need to be finished). **Unblocks:** PLAN-opponent-hub, PLAN-live-match-centre.
**Can run in parallel with:** PLAN-analytics-findings.
**Size:** about 2 working days.

Both design tools were cloned and exercised on 2026-11-13. The install commands, file paths and tool behaviours below are observed, not assumed.

---

## 0. Shared ground truth (identical in all five plans)

**Product.** ScoutIQ is a local-first opponent-analysis workstation for football coaches and analysts. Three jobs: (1) profile an opponent from event data, (2) show the evidence behind every claim, (3) follow a match day. It runs entirely on localhost. There is no LLM in these five plans.

**Repo layout:** `backend/` (Python, FastAPI, DuckDB), `frontend/` (this plan), `data/` (gitignored), root files `README.md Makefile CLAUDE.md PRODUCT.md DESIGN.md`.

**Frontend stack (verified on npm 2026-11-13):** Vite 8.3, React 19.3, TypeScript 7.0, Tailwind CSS 4.3 via `@tailwindcss/vite`, react-router 8.5, @tanstack/react-query 5.107, @phosphor-icons/react 2.1, d3-scale 4.0, vitest 5.1. Node 22+. Several of these majors are newer than most training data; read current docs, do not downgrade.

**Conventions.** API prefix `/api` on `127.0.0.1:8000`; dev server on `5173` with a Vite proxy. StatsBomb pitch: x 0 to 120, y 0 to 80, every team attacks toward x = 120, y = 0 is the attacking team's left touchline.

---

## 1. Goal

A `frontend/` app with:

1. **Taste Skill** and **Impeccable** installed in the repo and wired so that every later UI task uses them the same way;
2. `PRODUCT.md` and `DESIGN.md` at the repo root, which is what Impeccable reads;
3. design tokens, an app shell, and about 14 primitives including the **Pitch** component;
4. a `/kit` route that renders every primitive with realistic football data, and passes Impeccable's detector with zero findings.

The look takes its cues from Football Manager (dense sortable tables, 1 to 20 attributes with colour bands, a persistent side rail, pros/cons scouting bullets) and EA Sports FC (condensed display type, large rating numerals, six-stat player cards, one loud accent on a dark ground). It borrows **patterns**, not assets.

Out of scope: real screens with API data (PLAN-opponent-hub), light theme, mobile layouts below 1024 px (the shell must not break, but it is a desktop tool).

---

## 2. What the two tools are, and the decisions already made

### 2.1 Taste Skill: use the classic v1, not the current release

| Fact (observed) | Consequence |
|---|---|
| The current `Leonxlnx/taste-skill` (`design-taste-frontend`, v2.5.1) describes itself as building "professional company websites". Its house rules include "one section per screen", hero entrances, photographs and shader effects. | It is the wrong tool for a dense application UI. |
| v2.5.1 registers a **Stop hook** (`scripts/gate.mjs`) that holds the agent's finish until its website checker passes, once a "deal" has been armed in the project. | If installed and triggered here, it will block completion on rules this app must break. **Do not install `design-taste-frontend` in this repo.** |
| `design-taste-frontend-v2-experimental` opens with: "Landing pages, portfolios, and redesigns. Not dashboards, not data tables, not multi-step product UI." | Also excluded. |
| `design-taste-frontend-v1` (now in `Leonxlnx/taste-skill-classics`) is the only family member with explicit application rules: a `VISUAL_DENSITY` dial whose 8 to 10 range is "Cockpit Mode" (tiny paddings, 1 px lines instead of cards, monospace for all numbers), a "Dashboard hardening" rule banning generic cards at high density, and a ban on serif fonts in software UI. | **This is the one to use.** |
| v1's frontmatter has `disable-model-invocation: true`. | It never loads by itself. It must be invoked by name every session. |

### 2.2 Impeccable

- Version 4.8.2. Provides `/impeccable <command>` (24 commands), a deterministic detector with 62 rules (`npx impeccable detect`), and an optional per-edit design hook.
- It reads `PRODUCT.md` and `DESIGN.md` from the repo root. Its skill distinguishes surface **modes**; an application screen is **Operate** mode, where "ambition shows as precision and restraint" and the visual world may contribute only "type, palette, density, and one signature move", never the layout or navigation model.
- `/impeccable init` writes `PRODUCT.md` by **interviewing the user** and waits for answers. This plan supplies `PRODUCT.md` in full so no interview is needed.

### 2.3 Division of labour

| When | Tool | How |
|---|---|---|
| Before writing any UI code in a session | Taste Skill v1 | invoke by name with the dial line in 2.4 |
| While editing | Impeccable hook | automatic, if installed |
| After finishing a component or screen | Impeccable | `/impeccable critique <target>`, then fix P0/P1 |
| Before calling a UI task done | Impeccable detector | `npx impeccable detect` on source **and** on the running URL, exit code 0 |
| Final pass on a screen | Impeccable | `/impeccable polish <target>` and `/impeccable harden <target>` |

If the executor is not Claude Code and has no slash commands: open `.claude/skills/design-taste-frontend-v1/SKILL.md` and `.claude/skills/impeccable/SKILL.md` (plus the `reference/<command>.md` it points to) and follow them as written instructions. The detector CLI works in any environment.

### 2.4 The invocation line (copy into `CLAUDE.md`, use at the start of every UI session)

```
/design-taste-frontend-v1
Dials for this project: DESIGN_VARIANCE 3, MOTION_INTENSITY 3, VISUAL_DENSITY 8.
Project overrides (these win over the skill's defaults): stack is Vite + React SPA, not Next.js/RSC;
fonts are Archivo Variable and JetBrains Mono Variable; the app shell is full-width (no max-w container);
skill sections 4, 8 and 9 (magnetic physics, creative arsenal, motion-engine bento) do not apply;
all colours, sizes and radii come from frontend/src/styles/tokens.css and DESIGN.md.
```

### 2.5 Conflicts between the tools, resolved

Precedence: `DESIGN.md` and this plan, then Impeccable's detector, then Taste Skill defaults.

| # | Conflict (observed in the skill text or rule list) | Resolution |
|---|---|---|
| C1 | Taste v1 says to use Geist, Outfit, Cabinet Grotesk or Satoshi. Impeccable's `overused-font` rule flags **Geist** (also Inter, Roboto, Fraunces, Plus Jakarta Sans, Space Grotesk). | Archivo Variable (UI and display) plus JetBrains Mono Variable (numbers). Neither tool flags them; JetBrains Mono is on Taste's own approved pairing list. |
| C2 | Taste v1 section 9 says dashboard cards "must" have an infinitely looping active state. Impeccable flags `pulsing-dot` and `marquee`, and Operate mode forbids decoration that obscures the task. | `MOTION_INTENSITY 3`: hover, focus and active transitions only. Section 9 is disabled. The single allowed pulse is the live-match indicator, because it is tied to changing data. |
| C3 | Football Manager's signature colour is purple; EA FC's is neon on black. Impeccable's `ai-color-palette` flags purple/violet gradients and cyan on dark, and `dark-glow` flags coloured glows on dark. Taste v1 bans "AI purple/blue" and allows one accent under 80% saturation. | No purple, no cyan, no glows, no gradients. One accent (volt lime) on a green-black ground. |
| C4 | FM and FC both put tiny uppercase labels above big numbers. Impeccable's `kicker-above-heading` bans a small tracked uppercase label as its own block directly above a heading. | Stat labels are normal-case, sit **below or beside** the value, and neither part is a heading element. See `Stat` in section 5. |
| C5 | FM renders a lot of text at 10 to 11 px. Impeccable's `tiny-text` flags body text under 12 px; `cramped-padding` wants at least 8 px between text and a visible edge. | 12 px is the floor. Table cells have at least 8 px horizontal padding (use 12). Density comes from row height (32 to 36 px) and removing boxes, not from shrinking type. |
| C6 | The obvious way to show finding severity is a coloured left border on a card. Impeccable's `side-tab` rule calls this "the most recognizable tell of AI-generated UIs". | Severity is a text label plus a Phosphor icon in the row. No thick single-side borders anywhere, including the active nav item (use a filled background). |
| C7 | Taste v1 wants `max-w-[1400px] mx-auto` page containment and `min-h-[100dvh]` heroes. | Not applicable to an app shell; overridden in 2.4. |
| C8 | Impeccable `letter-spacing` rule flags tracking above 0.05em on body text; `all-caps-body` flags uppercase runs of 80+ characters. | Uppercase is allowed only on table column headers and tab labels, tracking at most 0.04em. |
| C9 | Impeccable `nested-cards`; Taste "no generic cards at density > 7". | They agree. Panels are separated by 1 px lines and spacing. A bordered box may not contain another bordered box. |
| C10 | Impeccable design-drift rules flag any literal colour, font, radius or font-size not declared in `DESIGN.md`. | Components use Tailwind theme utilities only. No hex, `oklch()` or `px` font sizes in component files. The one exception is SVG geometry in the pitch. |

---

## 3. Files to touch

| File | New/edit | Purpose |
|---|---|---|
| `PRODUCT.md` | new | section 6.1, verbatim |
| `DESIGN.md` | new | section 6.2 |
| `CLAUDE.md` | edit | add the invocation line (2.4) and the "definition of done for UI" (step 9) |
| `.claude/skills/design-taste-frontend-v1/**` | generated | by the installer; commit it |
| `.claude/skills/impeccable/**`, `.impeccable/config.json` | generated | by the installer; commit them |
| `skills-lock.json` | generated | commit it |
| `.gitignore` | edit | add the Impeccable ignore block from its README, plus `frontend/node_modules`, `frontend/dist` |
| `Makefile` | edit | add `web` (`cd frontend && npm run dev`), `web-build`, `design-check` |
| `frontend/package.json`, `vite.config.ts`, `tsconfig*.json`, `index.html` | generated then edited | scaffold |
| `frontend/src/styles/tokens.css` | new | section 4 |
| `frontend/src/main.tsx`, `frontend/src/router.tsx` | new | app entry, routes `/` (placeholder) and `/kit` |
| `frontend/src/lib/pitch.ts` | new | coordinate helpers |
| `frontend/src/lib/format.ts` | new | number, formation and name formatting |
| `frontend/src/components/shell/{AppShell,NavRail,TopBar,PageHeader}.tsx` | new | shell |
| `frontend/src/components/ui/{Tabs,Segmented,Button,Tag,TeamBadge,Stat,MetricRow,AttributeCell,DataTable,FindingRow,EmptyState,ErrorState,Skeleton,LiveDot}.tsx` | new | primitives |
| `frontend/src/components/pitch/{Pitch,ShotLayer,HeatGridLayer,NetworkLayer,ZoneLayer}.tsx` | new | pitch |
| `frontend/src/pages/Kit.tsx` | new | kitchen sink |
| `frontend/src/fixtures/kit.ts` | new | realistic sample data (section 7) |
| `frontend/src/lib/pitch.test.ts`, `frontend/src/lib/format.test.ts` | new | unit tests |

---

## 4. Tokens (`frontend/src/styles/tokens.css`)

Contrast ratios were computed for every text colour on every surface; all are above WCAG AA (lowest is `ink-3` on `raised` at 5.55:1 and `bad` on `raised` at 5.52:1).

```css
@import "tailwindcss";
@import "@fontsource-variable/archivo/wdth.css";
@import "@fontsource-variable/jetbrains-mono";

@theme {
  --font-sans: "Archivo Variable", ui-sans-serif, system-ui, sans-serif;
  --font-mono: "JetBrains Mono Variable", ui-monospace, "SF Mono", monospace;

  /* surfaces: green-black, the pitch at night */
  --color-ground: oklch(0.17 0.015 165);       /* #09120e  app background */
  --color-panel: oklch(0.21 0.017 165);        /* #111b16  rail, table header */
  --color-raised: oklch(0.25 0.018 165);       /* #1a241f  hover, selected row, inputs */
  --color-line: oklch(0.33 0.018 165);         /* #2d3833  1px dividers */
  --color-line-strong: oklch(0.45 0.018 165);  /* #4c5953  input borders, focus-adjacent */

  /* text */
  --color-ink: oklch(0.96 0.008 165);          /* #edf4f0 */
  --color-ink-2: oklch(0.80 0.012 165);        /* #b7c0bc  secondary */
  --color-ink-3: oklch(0.68 0.014 165);        /* #919b96  tertiary, labels */

  /* the one accent, and its text colour */
  --color-accent: oklch(0.88 0.19 125);        /* #bbec4c  volt */
  --color-accent-ink: oklch(0.20 0.04 125);    /* #121904 */

  /* data and state */
  --color-series-2: oklch(0.76 0.14 55);       /* #f49752  the other team / comparison */
  --color-bad: oklch(0.70 0.17 25);            /* #f66d67  errors, red cards, weaknesses */
  --color-warn: oklch(0.83 0.14 85);           /* #f1bf4e  cautions, yellow cards, low confidence */

  /* pitch */
  --color-pitch: oklch(0.27 0.035 155);        /* #182c1f */
  --color-pitch-line: oklch(0.55 0.03 155);    /* #64776a */

  /* type ramp: 12 13 14 16 20 28 40 */
  --text-xs: 0.75rem;      --text-xs--line-height: 1rem;
  --text-sm: 0.8125rem;    --text-sm--line-height: 1.125rem;
  --text-base: 0.875rem;   --text-base--line-height: 1.25rem;
  --text-lg: 1rem;         --text-lg--line-height: 1.5rem;
  --text-xl: 1.25rem;      --text-xl--line-height: 1.5rem;
  --text-2xl: 1.75rem;     --text-2xl--line-height: 2rem;
  --text-3xl: 2.5rem;      --text-3xl--line-height: 2.5rem;

  /* radii: sharp */
  --radius-none: 0;
  --radius-sm: 2px;
  --radius-md: 4px;

  --ease-out: cubic-bezier(0.16, 1, 0.3, 1);
}

@layer base {
  html { color-scheme: dark; }
  body { background: var(--color-ground); color: var(--color-ink);
         font-family: var(--font-sans); font-size: var(--text-base); line-height: 1.25rem; }
  :focus-visible { outline: 2px solid var(--color-accent); outline-offset: 2px; }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; }
  }
}

@utility display { font-stretch: 75%; font-weight: 700; letter-spacing: 0; }
@utility num { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
```

Rules that go with the tokens:
- **Display type** (`display` utility: Archivo at 75% width, weight 700) is for team names, page titles and big rating numerals only.
- **Every number that can be compared with another number uses `num`** (monospace, tabular). This is Taste v1's density rule and it is what makes columns scannable.
- **Accent budget.** Volt is for: the focus/selected state, the primary action, the scouted team's data series, and "elite" attribute values. If more than about 10% of a screen is volt, something is wrong.
- **Signature move (Impeccable Operate mode asks for exactly one):** *the pitch is the chart.* Wherever a tactical claim has a location, it is drawn on a pitch in one fixed orientation, never as a bar chart about zones.

---

## 5. Component specifications

All components are function components with typed props, no default exports except pages, and no data fetching inside `ui/` or `pitch/`.

### Shell
- **`AppShell`**: CSS grid, `grid-template-columns: 13rem 1fr`, `grid-template-rows: 3rem 1fr`, height `100dvh`; the content area scrolls, the rail and top bar do not. Below 1024 px the rail collapses to 3.5rem icons-only.
- **`NavRail`**: wordmark "ScoutIQ" in `display`; nav items with a Phosphor icon (weight `regular`, size 18) and label; active item has `bg-raised text-ink`, inactive `text-ink-2`. Items: Opponents (`/`), Live (`/live`), Kit (`/kit`, dev only). A footer line in `text-xs text-ink-3`: "Data: StatsBomb Open Data".
- **`TopBar`**: left slot (breadcrumb), right slot (children). 1 px bottom line.
- **`PageHeader`**: `title` (rendered as `h1`, `display text-2xl`), optional `meta` (plain `text-sm text-ink-2` to the right of or under the title, never above it), optional `actions`.

### Primitives
- **`Tabs`**: `items: {id, label}[]`, `value`, `onChange`. Buttons with `role="tab"`, arrow-key navigation, uppercase `text-xs` labels with `tracking-[0.04em]`; the active tab has `text-ink` and a 2 px **bottom** line in accent.
- **`Segmented`**: small exclusive choice (for example "All / Last 5 / Last 3"). `role="radiogroup"`.
- **`Button`**: variants `primary` (accent background, `accent-ink` text), `quiet` (transparent, 1 px `line-strong`), sizes `sm` (28 px) and `md` (32 px). `:active` translates 1 px.
- **`Tag`**: inline label, `text-xs`, 1 px line, tones `neutral | accent | warn | bad`.
- **`TeamBadge`**: a 2-to-3-letter monogram (rule in 10.1: initials of the words, or the first three letters of a one-word name) in a square with a background hue derived from `team_id` (`oklch(0.42 0.07 <team_id * 47 % 360>)`), `ink` text. Sizes 20, 28, 40. This replaces club crests, which the data does not include and which are trademarks.
- **`Stat`**: `value`, `label`, optional `sub`. Renders a `div` (not a heading): the value in `num text-2xl display`, then the label **below** in `text-xs text-ink-3` normal case. Used in rows of 3 to 6 separated by vertical 1 px lines, with no boxes.
- **`MetricRow`**: one profile metric as a table-like row: label; value (`num`); a 120 px track showing the competition range with a tick at the mean and a marker at the value (accent if `|z| >= 1`, `ink-2` otherwise); rank text "3 of 24". When the baseline is invalid, the track is omitted and the row shows the value only. Props mirror the `/profile` metric object.
- **`AttributeCell`**: an integer 1 to 20 in `num`, coloured by band: 1 to 5 `ink-3`; 6 to 10 `ink-2`; 11 to 15 `ink`; 16 to 20 `accent` with weight 600. `null` renders an en dash in `ink-3` with `title="Under 180 minutes"`. Colour is never the only signal: the number itself is always shown.
- **`DataTable<T>`**: props `columns: {id, header, accessor, align?, numeric?, sortable?, width?, cell?}[]`, `rows`, `getRowId`, `initialSort?`, `onRowClick?`, `stickyHeader?`. Row height 36 px; header 32 px, `bg-panel`, uppercase `text-xs`; 1 px `line` between rows, no vertical lines, no zebra; numeric columns right-aligned in `num`; cell padding `px-3`; hover `bg-raised`; sortable headers are buttons with `aria-sort`; clickable rows are focusable and activate on Enter. Client-side sort only; nulls always sort last. Write it by hand (about 150 lines); do not add a table library.
- **`FindingRow`**: props mirror the Finding object. Layout in one row: a Phosphor icon by category group (strength `TrendUp`, weakness `TrendDown`, neutral `Info`), the title in `text-base font-semibold`, the detail in `text-sm text-ink-2`, a `Tag` for severity ("Strong" tone accent, "Notable" tone neutral), a `Tag tone="warn"` reading "Low confidence" when applicable, and the ID (`F07`) in `num text-xs text-ink-3`. The whole row is a button when `onSelect` is given.
- **`EmptyState`**, **`ErrorState`**, **`Skeleton`**: empty state has a one-line explanation and one action; error state shows the message and a Retry button; skeletons match the row heights above (no spinners).
- **`LiveDot`**: 8 px circle in `bad`, pulsing only when `live` is true, always followed by a visible text label ("Live", "HT", "FT").

### Pitch
- **`lib/pitch.ts`** exports `PITCH = {length: 120, width: 80}`, `toSvg(x, y, orientation)`, `binIndex(x, y, cols, rows)`, and `LANES = [0, 26.67, 53.33, 80]`.
  - `horizontal` (default): viewBox `0 0 120 80`, identity mapping. Attack is left to right; the attacking team's left wing is at the **top**.
  - `vertical`: viewBox `0 0 80 120`, mapping `(x, y) -> (y, 120 - x)`. Attack is bottom to top; the left wing is on the **left**.
- **`Pitch`**: props `orientation`, `half?: "attacking" | "full"` (attacking crops to x 60..120), `children` (layers), `aria-label` (required). Draws in StatsBomb units: outline; halfway line at x 60; centre circle r 10; penalty areas x 0..18 and 102..120, y 18..62; six-yard boxes x 0..6 and 114..120, y 30..50; penalty spots at x 12 and 108, y 40; penalty arcs r 10 clipped outside the box; goals y 36..44. Fill `pitch`, lines `pitch-line`, all strokes with `vector-effect="non-scaling-stroke"` and `stroke-width="1"`. The component sets the aspect ratio so it never stretches. A small arrow and the text "Attack" sit outside the outline to show direction.
- **`ShotLayer`**: `shots: {x, y, xg, outcome, sub_type}[]`, `tone: "accent" | "series-2"`. Circle radius `0.6 + 2.2 * sqrt(xg)` units; goals are filled, everything else is a 1 px ring; penalties are omitted by default (`showPenalties` prop). Each shot has a `<title>` with player, minute, xG.
- **`HeatGridLayer`**: `cols`, `rows`, `cells`, `max?`. Rectangles in accent with opacity `0.08 + 0.72 * value / max`.
- **`NetworkLayer`**: nodes (circle radius by `count`, label = position abbreviation such as LCB, RW) and edges (line width by `count`).
- **`ZoneLayer`**: three lanes with a percentage label each, the largest in accent; for final-third entries.

---

## 6. Context files

### 6.1 `PRODUCT.md` (write verbatim)

```markdown
# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Vite, React, TypeScript, Tailwind CSS v4. Single-page app served locally. Python FastAPI backend on localhost.

## Users

Football coaches, assistant coaches and performance analysts at clubs without a large data department. They prepare for the next opponent during the week and want answers during a match. They know football deeply and statistics moderately. They work on a laptop or a desk monitor, often next to video.

## Product Purpose

ScoutIQ turns match event data into an opponent profile a coach can act on: how the opponent plays, where they are strong, where they can be hurt, and the evidence for each claim. Success is a coach reading one screen for two minutes and being able to brief the team.

## Positioning

A workstation, not a dashboard. Every statement is a rule-based finding with an ID, a sample size and a chart that proves it. It runs locally on open data and on a club's own exports.

## Operating Context

Used on desktop screens 1280 px and wider, in long sessions, often in dim rooms. The user scans dense tables, compares numbers, and jumps from a claim to its evidence. Speed of reading matters more than first impressions.

## Capabilities and Constraints

- Data is StatsBomb Open Data; attribution must be visible. There are no club crests or player photographs.
- Player attributes on a 1 to 20 scale are derived from event-data percentiles and must always be labelled as derived.
- Samples are often small (3 to 7 matches). Confidence must be shown next to every finding.
- No invented numbers, testimonials or claims.

## Brand Commitments

Precise, calm, matter-of-fact. It speaks like a good analyst: short sentences, football vocabulary, no hype. Visual reference points are the density of Football Manager and the confident condensed typography of EA Sports FC, without copying either.

## Evidence on Hand

Verified metrics for Euro 2024 (51 matches, 187,924 events) are available for realistic content.

## Product Principles

1. Evidence over assertion: every claim links to its chart.
2. The pitch is the chart: locations are drawn on a pitch, in one fixed orientation.
3. Density without clutter: lines and spacing, not boxes.
4. Honest uncertainty: small samples are labelled, never hidden.
5. Numbers are typeset to be compared: monospace, tabular, right-aligned.

## Accessibility & Inclusion

WCAG 2.2 AA contrast on all text. Full keyboard operation of tables and tabs. Colour is never the only carrier of meaning. Respect reduced-motion preferences.
```

### 6.2 `DESIGN.md`

Write YAML frontmatter followed by the body. The frontmatter must list **every** token from section 4, because the detector flags anything not declared.

```yaml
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
```

Body sections, in this order, each 3 to 8 sentences taken from this plan: `# Design System: ScoutIQ`, `## 1. Overview`, `## 2. Colors` (include the accent budget), `## 3. Typography` (display vs body vs numeric, the 12 px floor), `## 4. Layout and Density` (shell, 36 px rows, lines not boxes), `## 5. Components` (one line each), `## 6. The Pitch` (orientation rules), `## 7. Do and Do Not` (copy the resolutions C1 to C10 as do/don't pairs).

After the tokens and components exist, you may run `/impeccable document` to reconcile; if it proposes renaming tokens, decline. Token names in this plan are final.

---

## 7. Kit fixtures (`frontend/src/fixtures/kit.ts`)

Use these real Euro 2024 values so the kit looks like the product. Do not invent other numbers.

- Teams: Spain (id 772), England (768), Germany, Austria, Slovenia, Georgia.
- Spain metrics: npxG/90 1.33 (mean 0.95, sd 0.28); npxGA/90 0.71 (mean 1.02, sd 0.37); PPDA 11.04 (mean 15.75, sd 3.52); field tilt 67.5 (mean 47.58, sd 14.78); long goal kicks 47.1% (mean 46.72, sd 20.26); final-third entries left 46.5 / centre 19.5 / right 34.0; 7 matches, 715 minutes, goals 15, conceded 4.
- A six-row team table: Austria PPDA 10.09, Germany 10.60, Spain 11.04, England 17.68, Georgia 19.97, Slovenia 24.00.
- Findings: `F07` "Attacks down the left" (notable, medium confidence, detail "46% of final-third entries come down their left, 34% down the right."); `F18` "Changes shape" (detail "Used 2 starting formations in 7 matches: 4-2-3-1 (5), 4-3-3 (2)."); `F04` for England "Goes long from goal kicks" (detail "71% of goal kicks travel 35+ yards.").
- Players (name, xA total): Lamine Yamal 2.15, Cody Gakpo 1.76, Francisco Conceição 1.37, Cristiano Ronaldo 1.29. Give each six attributes covering all four colour bands, and one player with `attributes: null`.
- About 12 hand-placed shots in the attacking third with xG from 0.03 to 0.6, two of them goals; a 12 x 8 pressure grid weighted toward the opposition half; an 11-node 4-2-3-1 network.

---

## 8. Implementation order

**Step 1. Scaffold.** From the repo root: `npm create vite@latest frontend -- --template react-ts`, then in `frontend/`: `npm install`, then `npm install tailwindcss @tailwindcss/vite @fontsource-variable/archivo @fontsource-variable/jetbrains-mono @phosphor-icons/react @tanstack/react-query react-router d3-scale` and `npm install -D vitest @types/d3-scale`. (Verified: the template currently ships Vite 8, TypeScript 7 and `oxlint` as its linter; keep them.) Delete the template's `App.css`, logo assets and demo markup.
*Check:* `npm run build` succeeds.

**Step 2. Vite config.** Add `tailwindcss()` to plugins and `server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } }`. Add a `test` script running `vitest run`.

**Step 3. Install Taste Skill v1.** From the **repo root** (not `frontend/`):
`npx -y skills add https://github.com/Leonxlnx/taste-skill-classics --skill "design-taste-frontend-v1" --agent claude-code -y`
*Check:* `.claude/skills/design-taste-frontend-v1/SKILL.md` exists and its first heading is "High-Agency Frontend Skill".

**Step 4. Install Impeccable.** From the repo root: `npx -y impeccable install --providers=claude --scope=project`. Accept the design hook when offered. If the download fails (the installer fetches from `impeccable.style`; a restricted network returns a DNS error), use the fallback:
`git submodule add https://github.com/pbakaus/impeccable vendor/impeccable && npx -y impeccable link --source=vendor/impeccable --providers=claude`
(the link route installs the skill but not the hook; that is acceptable because step 9 runs the detector explicitly).
*Check:* `.claude/skills/impeccable/SKILL.md` exists; `npx impeccable --version` prints 4.x.

**Step 5. Context files.** Write `PRODUCT.md` (6.1). Add the invocation line (2.4) to `CLAUDE.md`. Do **not** run `/impeccable init`.

**Step 6. Tokens.** Write `tokens.css` (section 4), import it once in `main.tsx`. Write `DESIGN.md` (6.2).
*Check:* a throwaway element with `class="bg-panel text-accent num display"` renders dark panel, volt, monospace, condensed.

**Step 7. Libraries and tests first.** `lib/pitch.ts`, `lib/format.ts` (`formatFormation(4231) -> "4-2-3-1"`, `formatMetric(value, decimals)` returning an en dash for null, `monogram("Bayer Leverkusen") -> "BL"`), and their tests (section 10.1).

**Step 8. Components**, in this order: shell; `Button`, `Tag`, `Tabs`, `Segmented`; `Stat`, `MetricRow`, `AttributeCell`, `TeamBadge`; `DataTable`; `FindingRow`; states; `Pitch` and layers. Invoke Taste Skill v1 with the line from 2.4 before starting. After each group, add it to `pages/Kit.tsx` with the fixtures.

**Step 9. Design check loop.** Add to the Makefile:
`design-check: ; cd frontend && npx impeccable detect src/ && npx impeccable detect http://localhost:5173/kit`
With `make web` running, run `make design-check`. Fix every finding in code. A rule may be ignored only with a written reason via `npx impeccable ignores add-value ...`, and only for the cases listed in E9. Then run `/impeccable critique the kit page` and fix P0 and P1 items; run `/impeccable audit the kit page` and fix accessibility P0/P1.
Add to `CLAUDE.md`: "Definition of done for any UI change: `npm run build`, `npm test`, and `make design-check` all pass; no literal colours or font sizes in components."

**Step 10.** `README.md`: add a "Design" section pointing to `DESIGN.md`, the invocation line, and `make design-check`.

---

## 9. Edge cases found while exploring (a weaker model will miss these)

**E1. Installing "the Taste Skill" by its headline command installs the wrong thing.** `npx skills add https://github.com/Leonxlnx/taste-skill --skill "design-taste-frontend"` gives the v2.5.1 website builder with its Stop-hook gate. See 2.1. If it is already installed, remove `.claude/skills/design-taste-frontend/` and any `.taste-skill/` directory.

**E2. Taste v1 is opt-in.** With `disable-model-invocation: true` the agent will silently proceed without it and produce default-looking UI. Invoke it by name.

**E3. Taste v1's baked-in dials are 8 / 6 / 4** (variance, motion, density), tuned for landing pages. Without the override line you get asymmetric layouts, perpetual motion and airy spacing.

**E4. `npx impeccable install` needs to reach `impeccable.style`.** Observed failure in a sandbox: "Could not download skill bundle ... Dns Failed". The detector CLI itself (`npx impeccable detect`) worked in the same sandbox because it ships in the npm package.

**E5. `/impeccable init` blocks on an interview.** Supplying `PRODUCT.md` avoids it. If any Impeccable command still asks who the users are, answer from 6.1.

**E6. Scanning source files is not a real check.** Observed output: "files scanned with regex matching only ... Rules that need a parsed page (tiny-text, low-contrast and other element rules) did not run ... findings are an undercount, not a clean bill of health." The URL scan needs the dev server running and Chrome or Edge installed. Exit code 0 is clean, 2 means findings, 1 means the target could not be scanned (treat 1 as a failure, not a pass).

**E7. Archivo's width axis is not in the default import.** `@fontsource-variable/archivo` (index.css) ships the weight axis only. `font-stretch: 75%` does nothing unless you import `@fontsource-variable/archivo/wdth.css` (verified: that file declares `font-stretch: 62% 125%`).

**E8. Tailwind 4 has no `tailwind.config.js` by default.** Tokens are declared in CSS with `@theme`; `--color-panel` automatically yields `bg-panel`, `text-panel`, `border-panel`. Do not create a JS config or a PostCSS config; use the Vite plugin. Custom utilities use `@utility`, not `@layer utilities`.

**E9. Legitimate detector exceptions.** (a) The pitch SVG uses literal geometry and may trip `shape-assembled-illustration` (advisory): it is a data graphic, so ignore with that reason. (b) `LiveDot` trips `pulsing-dot`: allowed because it is tied to live data, and only when `live` is true. No other ignores are pre-approved.

**E10. Pitch orientation errors are invisible in a kit.** With symmetric sample data a flipped y-axis looks correct. The fixture's zone data is deliberately asymmetric (left 46.5%, right 34.0%): in `horizontal` orientation the bigger number must be at the **top**; in `vertical` it must be on the **left**. The unit tests pin this.

**E11. The pitch is 120 x 80 units, not metres.** Draw markings in StatsBomb units (penalty area 18 deep, 44 wide). Using real-world metres (16.5, 40.3) misplaces every shot relative to the box.

**E12. SVG strokes scale with the viewBox.** Without `vector-effect="non-scaling-stroke"` a 1-unit line is several pixels thick on a large pitch and hairline on a thumbnail.

**E13. Do not copy game assets.** No Football Manager or EA FC logos, card frames, fonts or screenshots; no club crests; no player photos. Patterns only.

**E14. Numbers in a proportional font misalign.** Archivo's default figures are not tabular. Anything numeric in a column must use `num`.

**E15. Sorting with nulls.** Players under 180 minutes have null attributes. A naive comparator puts nulls first on descending sort. Nulls go last in both directions.

**E16. Dark UI and browser defaults.** Without `color-scheme: dark` on `html`, scrollbars and form controls render light.

---

## 10. Tests and acceptance criteria

### 10.1 Unit tests (`npm test`)

- `toSvg(0, 0, "horizontal")` is `(0, 0)`; `toSvg(120, 80, "horizontal")` is `(120, 80)`.
- `toSvg(120, 0, "vertical")` is `(0, 0)` (attacking left corner is top-left); `toSvg(0, 80, "vertical")` is `(80, 120)`.
- `binIndex(0, 0, 12, 8)` is 0; `binIndex(119.9, 79.9, 12, 8)` is 95; `binIndex(120, 80, 12, 8)` is 95 (clamped, not 108).
- `formatFormation(4231)` is `"4-2-3-1"`; `formatFormation(41212)` is `"4-1-2-1-2"`; `formatFormation(null)` is an en dash.
- `monogram` rule: split the name on spaces and hyphens; with two or more words take the first letter of each, max 3; with one word take its first three letters. All uppercase. `monogram("Spain")` is `"SPA"`, `monogram("Bayer Leverkusen")` is `"BL"`, `monogram("Paris Saint-Germain")` is `"PSG"`.
- DataTable sort: descending numeric sort places nulls last; ascending also places nulls last.

### 10.2 Manual acceptance

1. `ls .claude/skills` shows `design-taste-frontend-v1` and `impeccable`, and does **not** show `design-taste-frontend`.
2. `PRODUCT.md` and `DESIGN.md` exist at the repo root; `DESIGN.md` frontmatter lists 15 colours.
3. `make web`, open `http://localhost:5173/kit`: every component in section 5 is visible with the Euro 2024 fixtures.
4. `make design-check` exits 0 for both the source scan and the URL scan.
5. `grep -rEn "#[0-9a-fA-F]{3,8}\b|oklch\(" frontend/src/components` returns nothing outside `components/pitch/`.
6. In the kit, the zone pitch shows 46.5% at the top in horizontal orientation and on the left in vertical orientation.
7. Keyboard only: Tab reaches the table header, Enter sorts, arrow keys move between tabs, every focused element shows a volt outline.
8. In the attribute table, values 16 to 20 are volt, 11 to 15 white, 6 to 10 grey, 1 to 5 dim, and the null player shows an en dash.
9. Resize to 1024 px wide: the rail collapses to icons and nothing overflows horizontally.
10. With the OS set to reduce motion, the live dot does not pulse.
11. Browser dev tools show no text smaller than 12 px on `/kit`.
12. `npm run build` output is under 350 kB of JavaScript before gzip.
