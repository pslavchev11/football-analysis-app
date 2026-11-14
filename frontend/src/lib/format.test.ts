import { describe, expect, it } from 'vitest'
import { EN_DASH, formatFormation, formatMetric, monogram, positionAbbr } from './format'

describe('formatFormation', () => {
  it('separates the lines with hyphens', () => {
    expect(formatFormation(4231)).toBe('4-2-3-1')
    expect(formatFormation(41212)).toBe('4-1-2-1-2')
  })

  it('gives an en dash for null', () => {
    expect(formatFormation(null)).toBe(EN_DASH)
  })
})

describe('formatMetric', () => {
  it('fixes the decimals', () => {
    expect(formatMetric(11.037, 1)).toBe('11.0')
    expect(formatMetric(47.06, 0)).toBe('47')
  })

  it('gives an en dash for null and never prints NaN', () => {
    expect(formatMetric(null, 2)).toBe(EN_DASH)
    expect(formatMetric(Number.NaN, 2)).toBe(EN_DASH)
  })

  it('keeps a real zero', () => {
    expect(formatMetric(0, 1)).toBe('0.0')
  })
})

describe('monogram', () => {
  it('takes three letters of a one-word name', () => {
    expect(monogram('Spain')).toBe('SPA')
  })

  it('takes the initials of several words, at most three', () => {
    expect(monogram('Bayer Leverkusen')).toBe('BL')
    expect(monogram('Paris Saint-Germain')).toBe('PSG')
    expect(monogram('West Bromwich Albion Football Club')).toBe('WBA')
  })
})

describe('positionAbbr', () => {
  it('abbreviates StatsBomb position names', () => {
    expect(positionAbbr('Left Center Back')).toBe('LCB')
    expect(positionAbbr('Right Wing')).toBe('RW')
    expect(positionAbbr('Goalkeeper')).toBe('GK')
    expect(positionAbbr('Center Defensive Midfield')).toBe('CDM')
    expect(positionAbbr('Right Wing Back')).toBe('RWB')
  })

  it('falls back to initials for names outside the map', () => {
    expect(positionAbbr('Left Inverted Wing Back')).toBe('LIWB')
  })
})
