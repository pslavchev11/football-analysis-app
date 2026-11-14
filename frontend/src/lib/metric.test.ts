import { describe, expect, it } from 'vitest'
import { ordinal, rankPhrase, standing } from './metric'

describe('standing', () => {
  it('is typical inside one standard deviation, whatever the direction', () => {
    expect(standing({ z: 0.99, higher_is: 'better' })).toBe('typical')
    expect(standing({ z: -0.82, higher_is: 'worse' })).toBe('typical')
    expect(standing({ z: null, higher_is: 'better' })).toBe('typical')
  })

  it('reads a high value by what high means', () => {
    expect(standing({ z: 1.35, higher_is: 'better' })).toBe('favourable')
    expect(standing({ z: 3.68, higher_is: 'worse' })).toBe('unfavourable')
  })

  it('reads a low value by what high means', () => {
    expect(standing({ z: -1.23, higher_is: 'better' })).toBe('unfavourable')
    expect(standing({ z: -1.2, higher_is: 'worse' })).toBe('favourable')
  })

  it('never calls a metric with no good side good or bad', () => {
    expect(standing({ z: -1.34, higher_is: 'neutral' })).toBe('unusual')
    expect(standing({ z: 1.35, higher_is: 'neutral' })).toBe('unusual')
  })
})

describe('ordinal', () => {
  it('handles the teens', () => {
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 23, 24].map(ordinal)).toEqual([
      '1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '23rd', '24th',
    ])
  })
})

describe('rankPhrase', () => {
  it('keeps the API rank when higher is better', () => {
    expect(rankPhrase({ rank: 3, of: 24, higher_is: 'better' })).toBe('3rd best of 24')
    expect(rankPhrase({ rank: 1, of: 24, higher_is: 'better' })).toBe('Best of 24')
    expect(rankPhrase({ rank: 23, of: 24, higher_is: 'better' })).toBe('2nd worst of 24')
  })

  it('flips the API rank when higher is worse: Spain, 22nd highest xG against, is 3rd best', () => {
    expect(rankPhrase({ rank: 22, of: 24, higher_is: 'worse' })).toBe('3rd best of 24')
    expect(rankPhrase({ rank: 1, of: 24, higher_is: 'worse' })).toBe('Worst of 24')
  })

  it('says highest or lowest for a metric with no good side', () => {
    expect(rankPhrase({ rank: 22, of: 24, higher_is: 'neutral' })).toBe('3rd lowest of 24')
    expect(rankPhrase({ rank: 3, of: 24, higher_is: 'neutral' })).toBe('3rd highest of 24')
    expect(rankPhrase({ rank: 24, of: 24, higher_is: 'neutral' })).toBe('Lowest of 24')
    expect(rankPhrase({ rank: 10, of: 24, higher_is: 'neutral' })).toBe('10th highest of 24')
  })

  it('is null without a baseline', () => {
    expect(rankPhrase({ rank: null, of: null, higher_is: 'better' })).toBeNull()
    expect(rankPhrase({ higher_is: 'better' })).toBeNull()
  })
})
