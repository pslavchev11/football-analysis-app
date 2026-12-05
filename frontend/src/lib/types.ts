/** Shapes the backend serves under /api. Component props mirror these so screens can pass them straight through. */

export type Confidence = 'low' | 'medium' | 'high'

/** One entry of `GET /api/teams/{id}/profile` -> `metrics`. */
export type Metric = {
  key: string
  label: string
  unit: string
  higher_is: 'better' | 'worse' | 'neutral'
  decimals: number
  /** Null when the denominator is zero. */
  value: number | null
  /** The five baseline fields are absent or null when the baseline is invalid. */
  mean?: number | null
  sd?: number | null
  z?: number | null
  rank?: number | null
  of?: number | null
}

export type FindingSection = 'how_they_play' | 'where_they_hurt_you' | 'where_to_hurt_them'

/** One entry of `GET /api/teams/{id}/findings`. */
export type Finding = {
  id: string
  category: string
  severity: 'strong' | 'notable'
  title: string
  detail: string
  implication: string
  metric_keys: string[]
  evidence: { chart: string; params: Record<string, string | number | boolean>; tab: string }
  confidence: Confidence
  section: FindingSection
  z: number | null
}

export const ATTRIBUTE_KEYS = ['threat', 'creativity', 'progression', 'pressing', 'ball_winning', 'retention'] as const
export type AttributeKey = (typeof ATTRIBUTE_KEYS)[number]

export const ATTRIBUTE_LABELS: Record<AttributeKey, string> = {
  threat: 'Threat',
  creativity: 'Creativity',
  progression: 'Progression',
  pressing: 'Pressing',
  ball_winning: 'Ball winning',
  retention: 'Retention',
}

/** Column headers for a dense squad table; pair each with the full label as the header's title. */
export const ATTRIBUTE_SHORT: Record<AttributeKey, string> = {
  threat: 'Thr',
  creativity: 'Cre',
  progression: 'Prg',
  pressing: 'Prs',
  ball_winning: 'Win',
  retention: 'Ret',
}

/** One entry of `GET /api/teams/{id}/players` (the fields the UI reads). */
export type Player = {
  player_id: number
  display_name: string
  jersey_number: number | null
  position: string
  position_group: string | null
  matches: number
  starts: number
  mins: number
  totals: { npxg: number; xa: number }
  /** Derived 1 to 20 percentiles by position group. Null under 180 minutes or without a baseline. */
  attributes: Record<AttributeKey, number> | null
  low_minutes: boolean
}

/** One entry of `GET /api/teams/{id}/charts/shots`. Coordinates are in the shooting team's frame. */
export type Shot = {
  x: number
  y: number
  xg: number | null
  outcome: string
  sub_type: string | null
  minute?: number
  /** With `minute`, gives the tooltip's scoreboard minute ("45+2'"); without it no minute is shown. */
  period?: number
  player?: string | null
}

/** `GET /api/teams/{id}/charts/pressure_grid`: row-major, row 0 is y 0..10 (the team's left). */
export type HeatGrid = { cols: number; rows: number; cells: number[] }

/** Counts per third of the pitch in the acting team's frame: defensive x < 40, middle, final x >= 80. */
export type Thirds = Record<'defensive' | 'middle' | 'final', number>

/** `GET /api/teams/{id}/charts/pass_network`. */
export type PassNetwork = {
  matches: number
  nodes: { position: string; x: number; y: number; count: number }[]
  edges: { source: string; target: string; count: number }[]
}

/** `GET /api/teams/{id}/charts/entries`. */
export type EntryZones = Record<'left' | 'centre' | 'right', { count: number; pct: number | null }>
