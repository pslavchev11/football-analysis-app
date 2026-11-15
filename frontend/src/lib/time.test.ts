import { describe, expect, it } from 'vitest'
import { dayRangeUtc, formatDay, formatLocalDateTime, formatLocalTime, isDay, localDay, minuteLabel, shiftDay } from './time'

const LA = 'America/Los_Angeles'
const TOKYO = 'Asia/Tokyo'

describe('dayRangeUtc', () => {
  it('turns a Los Angeles day into the UTC range it covers', () => {
    // PST is UTC-8: 15 November starts at 08:00 UTC and ends at 08:00 UTC on the 16th.
    expect(dayRangeUtc('2026-11-15', LA)).toEqual({ start: '2026-11-15T08:00:00.000Z', end: '2026-11-16T08:00:00.000Z' })
  })

  it('turns a Tokyo day into the UTC range it covers', () => {
    // JST is UTC+9: 15 November starts at 15:00 UTC on the 14th.
    expect(dayRangeUtc('2026-11-15', TOKYO)).toEqual({ start: '2026-11-14T15:00:00.000Z', end: '2026-11-15T15:00:00.000Z' })
  })

  it('gives a 23-hour and a 25-hour day when the clocks change', () => {
    const hours = (day: string) => {
      const { start, end } = dayRangeUtc(day, LA)
      return (Date.parse(end) - Date.parse(start)) / 3_600_000
    }
    expect(hours('2026-03-08')).toBe(23)
    expect(hours('2026-11-01')).toBe(25)
    expect(dayRangeUtc('2026-11-01', LA).start).toBe('2026-11-01T07:00:00.000Z') // still PDT at midnight
  })

  it('uses the machine timezone by default (the test run sets it to Los Angeles)', () => {
    expect(dayRangeUtc('2026-11-15')).toEqual(dayRangeUtc('2026-11-15', LA))
  })

  it('crosses month and year ends', () => {
    expect(dayRangeUtc('2026-12-31', 'UTC')).toEqual({ start: '2026-12-31T00:00:00.000Z', end: '2027-01-01T00:00:00.000Z' })
  })
})

describe('localDay', () => {
  it('is the date where the user is, which is not always the UTC date', () => {
    const lateEvening = new Date('2026-11-16T03:00:00Z')
    expect(localDay(lateEvening, LA)).toBe('2026-11-15')
    expect(localDay(lateEvening, TOKYO)).toBe('2026-11-16')
  })
})

describe('shiftDay', () => {
  it('moves by whole days across month ends', () => {
    expect(shiftDay('2026-11-30', 1)).toBe('2026-12-01')
    expect(shiftDay('2026-03-01', -1)).toBe('2026-02-28')
    expect(shiftDay('2026-11-15', 0)).toBe('2026-11-15')
  })
})

describe('isDay', () => {
  it('accepts only real calendar days', () => {
    expect(isDay('2026-11-15')).toBe(true)
    expect(isDay('2026-13-40')).toBe(false)
    expect(isDay('today')).toBe(false)
    expect(isDay(null)).toBe(false)
  })
})

describe('formatting', () => {
  it('shows a UTC kick-off on the local clock', () => {
    expect(formatLocalTime('2026-11-20T19:30:00Z', LA)).toBe('11:30')
    expect(formatLocalTime('2026-11-20T19:30:00Z', TOKYO)).toBe('04:30')
    expect(formatLocalTime('2026-11-20T19:30:00Z', 'Europe/Berlin')).toBe('20:30')
  })

  it('says TBC when the kick-off is not confirmed', () => {
    expect(formatLocalTime(null)).toBe('TBC')
    expect(formatLocalTime('not a date')).toBe('TBC')
  })

  it('formats an update time and a day', () => {
    expect(formatLocalDateTime('2026-11-20T19:30:00Z', TOKYO)).toBe('21 Nov, 04:30')
    expect(formatDay('2026-11-15')).toBe('Sun 15 Nov 2026')
  })
})

describe('minuteLabel', () => {
  it('counts from 1 inside a period', () => {
    expect(minuteLabel(1, 9)).toBe("10'")
    expect(minuteLabel(2, 46)).toBe("47'")
  })

  it('writes stoppage time against the end of the period', () => {
    expect(minuteLabel(1, 46)).toBe("45+2'")
    expect(minuteLabel(2, 93)).toBe("90+4'")
    expect(minuteLabel(3, 105)).toBe("105+1'")
    expect(minuteLabel(4, 121)).toBe("120+2'")
  })
})
