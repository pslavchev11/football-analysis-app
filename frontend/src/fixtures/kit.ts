/**
 * Sample data for the /kit page. Every number here is real: it was read from the local API over
 * the ingested Euro 2024 set (competition 55, season 282) and is in the shape the API serves.
 * Do not add invented values; re-read them from the API if the analytics change.
 */
import type { EntryZones, Finding, HeatGrid, Metric, PassNetwork, Player, Shot } from '../lib/types'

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

/** Spain's 16 shots in the final, in Spain's frame. Goals: Williams 46', Oyarzabal 85'. */
export const SHOTS: Shot[] = [
  { x: 115.6, y: 28.4, xg: 0.068, outcome: 'Blocked', sub_type: 'Open Play', minute: 11, player: 'Nico Williams' },
  { x: 112.9, y: 36.2, xg: 0.117, outcome: 'Off T', sub_type: 'Open Play', minute: 12, player: 'Robin Le Normand' },
  { x: 101.2, y: 49.8, xg: 0.048, outcome: 'Saved', sub_type: 'Open Play', minute: 27, player: 'Fabián Ruiz' },
  { x: 95.0, y: 31.2, xg: 0.027, outcome: 'Blocked', sub_type: 'Open Play', minute: 34, player: 'Daniel Olmo' },
  { x: 113.9, y: 30.2, xg: 0.078, outcome: 'Blocked', sub_type: 'Open Play', minute: 42, player: 'Álvaro Morata' },
  { x: 109.9, y: 28.0, xg: 0.112, outcome: 'Goal', sub_type: 'Open Play', minute: 46, player: 'Nico Williams' },
  { x: 108.8, y: 32.1, xg: 0.246, outcome: 'Off T', sub_type: 'Open Play', minute: 48, player: 'Daniel Olmo' },
  { x: 95.8, y: 46.1, xg: 0.025, outcome: 'Blocked', sub_type: 'Open Play', minute: 54, player: 'Álvaro Morata' },
  { x: 110.9, y: 51.0, xg: 0.243, outcome: 'Wayward', sub_type: 'Open Play', minute: 54, player: 'Álvaro Morata' },
  { x: 97.2, y: 43.4, xg: 0.049, outcome: 'Off T', sub_type: 'Open Play', minute: 55, player: 'Nico Williams' },
  { x: 103.5, y: 49.7, xg: 0.162, outcome: 'Saved', sub_type: 'Open Play', minute: 65, player: 'Lamine Yamal' },
  { x: 111.9, y: 43.8, xg: 0.098, outcome: 'Blocked', sub_type: 'Open Play', minute: 66, player: 'Aymeric Laporte' },
  { x: 93.3, y: 35.9, xg: 0.033, outcome: 'Off T', sub_type: 'Open Play', minute: 69, player: 'Fabián Ruiz' },
  { x: 112.0, y: 24.9, xg: 0.038, outcome: 'Saved', sub_type: 'Open Play', minute: 71, player: 'Mikel Oyarzabal' },
  { x: 107.2, y: 50.2, xg: 0.164, outcome: 'Saved', sub_type: 'Open Play', minute: 81, player: 'Lamine Yamal' },
  { x: 111.2, y: 36.3, xg: 0.283, outcome: 'Goal', sub_type: 'Open Play', minute: 85, player: 'Mikel Oyarzabal' },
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
