/**
 * Sample data for the /kit page. Every number here is real: it was read from the local API over
 * the ingested Euro 2024 set (competition 55, season 282) and is in the shape the API serves.
 * Do not add invented values; re-read them from the API if the analytics change.
 */
import type { InsightResponse, LiveMatch, ProviderInfo } from '../api/live'
import type { LlmStatus, PlaybookNote } from '../lib/llm'
import type { MatchPlayer } from '../api/types'
import type { ComparisonRowData } from '../lib/matchTabs'
import type { EntryZones, Finding, HeatGrid, Metric, PassNetwork, Player, Shot, Thirds } from '../lib/types'

export const SPAIN = { id: 772, name: 'Spain' } as const
export const ENGLAND = { id: 768, name: 'England' } as const

/** Spain's sample: all seven matches, extra time included. */
export const SPAIN_SAMPLE = { matches: 7, minutes: 715, goals: 15, goals_against: 4, confidence: 'medium' } as const

/** The final. `kick_off` is venue-local and shown as given. */
export const FINAL = {
  match_id: 3943043,
  date: '2024-07-14',
  kick_off: '19:00',
  stage: 'Final',
  home: { id: 772, name: 'Spain', score: 2 },
  away: { id: 768, name: 'England', score: 1 },
} as const

/** Four rows of the final's team comparison (`/api/matches/3943043/summary`): Spain, then England. */
export const FINAL_COMPARISON = [
  { key: 'npxg_p90', label: 'Non-penalty xG', unit: 'per 90', decimals: 2, home: 1.678450943507842, away: 0.6804601219590684 },
  { key: 'shots_p90', label: 'Shots', unit: 'per 90', decimals: 1, home: 14.988568614249584, away: 8.43106984551539 },
  { key: 'field_tilt', label: 'Field tilt', unit: '%', decimals: 1, home: 68.44444444444444, away: 31.555555555555557 },
  { key: 'ppda', label: 'PPDA', unit: 'passes', decimals: 1, home: 8.608695652173912, away: 17.55 },
] as const

/** The final's box score (`/api/matches/3943043/stats`), as comparison rows: Spain left, England right. */
export const FINAL_BOX_SCORE: ComparisonRowData[] = [
  { key: 'xg', label: 'xG', decimals: 2, left: 1.791713124, right: 0.726377697 },
  { key: 'shots_on_target', label: 'Shots on target', decimals: 0, left: 6, right: 3 },
  { key: 'pass_accuracy', label: 'Pass accuracy', unit: '%', decimals: 1, left: 87.5, right: 78.63777089783282 },
  { key: 'pass_share', label: 'Pass share', unit: '% of passes', decimals: 1, left: 64.69945355191257, right: 35.30054644808743 },
]

/** Pressures and regains by third in the final (`/api/matches/3943043/pressing`), each team's own frame. */
export const FINAL_THIRDS: Record<'spain' | 'england', Record<'pressures' | 'regains', Thirds>> = {
  spain: { pressures: { defensive: 53, middle: 53, final: 56 }, regains: { defensive: 19, middle: 15, final: 15 } },
  england: { pressures: { defensive: 54, middle: 75, final: 36 }, regains: { defensive: 14, middle: 15, final: 16 } },
}

/** Two rows of `/api/matches/3943043/players`: Spain's Fabián Ruiz and England's Kyle Walker. */
export const FINAL_PLAYERS: MatchPlayer[] = [
  {
    player_id: 6655, display_name: 'Fabián Ruiz', jersey_number: 8, position: 'Left Defensive Midfield', started: true,
    mins: 96.07321666666667, shots: 2, shots_on_target: 1, goals: 0, assists: 0, xg: 0.080688792, npxg: 0.080688792,
    xa: 0.11716255, key_passes: 2, passes: 63, passes_completed: 55, pass_accuracy: 87.3015873015873, progressive_passes: 12,
    progressive_carries: 4, dribbles_completed: 1, pressures: 18, tackles: 4, interceptions: 0, regains: 9,
  },
  {
    player_id: 3205, display_name: 'Kyle Walker', jersey_number: 2, position: 'Right Back', started: true,
    mins: 96.07321666666667, shots: 0, shots_on_target: 0, goals: 0, assists: 0, xg: 0, npxg: 0, xa: 0, key_passes: 0,
    passes: 42, passes_completed: 36, pass_accuracy: 85.71428571428571, progressive_passes: 5, progressive_carries: 1,
    dribbles_completed: 1, pressures: 15, tackles: 2, interceptions: 1, regains: 4,
  },
]

/** A selection of Spain's profile metrics, with the 24-team baseline. */
export const SPAIN_METRICS: Metric[] = [
  { key: 'npxg_p90', label: 'Non-penalty xG', unit: 'per 90', higher_is: 'better', decimals: 2, value: 1.33, mean: 0.95, sd: 0.28, z: 1.35, rank: 3, of: 24 },
  { key: 'npxga_p90', label: 'Non-penalty xG against', unit: 'per 90', higher_is: 'worse', decimals: 2, value: 0.71, mean: 1.02, sd: 0.37, z: -0.82, rank: 22, of: 24 },
  { key: 'field_tilt', label: 'Field tilt', unit: '%', higher_is: 'neutral', decimals: 1, value: 67.5, mean: 47.58, sd: 14.78, z: 1.35, rank: 3, of: 24 },
  { key: 'ppda', label: 'PPDA', unit: 'passes', higher_is: 'neutral', decimals: 1, value: 11.04, mean: 15.75, sd: 3.52, z: -1.34, rank: 22, of: 24 },
  { key: 'high_regains_p90', label: 'High regains', unit: 'per 90', higher_is: 'better', decimals: 1, value: 17.24, mean: 11.63, sd: 2.93, z: 1.92, rank: 1, of: 24 },
  { key: 'goal_kick_long_pct', label: 'Long goal kicks', unit: '%', higher_is: 'neutral', decimals: 0, value: 47.06, mean: 46.72, sd: 20.26, z: 0.02, rank: 10, of: 24 },
]

/** The same metrics as a single-club dataset serves them: no baseline, so no mean, z or rank. */
export const SPAIN_METRICS_NO_BASELINE: Metric[] = SPAIN_METRICS.slice(0, 2).map(({ key, label, unit, higher_is, decimals, value }) => ({
  key,
  label,
  unit,
  higher_is,
  decimals,
  value,
}))

/** Georgia over all four matches: the tournament's most open defence, well past the end of the track. */
export const GEORGIA_METRICS: Metric[] = [
  { key: 'npxg_p90', label: 'Non-penalty xG', unit: 'per 90', higher_is: 'better', decimals: 2, value: 0.61, mean: 0.95, sd: 0.28, z: -1.23, rank: 23, of: 24 },
  { key: 'npxga_p90', label: 'Non-penalty xG against', unit: 'per 90', higher_is: 'worse', decimals: 2, value: 2.39, mean: 1.02, sd: 0.37, z: 3.68, rank: 1, of: 24 },
]

export type TeamRow = {
  team_id: number
  name: string
  matches: number
  ppda: number
  ppda_rank: number
  npxg_p90: number
  npxga_p90: number
  field_tilt: number
  goals: number
  goals_against: number
}

/** Six teams across the pressing range. PPDA rank 1 is the highest value, i.e. the least pressing. */
export const TEAM_ROWS: TeamRow[] = [
  { team_id: 915, name: 'Austria', matches: 4, ppda: 10.09, ppda_rank: 24, npxg_p90: 1.23, npxga_p90: 1.32, field_tilt: 60.9, goals: 7, goals_against: 6 },
  { team_id: 770, name: 'Germany', matches: 5, ppda: 10.6, ppda_rank: 23, npxg_p90: 1.23, npxga_p90: 0.72, field_tilt: 69.4, goals: 11, goals_against: 4 },
  { team_id: 772, name: 'Spain', matches: 7, ppda: 11.04, ppda_rank: 22, npxg_p90: 1.33, npxga_p90: 0.71, field_tilt: 67.5, goals: 15, goals_against: 4 },
  { team_id: 768, name: 'England', matches: 7, ppda: 17.68, ppda_rank: 9, npxg_p90: 0.71, npxga_p90: 0.75, field_tilt: 56.9, goals: 8, goals_against: 6 },
  { team_id: 2138, name: 'Georgia', matches: 4, ppda: 19.97, ppda_rank: 3, npxg_p90: 0.61, npxga_p90: 2.39, field_tilt: 16.5, goals: 5, goals_against: 8 },
  { team_id: 944, name: 'Slovenia', matches: 4, ppda: 24.0, ppda_rank: 1, npxg_p90: 0.74, npxga_p90: 1.01, field_tilt: 28.9, goals: 2, goals_against: 2 },
]

/** Findings exactly as the engine words them. F04 is England's; the rest are Spain's. */
export const FINDINGS: Finding[] = [
  {
    id: 'F03',
    category: 'pressing',
    severity: 'strong',
    title: 'Wins the ball high',
    detail: 'High regains: 17.2 per 90 against a competition average of 11.6 per 90 (z +1.9, rank 1 of 24 where 1 is the highest value).',
    implication: 'Avoid risky passes across your own third.',
    metric_keys: ['high_regains_p90'],
    evidence: { chart: 'pressure_grid', params: {}, tab: 'pressing' },
    confidence: 'medium',
    section: 'how_they_play',
    z: 1.92,
  },
  {
    id: 'F07',
    category: 'attack',
    severity: 'notable',
    title: 'Attacks down the left',
    detail: '46% of their final-third entries come down their left and 34% down their right.',
    implication: 'Double up on your right side.',
    metric_keys: ['entries_left_pct', 'entries_right_pct'],
    evidence: { chart: 'entries', params: {}, tab: 'build-up' },
    confidence: 'medium',
    section: 'where_they_hurt_you',
    z: null,
  },
  {
    id: 'F18',
    category: 'shape',
    severity: 'notable',
    title: 'Changes shape',
    detail: '2 different starting formations in 7 matches.',
    implication: 'Used 2 starting formations in 7 matches: 4-2-3-1 (5), 4-3-3 (2).',
    metric_keys: [],
    evidence: { chart: 'formations', params: {}, tab: 'overview' },
    confidence: 'medium',
    section: 'how_they_play',
    z: null,
  },
  {
    id: 'F04',
    category: 'build_up',
    severity: 'notable',
    title: 'Goes long from goal kicks',
    detail: '71% of their goal kicks travel 35 yards or more.',
    implication: 'Win the first and second ball; a high press on goal kicks gains little.',
    metric_keys: ['goal_kick_long_pct'],
    evidence: { chart: 'entries', params: {}, tab: 'build-up' },
    confidence: 'medium',
    section: 'how_they_play',
    z: null,
  },
]

/** A weakness on a thin sample: Georgia over their last two matches (`last_n=2`), so confidence is low. */
export const GEORGIA = { id: 2138, name: 'Georgia' } as const
export const GEORGIA_LAST_2_FINDING: Finding = {
  id: 'F11',
  category: 'defence',
  severity: 'strong',
  title: 'Concedes good chances',
  detail: 'Non-penalty xG against: 2.40 per 90 against a competition average of 1.02 per 90 (z +3.7, rank 1 of 24 where 1 is the highest value).',
  implication: 'They allow 2.40 npxG per 90; commit numbers forward.',
  metric_keys: ['npxga_p90'],
  evidence: { chart: 'shots', params: { side: 'against' }, tab: 'chances' },
  confidence: 'low',
  section: 'where_to_hurt_them',
  z: 3.71,
}

/** The tournament's top four by expected assists, then a Spain player under 180 minutes. */
export const PLAYERS: (Player & { team: string })[] = [
  {
    player_id: 316046, display_name: 'Lamine Yamal', team: 'Spain', jersey_number: 19, position: 'Right Wing', position_group: 'AMW',
    matches: 7, starts: 6, mins: 531, totals: { npxg: 1.59, xa: 2.15 },
    attributes: { threat: 17, creativity: 20, progression: 17, pressing: 17, ball_winning: 14, retention: 13 }, low_minutes: false,
  },
  {
    player_id: 20750, display_name: 'Cody Gakpo', team: 'Netherlands', jersey_number: 11, position: 'Left Wing', position_group: 'AMW',
    matches: 6, starts: 6, mins: 561, totals: { npxg: 0.88, xa: 1.76 },
    attributes: { threat: 10, creativity: 18, progression: 5, pressing: 6, ball_winning: 7, retention: 5 }, low_minutes: false,
  },
  {
    player_id: 39624, display_name: 'Francisco Conceição', team: 'Portugal', jersey_number: 26, position: 'Right Attacking Midfield', position_group: 'AMW',
    matches: 4, starts: 1, mins: 202, totals: { npxg: 0.75, xa: 1.37 },
    attributes: { threat: 19, creativity: 20, progression: 18, pressing: 9, ball_winning: 17, retention: 14 }, low_minutes: false,
  },
  {
    player_id: 5207, display_name: 'Cristiano Ronaldo', team: 'Portugal', jersey_number: 7, position: 'Center Forward', position_group: 'ST',
    matches: 5, starts: 5, mins: 511, totals: { npxg: 2.19, xa: 1.29 },
    attributes: { threat: 17, creativity: 19, progression: 12, pressing: 2, ball_winning: 4, retention: 17 }, low_minutes: false,
  },
  {
    player_id: 6748, display_name: 'Ferrán Torres', team: 'Spain', jersey_number: 11, position: 'Right Wing', position_group: 'AMW',
    matches: 5, starts: 1, mins: 179, totals: { npxg: 0.49, xa: 0.09 },
    attributes: null, low_minutes: true,
  },
]

/** Spain's 16 shots in the final, in Spain's frame. Goals: Williams 47', Oyarzabal 86' (StatsBomb minutes 46 and 85). */
export const SHOTS: Shot[] = [
  { x: 115.6, y: 28.4, xg: 0.068, outcome: 'Blocked', sub_type: 'Open Play', minute: 11, period: 1, player: 'Nico Williams' },
  { x: 112.9, y: 36.2, xg: 0.117, outcome: 'Off T', sub_type: 'Open Play', minute: 12, period: 1, player: 'Robin Le Normand' },
  { x: 101.2, y: 49.8, xg: 0.048, outcome: 'Saved', sub_type: 'Open Play', minute: 27, period: 1, player: 'Fabián Ruiz' },
  { x: 95.0, y: 31.2, xg: 0.027, outcome: 'Blocked', sub_type: 'Open Play', minute: 34, period: 1, player: 'Daniel Olmo' },
  { x: 113.9, y: 30.2, xg: 0.078, outcome: 'Blocked', sub_type: 'Open Play', minute: 42, period: 1, player: 'Álvaro Morata' },
  { x: 109.9, y: 28.0, xg: 0.112, outcome: 'Goal', sub_type: 'Open Play', minute: 46, period: 2, player: 'Nico Williams' },
  { x: 108.8, y: 32.1, xg: 0.246, outcome: 'Off T', sub_type: 'Open Play', minute: 48, period: 2, player: 'Daniel Olmo' },
  { x: 95.8, y: 46.1, xg: 0.025, outcome: 'Blocked', sub_type: 'Open Play', minute: 54, period: 2, player: 'Álvaro Morata' },
  { x: 110.9, y: 51.0, xg: 0.243, outcome: 'Wayward', sub_type: 'Open Play', minute: 54, period: 2, player: 'Álvaro Morata' },
  { x: 97.2, y: 43.4, xg: 0.049, outcome: 'Off T', sub_type: 'Open Play', minute: 55, period: 2, player: 'Nico Williams' },
  { x: 103.5, y: 49.7, xg: 0.162, outcome: 'Saved', sub_type: 'Open Play', minute: 65, period: 2, player: 'Lamine Yamal' },
  { x: 111.9, y: 43.8, xg: 0.098, outcome: 'Blocked', sub_type: 'Open Play', minute: 66, period: 2, player: 'Aymeric Laporte' },
  { x: 93.3, y: 35.9, xg: 0.033, outcome: 'Off T', sub_type: 'Open Play', minute: 69, period: 2, player: 'Fabián Ruiz' },
  { x: 112.0, y: 24.9, xg: 0.038, outcome: 'Saved', sub_type: 'Open Play', minute: 71, period: 2, player: 'Mikel Oyarzabal' },
  { x: 107.2, y: 50.2, xg: 0.164, outcome: 'Saved', sub_type: 'Open Play', minute: 81, period: 2, player: 'Lamine Yamal' },
  { x: 111.2, y: 36.3, xg: 0.283, outcome: 'Goal', sub_type: 'Open Play', minute: 85, period: 2, player: 'Mikel Oyarzabal' },
]

/** Spain's pressures per 90 over the tournament, on the API's 12 x 8 grid. */
export const PRESSURE_GRID: HeatGrid = {
  cols: 12,
  rows: 8,
  // prettier-ignore
  cells: [
    0.252, 0.503, 1.133, 0.881, 1.51, 2.517, 2.895, 2.769, 2.265, 1.51, 0.881, 0.378,
    0.252, 0.881, 1.007, 1.51, 1.259, 1.259, 2.14, 2.391, 2.391, 2.265, 0.881, 0.881,
    0.755, 1.133, 1.007, 1.384, 0.629, 1.133, 1.51, 1.762, 1.384, 2.265, 3.021, 1.007,
    0.252, 0.881, 1.762, 1.51, 0.755, 2.895, 1.384, 1.762, 0.881, 1.51, 2.895, 1.259,
    0.629, 0.629, 1.636, 0.881, 1.636, 1.007, 0.755, 1.259, 1.133, 2.14, 2.895, 0.503,
    1.636, 1.636, 2.014, 1.384, 1.259, 2.014, 2.391, 2.391, 2.769, 2.895, 1.888, 0.629,
    0.503, 1.007, 1.762, 0.881, 1.007, 1.762, 2.014, 1.636, 1.133, 1.888, 1.259, 0.629,
    0.126, 0.755, 1.007, 1.762, 2.391, 2.265, 3.65, 2.769, 1.384, 1.762, 0.503, 0.503,
  ],
}

/** Spain's 4-2-3-1 in the final: completed open-play passes by position, edges of 7 or more. */
export const NETWORK: PassNetwork = {
  matches: 1,
  nodes: [
    { position: 'Right Center Back', x: 45.4, y: 55.0, count: 80 },
    { position: 'Left Center Back', x: 51.1, y: 21.5, count: 71 },
    { position: 'Left Defensive Midfield', x: 65.7, y: 32.3, count: 53 },
    { position: 'Right Defensive Midfield', x: 62.4, y: 34.0, count: 49 },
    { position: 'Right Back', x: 69.1, y: 70.5, count: 46 },
    { position: 'Left Wing', x: 80.2, y: 24.5, count: 37 },
    { position: 'Left Back', x: 69.7, y: 11.1, count: 33 },
    { position: 'Goalkeeper', x: 12.6, y: 41.0, count: 30 },
    { position: 'Center Attacking Midfield', x: 75.3, y: 35.8, count: 23 },
    { position: 'Right Wing', x: 82.0, y: 61.8, count: 22 },
    { position: 'Center Forward', x: 74.3, y: 34.4, count: 14 },
  ],
  edges: [
    { source: 'Left Center Back', target: 'Right Center Back', count: 28 },
    { source: 'Right Center Back', target: 'Left Center Back', count: 22 },
    { source: 'Right Center Back', target: 'Right Back', count: 21 },
    { source: 'Goalkeeper', target: 'Right Center Back', count: 14 },
    { source: 'Left Center Back', target: 'Left Back', count: 14 },
    { source: 'Right Back', target: 'Right Wing', count: 13 },
    { source: 'Right Defensive Midfield', target: 'Right Center Back', count: 13 },
    { source: 'Goalkeeper', target: 'Left Center Back', count: 12 },
    { source: 'Right Defensive Midfield', target: 'Left Defensive Midfield', count: 12 },
    { source: 'Right Center Back', target: 'Goalkeeper', count: 11 },
    { source: 'Right Defensive Midfield', target: 'Left Center Back', count: 11 },
    { source: 'Left Back', target: 'Left Center Back', count: 9 },
    { source: 'Left Back', target: 'Left Wing', count: 9 },
    { source: 'Right Center Back', target: 'Left Defensive Midfield', count: 9 },
    { source: 'Left Center Back', target: 'Right Defensive Midfield', count: 8 },
    { source: 'Left Defensive Midfield', target: 'Left Center Back', count: 8 },
    { source: 'Left Defensive Midfield', target: 'Right Back', count: 8 },
    { source: 'Right Back', target: 'Right Center Back', count: 8 },
    { source: 'Right Wing', target: 'Right Back', count: 8 },
    { source: 'Center Attacking Midfield', target: 'Right Wing', count: 7 },
    { source: 'Left Back', target: 'Left Defensive Midfield', count: 7 },
    { source: 'Left Center Back', target: 'Left Defensive Midfield', count: 7 },
    { source: 'Left Defensive Midfield', target: 'Left Wing', count: 7 },
    { source: 'Left Defensive Midfield', target: 'Right Center Back', count: 7 },
    { source: 'Left Defensive Midfield', target: 'Right Defensive Midfield', count: 7 },
    { source: 'Left Wing', target: 'Left Back', count: 7 },
  ],
}

/** Spain's final-third entries by lane. Deliberately lopsided: it shows a flipped y-axis at a glance. */
export const ENTRIES: EntryZones = {
  left: { count: 224, pct: 46.5 },
  centre: { count: 94, pct: 19.5 },
  right: { count: 164, pct: 34.0 },
}

/** The final as the replay provider serves it 77 minutes in (session started at minute 76). */
export const LIVE_FINAL: LiveMatch = {
  provider: 'replay',
  match_id: '728aeb4bf0a1',
  competition: 'UEFA Euro 2024',
  kickoff_utc: null,
  status: 'LIVE',
  minute_label: "77'",
  home: { name: 'Spain', short_name: null, score: 1 },
  away: { name: 'England', short_name: null, score: 1 },
  shootout: null,
  incidents: [
    { minute_label: "25'", sort_key: 24.643, kind: 'yellow', side: 'away', player: 'Harry Kane', detail: null },
    { minute_label: "30'", sort_key: 29.952, kind: 'yellow', side: 'home', player: 'Daniel Olmo', detail: null },
    { minute_label: "46'", sort_key: 47.045, kind: 'sub', side: 'home', player: 'Martín Zubimendi', detail: 'for Rodri' },
    { minute_label: "47'", sort_key: 48.211, kind: 'goal', side: 'home', player: 'Nico Williams', detail: null },
    { minute_label: "53'", sort_key: 54.568, kind: 'yellow', side: 'away', player: 'John Stones', detail: null },
    { minute_label: "61'", sort_key: 62.742, kind: 'sub', side: 'away', player: 'Ollie Watkins', detail: 'for Harry Kane' },
    { minute_label: "68'", sort_key: 69.365, kind: 'sub', side: 'home', player: 'Mikel Oyarzabal', detail: 'for Álvaro Morata' },
    { minute_label: "70'", sort_key: 71.935, kind: 'sub', side: 'away', player: 'Cole Palmer', detail: 'for Kobbie Mainoo' },
    { minute_label: "73'", sort_key: 74.189, kind: 'goal', side: 'away', player: 'Cole Palmer', detail: null },
  ],
  has_incidents: true,
  delayed: false,
  stale: false,
  fetched_at: '2026-11-15T22:21:09.894394Z',
  statsbomb_match_id: 3943043,
}

const bundesliga = (match_id: string, home: string, away: string): LiveMatch => ({
  provider: 'openligadb',
  match_id,
  competition: '1. Fußball-Bundesliga 2026/2027',
  kickoff_utc: '2026-11-21T14:30:00Z',
  status: 'SCHEDULED',
  minute_label: null,
  home: { name: home, short_name: null, score: null },
  away: { name: away, short_name: null, score: null },
  shootout: null,
  incidents: [],
  has_incidents: true,
  delayed: false,
  stale: false,
  fetched_at: '2026-11-15T22:17:02.439650Z',
  statsbomb_match_id: null,
})

/** Fixtures as `/api/live/matches` served them on 15 Nov 2026: the replay above and three of OpenLigaDB's for 21 Nov. */
export const LIVE_FIXTURES: LiveMatch[] = [
  LIVE_FINAL,
  bundesliga('83241', '1. FC Union Berlin', 'RB Leipzig'),
  bundesliga('83238', 'Bayer 04 Leverkusen', 'SC Paderborn 07'),
  bundesliga('83242', 'Borussia Mönchengladbach', 'Borussia Dortmund'),
]

/** `/api/live/providers` with no keys set (three of the five). */
export const LIVE_PROVIDERS: ProviderInfo[] = [
  { name: 'replay', label: 'Replay', enabled: true, needs_key: false, capabilities: ['fixtures', 'incidents', 'lineups', 'live_scores', 'positional'], delayed: false, state: 'live', budget: null, note: 'Plays an ingested match as if it were live. No network, no key.' },
  { name: 'openligadb', label: 'OpenLigaDB', enabled: true, needs_key: false, capabilities: ['fixtures', 'incidents', 'live_scores'], delayed: false, state: 'live', budget: { used: 7, limit: 20, window: 'minute' }, note: 'German leagues and cup. Entered by volunteers, so updates can lag.' },
  { name: 'football_data', label: 'football-data.org', enabled: false, needs_key: true, capabilities: ['fixtures', 'live_scores'], delayed: true, state: 'key_needed', budget: { used: 0, limit: 8, window: 'minute' }, note: 'Set FOOTBALL_DATA_TOKEN to add the major leagues (free key).' },
]

/** England's halftime insight in the final: the first half against their six earlier first halves. */
export const ENGLAND_INSIGHT: InsightResponse = {
  available: true,
  reason: null,
  insights: [
    { metric_key: 'pass_share', label: 'Pass share', unit: '%', decimals: 1, now: 31.3025, usual: 60.839, direction: 'down', score: -2.9625, clause: 'They are seeing less of the ball than normal.', text: 'Pass share is 31.3% in this half against a usual 60.8%. They are seeing less of the ball than normal.' },
    { metric_key: 'pressures_p90', label: 'Pressures', unit: 'per 90', decimals: 0, now: 162.61, usual: 101.8887, direction: 'up', score: 2.9247, clause: 'They are applying more pressure than normal.', text: 'Pressures per 90 are 163 in this half against a usual 102. They are applying more pressure than normal.' },
    { metric_key: 'entries_left_pct', label: 'Final-third entries left', unit: '%', decimals: 0, now: 20.0, usual: 39.8773, direction: 'down', score: -2.5969, clause: 'They are attacking down their left less than normal.', text: 'The share of final-third entries down the left is 20% in this half against a usual 40%. They are attacking down their left less than normal.' },
  ],
}

/** What the insight endpoint says for a team's second match of a tournament. */
export const INSIGHT_TOO_EARLY: InsightResponse = { available: true, insights: [], reason: 'Not enough earlier matches to compare.' }

/** The playbook note tagged to F07, as `/api/playbook/P08` serves it. Advice, not data. */
export const PLAYBOOK_P08: PlaybookNote = {
  id: 'P08',
  title: 'Protecting the flank they overload',
  applies_to: ['F07'],
  body: "When an opponent sends most of its attacks down one side, protect that flank with numbers before the ball arrives there. The winger tracks the overlapping full-back all the way, and the nearest central midfielder shifts across so your full-back is never left alone against two. Decide as a team which way to show the ball carrier, inside toward the cover or outside toward the touchline, and hold to it, because a full-back showing one way while the midfielder expects the other is how the overload works. The far-side winger tucks in to keep the middle closed. General coaching guidance, not derived from this opponent's data.",
}

/** `/api/llm/status` in its three states; the model name is the file llama-server loaded. */
export const LLM_READY: LlmStatus = {
  state: 'ready',
  model: 'mistralai_Ministral-3-8B-Instruct-2512-Q4_K_M',
  local: true,
  playbook_notes: 18,
  embedder: 'BAAI/bge-small-en-v1.5',
}
export const LLM_LOADING: LlmStatus = { ...LLM_READY, state: 'loading', model: null }
export const LLM_DOWN: LlmStatus = { ...LLM_READY, state: 'down', model: null }
