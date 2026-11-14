import { describe, expect, it } from 'vitest'
import { entriesSummary, pressureSummary, shotsSummary } from './summaries'

describe('summaries', () => {
  it('describes entries by lane', () => {
    const s = entriesSummary({
      left: { count: 93, pct: 46.4 },
      centre: { count: 39, pct: 19.5 },
      right: { count: 68, pct: 34.1 },
    })
    expect(s).toBe('46% of final-third entries come down the left, 20% through the centre, 34% down the right.')
  })

  it('leaves penalties out of shot counts and says so', () => {
    const s = shotsSummary(
      [
        { xg: 0.1, outcome: 'Goal', sub_type: 'Open Play' },
        { xg: 0.78, outcome: 'Goal', sub_type: 'Penalty' },
      ],
      'shots',
    )
    expect(s).toBe('Shots: 1, worth 0.10 xG, 1 goal. Penalties not shown (1).')
    expect(shotsSummary([], 'shots')).toBe('No shots in this sample. Penalties not shown.')
  })

  it('totals pressures and the final-third share from the grid', () => {
    const cells = Array.from({ length: 96 }, (_, i) => (i % 12 >= 8 ? 1 : 0))
    expect(pressureSummary({ cols: 12, rows: 8, cells })).toBe('32 pressures per 90, 100% of them in the final third.')
  })
})
