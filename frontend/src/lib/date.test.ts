import { describe, expect, it } from 'vitest'
import { formatDate, formatKickOff } from './date'
import { EN_DASH } from './format'

describe('formatDate', () => {
  it('formats a date-only string from its parts', () => {
    expect(formatDate('2024-07-14')).toBe('14 Jul 2024')
    expect(formatDate('2024-01-01')).toBe('1 Jan 2024')
  })

  it('does not depend on the timezone (the test run sets TZ=America/Los_Angeles)', () => {
    expect(Intl.DateTimeFormat().resolvedOptions().timeZone).toBe('America/Los_Angeles')
    // The trap this guards against: new Date('2024-07-14') is UTC midnight, the 13th in Los Angeles.
    expect(new Date('2024-07-14').getDate()).toBe(13)
    expect(formatDate('2024-07-14')).toBe('14 Jul 2024')
  })

  it('passes through what it cannot parse', () => {
    expect(formatDate('soon')).toBe('soon')
    expect(formatDate(null)).toBe(EN_DASH)
  })
})

describe('formatKickOff', () => {
  it('shows venue-local time as given', () => {
    expect(formatKickOff('19:00:00.000')).toBe('19:00')
    expect(formatKickOff(null)).toBe(EN_DASH)
  })
})
