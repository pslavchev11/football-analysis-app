import { describe, expect, it } from 'vitest'
import type { MatchShotRow, MatchTeamPressing, MatchTeamStats } from '../api/types'
import {
  boxScoreSpecs,
  comparisonRows,
  minutesText,
  pressingSpecs,
  resolveMatchTab,
  sharedMax,
  shotOutcome,
  shotSituation,
  shotTableRows,
  shotTally,
  tacklesInterceptions,
  thirdShares,
  thirdsSummary,
  toShots,
} from './matchTabs'

// Real values from /api/matches/3943043/* (the Euro 2024 final, Spain 2–1 England).
const SPAIN_STATS: MatchTeamStats = {
  side: 'home',
  team: { id: 772, name: 'Spain' },
  goals: 2,
  xg: 1.7917,
  npxg: 1.7917,
  shots: 16,
  shots_on_target: 6,
  penalties: 0,
  big_chances: 0,
  passes: 592,
  passes_completed: 518,
  pass_accuracy: 87.5,
  pass_share: 64.7,
}
const ENGLAND_STATS: MatchTeamStats = {
  ...SPAIN_STATS,
  side: 'away',
  team: { id: 768, name: 'England' },
  goals: 1,
  xg: 0.7264,
  npxg: 0.7264,
  shots: 9,
  shots_on_target: 3,
  passes: 323,
  passes_completed: 254,
  pass_accuracy: 78.64,
  pass_share: 35.3,
}

const shot = (over: Partial<MatchShotRow>): MatchShotRow => ({
  x: 110,
  y: 40,
  xg: 0.1,
  outcome: 'Saved',
  sub_type: 'Open Play',
  minute: 10,
  period: 1,
  player: 'A Player',
  player_id: 1,
  team_id: 772,
  match_id: 3943043,
  set_piece: false,
  body_part: 'Right Foot',
  play_pattern: 'Regular Play',
  on_target: true,
  big_chance: false,
  ...over,
})

describe('resolveMatchTab', () => {
  it('maps known segments and falls back to overview', () => {
    expect(resolveMatchTab('players')).toBe('players')
    expect(resolveMatchTab(' Pressing ')).toBe('pressing')
    expect(resolveMatchTab(undefined)).toBe('overview')
    expect(resolveMatchTab('report')).toBe('overview')
  })
})

describe('shotOutcome', () => {
  it('groups every StatsBomb outcome', () => {
    expect(shotOutcome('Goal')).toBe('goal')
    expect(shotOutcome('Saved')).toBe('saved')
    expect(shotOutcome('Saved to Post')).toBe('saved')
    expect(shotOutcome('Blocked')).toBe('blocked')
    for (const off of ['Off T', 'Wayward', 'Post', 'Saved Off Target', null, undefined]) expect(shotOutcome(off)).toBe('off')
  })
})

describe('shotTally', () => {
  it('counts with the API flags and sums xG', () => {
    const t = shotTally([
      shot({ outcome: 'Goal', xg: 0.42, big_chance: true }),
      shot({ outcome: 'Blocked', on_target: false, xg: 0.05 }),
      shot({ outcome: 'Off T', on_target: false, sub_type: 'Penalty', xg: 0.7835, big_chance: true }),
    ])
    expect(t).toEqual({ shots: 3, onTarget: 1, goals: 1, xg: expect.closeTo(1.2535, 6), npxg: expect.closeTo(0.47, 6), bigChances: 2, penalties: 1 })
  })
  it('is all zeros for no shots', () => {
    expect(shotTally([])).toEqual({ shots: 0, onTarget: 0, goals: 0, xg: 0, npxg: 0, bigChances: 0, penalties: 0 })
  })
})

describe('shotSituation and shotTableRows', () => {
  it('puts penalties before the set-piece flag', () => {
    expect(shotSituation({ sub_type: 'Penalty', set_piece: false })).toBe('Penalty')
    expect(shotSituation({ sub_type: 'Free Kick', set_piece: true })).toBe('Set piece')
    expect(shotSituation({ sub_type: 'Open Play', set_piece: false })).toBe('Open play')
  })
  it('keeps match order and writes stoppage time as the scoreboard does', () => {
    const rows = shotTableRows(
      [shot({ period: 1, minute: 46 }), shot({ period: 2, minute: 46, team_id: 768 })],
      new Map([
        [772, 'Spain'],
        [768, 'England'],
      ]),
    )
    expect(rows.map((r) => [r.order, r.minuteText, r.team])).toEqual([
      [0, "45+2'", 'Spain'],
      [1, "47'", 'England'],
    ])
    expect(rows[0].result).toBe('saved')
  })
})

describe('comparisonRows', () => {
  it('builds the box score and leaves out non-penalty xG when nobody took a penalty', () => {
    const rows = comparisonRows(SPAIN_STATS, ENGLAND_STATS, boxScoreSpecs(0.3))
    expect(rows.map((r) => r.key)).toEqual(['xg', 'shots', 'shots_on_target', 'big_chances', 'passes', 'pass_accuracy', 'pass_share'])
    expect(rows[0]).toMatchObject({ label: 'xG', left: 1.7917, right: 0.7264, decimals: 2 })
    expect(rows.find((r) => r.key === 'big_chances')?.unit).toBe('xG ≥ 0.30')
    expect(rows.find((r) => r.key === 'pass_share')?.label).toBe('Pass share')
  })
  it('shows non-penalty xG once either side took a penalty', () => {
    const rows = comparisonRows(SPAIN_STATS, { ...ENGLAND_STATS, penalties: 1, xg: 1.51, npxg: 0.7264 }, boxScoreSpecs(0.3))
    expect(rows.find((r) => r.key === 'npxg')).toMatchObject({ left: 1.7917, right: 0.7264 })
  })
  it('keeps a metric with one null side and drops one with two', () => {
    const noPasses = { ...ENGLAND_STATS, passes: 0, passes_completed: 0, pass_accuracy: null }
    expect(comparisonRows(SPAIN_STATS, noPasses, boxScoreSpecs(0.3)).find((r) => r.key === 'pass_accuracy')).toMatchObject({ left: 87.5, right: null })
    const both = comparisonRows({ ...SPAIN_STATS, pass_accuracy: null }, noPasses, boxScoreSpecs(0.3))
    expect(both.some((r) => r.key === 'pass_accuracy')).toBe(false)
  })
  it('builds the pressing rows with the window in the label', () => {
    const team = { ppda: null, pressures: 0, successful_pressures: 0, pressure_success_pct: null, counterpressures: 0, regains: 0, high_regains: 0 } as MatchTeamPressing
    const rows = comparisonRows(team, team, pressingSpecs(5))
    expect(rows.map((r) => r.key)).not.toContain('ppda')
    expect(rows.map((r) => r.key)).not.toContain('pressure_success_pct')
    expect(rows.find((r) => r.key === 'successful_pressures')?.unit).toBe('ball won within 5s')
  })
})

describe('thirds', () => {
  it('shares out counts and describes them', () => {
    const spain = { defensive: 53, middle: 53, final: 56 }
    const shares = thirdShares(spain)
    expect(shares.final).toBeCloseTo(34.57, 2)
    expect((shares.defensive ?? 0) + (shares.middle ?? 0) + (shares.final ?? 0)).toBeCloseTo(100, 9)
    expect(thirdsSummary(spain, 'pressures')).toBe('162 pressures: 33% in their defensive third, 33% in the middle, 35% in the final third.')
  })
  it('gives nulls and says so when there is nothing', () => {
    const none = { defensive: 0, middle: 0, final: 0 }
    expect(thirdShares(none)).toEqual({ defensive: null, middle: null, final: null })
    expect(thirdsSummary(none, 'regains')).toBe('No regains recorded.')
  })
  it('says how many have no location when the total is larger', () => {
    const spain = { defensive: 53, middle: 53, final: 56 }
    expect(thirdsSummary(spain, 'pressures', 162)).not.toContain('no recorded location')
    expect(thirdsSummary(spain, 'pressures', 164)).toBe(
      '164 pressures: 33% in their defensive third, 33% in the middle, 35% in the final third. 2 have no recorded location.',
    )
    expect(thirdsSummary({ defensive: 0, middle: 0, final: 0 }, 'pressures', 1)).toBe('Pressures: 1, none with a recorded location.')
  })
  it('finds one scale for two grids', () => {
    expect(sharedMax([{ cols: 2, rows: 1, cells: [1, 4] }, { cols: 2, rows: 1, cells: [6, 0] }])).toBe(6)
    expect(sharedMax([])).toBe(0)
  })
})

describe('players', () => {
  it('adds tackles and interceptions, and floors minutes', () => {
    expect(tacklesInterceptions({ tackles: 2, interceptions: 1 })).toBe(3)
    expect(minutesText({ started: true, mins: 96.07 })).toBe("Started, 96'")
    expect(minutesText({ started: false, mins: 22.9 })).toBe("Came on, 22'")
  })
})

describe('toShots', () => {
  it('keeps what the layer draws, period included', () => {
    expect(toShots([shot({ period: 2, minute: 84, outcome: 'Goal', xg: 0.31 })])).toEqual([
      { x: 110, y: 40, xg: 0.31, outcome: 'Goal', sub_type: 'Open Play', minute: 84, period: 2, player: 'A Player' },
    ])
  })
})
