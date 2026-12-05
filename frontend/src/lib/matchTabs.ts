/**
 * The match page's derived values. The API counts everything (goals, xG, pressures, regains);
 * these functions only arrange, share out and describe those counts, so they are pure and tested.
 */
import type { HeatGrid, MatchPlayer, MatchShotRow, MatchTeamPressing, MatchTeamStats, Thirds } from '../api/types'
import { minuteLabel } from './time'
import type { Shot } from './types'

export const MATCH_TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'pressing', label: 'Pressing' },
  { id: 'chances', label: 'Chances' },
  { id: 'players', label: 'Players' },
] as const

export type MatchTabId = (typeof MATCH_TABS)[number]['id']

/** An unknown or missing tab segment shows Overview. */
export function resolveMatchTab(segment: string | undefined): MatchTabId {
  const wanted = (segment ?? '').trim().toLowerCase()
  return MATCH_TABS.find((tab) => tab.id === wanted)?.id ?? 'overview'
}

// ---- shots ---------------------------------------------------------------------------------

export type ShotOutcome = 'goal' | 'saved' | 'blocked' | 'off'

export const SHOT_OUTCOME_LABELS: Record<ShotOutcome, string> = {
  goal: 'Goal',
  saved: 'Saved',
  blocked: 'Blocked',
  off: 'Off target',
}

/**
 * StatsBomb's shot outcomes in four groups. "Saved to Post" was on target (the keeper touched it
 * onto the post); "Saved Off Target", "Post", "Off T" and "Wayward" were not.
 */
export function shotOutcome(outcome: string | null | undefined): ShotOutcome {
  switch (outcome) {
    case 'Goal':
      return 'goal'
    case 'Saved':
    case 'Saved to Post':
      return 'saved'
    case 'Blocked':
      return 'blocked'
    default:
      return 'off'
  }
}

/** `xg` includes penalties; `npxg` leaves them out, as the shot maps do. */
export type ShotTally = { shots: number; onTarget: number; goals: number; xg: number; npxg: number; bigChances: number; penalties: number }

/** Totals of a list of shots, using the API's own `on_target` and `big_chance` flags. */
export function shotTally(shots: readonly Pick<MatchShotRow, 'xg' | 'outcome' | 'sub_type' | 'on_target' | 'big_chance'>[]): ShotTally {
  return shots.reduce<ShotTally>(
    (t, s) => ({
      shots: t.shots + 1,
      onTarget: t.onTarget + (s.on_target ? 1 : 0),
      goals: t.goals + (s.outcome === 'Goal' ? 1 : 0),
      xg: t.xg + (s.xg ?? 0),
      npxg: t.npxg + (s.sub_type === 'Penalty' ? 0 : (s.xg ?? 0)),
      bigChances: t.bigChances + (s.big_chance ? 1 : 0),
      penalties: t.penalties + (s.sub_type === 'Penalty' ? 1 : 0),
    }),
    { shots: 0, onTarget: 0, goals: 0, xg: 0, npxg: 0, bigChances: 0, penalties: 0 },
  )
}

export type ShotSituation = 'Penalty' | 'Set piece' | 'Open play'

/** Penalty first; then the API's set-piece attribution (direct free kicks and corner routines). */
export function shotSituation(shot: Pick<MatchShotRow, 'sub_type' | 'set_piece'>): ShotSituation {
  if (shot.sub_type === 'Penalty') return 'Penalty'
  return shot.set_piece ? 'Set piece' : 'Open play'
}

export type ShotTableRow = MatchShotRow & {
  /** Position in match order: the table's minute column sorts by this, because the clock overlaps. */
  order: number
  minuteText: string
  team: string
  situation: ShotSituation
  result: ShotOutcome
}

/**
 * Rows for the shots table. The minute is the scoreboard minute ("45+2'"), and `order` keeps the
 * match order: StatsBomb's minute 46 exists in both halves, so it cannot be the sort key.
 */
export function shotTableRows(shots: readonly MatchShotRow[], teamNames: ReadonlyMap<number, string>): ShotTableRow[] {
  return shots.map((s, order) => ({
    ...s,
    order,
    minuteText: minuteLabel(s.period, s.minute),
    team: teamNames.get(s.team_id) ?? '',
    situation: shotSituation(s),
    result: shotOutcome(s.outcome),
  }))
}

/** The API's shot rows as the shot layer draws them; the period lets its tooltip write "45+2'". */
export function toShots(rows: readonly MatchShotRow[]): Shot[] {
  return rows.map((s) => ({ x: s.x, y: s.y, xg: s.xg, outcome: s.outcome, sub_type: s.sub_type, minute: s.minute, period: s.period, player: s.player }))
}

// ---- side-by-side rows ----------------------------------------------------------------------

export type RowSpec<T> = {
  key: string
  label: string
  /** Read beside the label, e.g. "%" or "xG ≥ 0.30". */
  unit?: string
  decimals: number
  value: (team: T) => number | null | undefined
  /** Shown only when this holds for one of the two teams (e.g. non-penalty xG when there was a penalty). */
  when?: (team: T) => boolean
}

export type ComparisonRowData = { key: string; label: string; unit?: string; decimals: number; left: number | null; right: number | null }

/**
 * One row per spec with both teams' values. A metric neither team has a value for is left out
 * rather than shown as zero: the API sends null when a denominator is zero.
 */
export function comparisonRows<T>(left: T, right: T, specs: readonly RowSpec<T>[]): ComparisonRowData[] {
  return specs
    .filter((spec) => !spec.when || spec.when(left) || spec.when(right))
    .map((spec) => ({
      key: spec.key,
      label: spec.label,
      unit: spec.unit,
      decimals: spec.decimals,
      left: spec.value(left) ?? null,
      right: spec.value(right) ?? null,
    }))
    .filter((row) => row.left != null || row.right != null)
}

/** The Overview box score. Pass share is a share of passes, so it is not called possession. */
export function boxScoreSpecs(bigChanceXg: number): RowSpec<MatchTeamStats>[] {
  return [
    { key: 'xg', label: 'xG', decimals: 2, value: (t) => t.xg },
    { key: 'npxg', label: 'Non-penalty xG', decimals: 2, value: (t) => t.npxg, when: (t) => t.penalties > 0 },
    { key: 'shots', label: 'Shots', decimals: 0, value: (t) => t.shots },
    { key: 'shots_on_target', label: 'Shots on target', decimals: 0, value: (t) => t.shots_on_target },
    { key: 'big_chances', label: 'Big chances', unit: `xG ≥ ${bigChanceXg.toFixed(2)}`, decimals: 0, value: (t) => t.big_chances },
    { key: 'passes', label: 'Passes', decimals: 0, value: (t) => t.passes },
    { key: 'pass_accuracy', label: 'Pass accuracy', unit: '%', decimals: 1, value: (t) => t.pass_accuracy },
    { key: 'pass_share', label: 'Pass share', unit: '% of passes', decimals: 1, value: (t) => t.pass_share },
  ]
}

export function pressingSpecs(windowSeconds: number): RowSpec<MatchTeamPressing>[] {
  return [
    { key: 'ppda', label: 'PPDA', unit: 'passes per defensive action', decimals: 1, value: (t) => t.ppda },
    { key: 'pressures', label: 'Pressures', decimals: 0, value: (t) => t.pressures },
    { key: 'successful_pressures', label: 'Successful pressures', unit: `ball won within ${windowSeconds}s`, decimals: 0, value: (t) => t.successful_pressures },
    { key: 'pressure_success_pct', label: 'Pressure success', unit: '%', decimals: 1, value: (t) => t.pressure_success_pct },
    { key: 'counterpressures', label: 'Counterpresses', decimals: 0, value: (t) => t.counterpressures },
    { key: 'regains', label: 'Regains', decimals: 0, value: (t) => t.regains },
    { key: 'high_regains', label: 'High turnovers', unit: 'regains in the final third', decimals: 0, value: (t) => t.high_regains },
  ]
}

// ---- thirds and grids -----------------------------------------------------------------------

export const THIRD_KEYS = ['defensive', 'middle', 'final'] as const
export const THIRD_LABELS: Record<(typeof THIRD_KEYS)[number], string> = {
  defensive: 'Defensive third',
  middle: 'Middle third',
  final: 'Final third',
}

/** Each third's share of the total in percent; all null when there is nothing to share out. */
export function thirdShares(thirds: Thirds): Record<keyof Thirds, number | null> {
  const total = thirds.defensive + thirds.middle + thirds.final
  const share = (n: number) => (total > 0 ? (100 * n) / total : null)
  return { defensive: share(thirds.defensive), middle: share(thirds.middle), final: share(thirds.final) }
}

/** How many events have a location, i.e. are drawn in a third. */
export function locatedCount(thirds: Thirds): number {
  return thirds.defensive + thirds.middle + thirds.final
}

/**
 * "53 pressures: 33% in their defensive third, 33% in the middle, 35% in the final third." With
 * `total` (every event, located or not) larger than the located count, it says how many have no
 * location, so the sentence agrees with the totals beside it.
 */
export function thirdsSummary(thirds: Thirds, noun: string, total?: number): string {
  const located = locatedCount(thirds)
  const all = Math.max(total ?? located, located)
  if (all === 0) return `No ${noun} recorded.`
  const missing = all - located
  const tail = missing > 0 ? ` ${missing} ${missing === 1 ? 'has' : 'have'} no recorded location.` : ''
  if (located === 0) return `${noun[0].toUpperCase()}${noun.slice(1)}: ${all}, none with a recorded location.`
  const s = thirdShares(thirds)
  const pct = (v: number | null) => `${Math.round(v ?? 0)}%`
  return `${all} ${noun}: ${pct(s.defensive)} in their defensive third, ${pct(s.middle)} in the middle, ${pct(s.final)} in the final third.${tail}`
}

/** The largest cell over several grids, so two teams' heat maps share one scale. */
export function sharedMax(grids: readonly HeatGrid[]): number {
  return grids.reduce((top, g) => Math.max(top, ...g.cells), 0)
}

// ---- players --------------------------------------------------------------------------------

export function tacklesInterceptions(p: Pick<MatchPlayer, 'tackles' | 'interceptions'>): number {
  return p.tackles + p.interceptions
}

/** "Started, 96'" or "Came on, 23'": whole minutes on the pitch, never rounded up to look like more. */
export function minutesText(p: Pick<MatchPlayer, 'started' | 'mins'>): string {
  return `${p.started ? 'Started' : 'Came on'}, ${Math.floor(p.mins)}'`
}
