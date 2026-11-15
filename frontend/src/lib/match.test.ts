import { describe, expect, it } from 'vitest'
import { formatScore, fromSide, resultFor } from './match'

const match = (home: number, away: number, decided_by = 'regular', shootout: { home: number; away: number } | null = null) => ({
  home: { id: 1, score: home },
  away: { id: 2, score: away },
  decided_by,
  shootout,
})

describe('formatScore', () => {
  it('formats regular, extra-time and shootout results', () => {
    expect(formatScore(match(2, 1))).toBe('2–1')
    expect(formatScore(match(1, 1, 'extra_time'))).toBe('1–1 (aet)')
    expect(formatScore(match(0, 0, 'penalties', { home: 3, away: 0 }))).toBe('0–0 (3–0 pens)')
  })
})

describe('resultFor', () => {
  it('reads the result from either side', () => {
    expect(resultFor(match(2, 1), 1)).toEqual({ letter: 'W', note: null })
    expect(resultFor(match(2, 1), 2)).toEqual({ letter: 'L', note: null })
  })

  it('calls a shootout a draw with a note', () => {
    const m = match(1, 1, 'penalties', { home: 5, away: 3 })
    expect(resultFor(m, 1)).toEqual({ letter: 'D', note: 'pens W' })
    expect(resultFor(m, 2)).toEqual({ letter: 'D', note: 'pens L' })
  })
})

describe('fromSide', () => {
  it("puts the team's own score first, shootout included", () => {
    expect(formatScore(fromSide(match(1, 1, 'penalties', { home: 5, away: 3 }), 2))).toBe('1–1 (3–5 pens)')
    expect(formatScore(fromSide(match(2, 1), 2))).toBe('1–2')
  })
})
