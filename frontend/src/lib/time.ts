/**
 * Live fixtures arrive as UTC instants and are shown in the browser's timezone. This is the
 * opposite of StatsBomb match dates (`lib/date.ts`), which are venue-local strings and are never
 * converted. Every function takes an optional IANA timezone so it can be tested away from the
 * machine's own.
 */

const pad = (n: number) => String(n).padStart(2, '0')

type Parts = { year: number; month: number; day: number; hour: number; minute: number; second: number }

function partsIn(instant: Date, timeZone?: string): Parts {
  const format = new Intl.DateTimeFormat('en-GB', {
    timeZone,
    hourCycle: 'h23',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
  const out: Record<string, number> = {}
  for (const part of format.formatToParts(instant)) {
    if (part.type !== 'literal') out[part.type] = Number(part.value)
  }
  return out as Parts
}

/** Minutes the zone is ahead of UTC at that instant (negative west of Greenwich). */
function offsetMinutes(instant: Date, timeZone?: string): number {
  const p = partsIn(instant, timeZone)
  const asUtc = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second)
  return Math.round((asUtc - instant.getTime()) / 60_000)
}

/** The instant a calendar day starts in a zone. */
function startOfDay(year: number, month: number, day: number, timeZone?: string): Date {
  const guess = Date.UTC(year, month - 1, day)
  const first = new Date(guess - offsetMinutes(new Date(guess), timeZone) * 60_000)
  // The offset at the guess can differ from the offset at local midnight on a clock-change day.
  return new Date(guess - offsetMinutes(first, timeZone) * 60_000)
}

function parseDay(day: string): [number, number, number] {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(day)
  if (!match) throw new RangeError(`Not a day: ${day}`)
  return [Number(match[1]), Number(match[2]), Number(match[3])]
}

export const isDay = (value: string | null | undefined): value is string =>
  value != null && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(`${value}T00:00:00Z`))

/** Today's date ("2026-11-15") where the user is, not in UTC. */
export function localDay(now: Date = new Date(), timeZone?: string): string {
  const p = partsIn(now, timeZone)
  return `${p.year}-${pad(p.month)}-${pad(p.day)}`
}

/** A calendar day moved by whole days. Pure date arithmetic: no timezone is involved. */
export function shiftDay(day: string, days: number): string {
  const [y, m, d] = parseDay(day)
  return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10)
}

/**
 * The UTC range `[start, end)` of a local calendar day. A user's "today" spans two UTC dates
 * almost everywhere, and is 23 or 25 hours long when the clocks change.
 */
export function dayRangeUtc(day: string, timeZone?: string): { start: string; end: string } {
  const [y, m, d] = parseDay(day)
  const next = new Date(Date.UTC(y, m - 1, d + 1))
  return {
    start: startOfDay(y, m, d, timeZone).toISOString(),
    end: startOfDay(next.getUTCFullYear(), next.getUTCMonth() + 1, next.getUTCDate(), timeZone).toISOString(),
  }
}

/** "20:30": a UTC instant on the user's clock. Null (kick-off not confirmed) reads "TBC". */
export function formatLocalTime(utc: string | null | undefined, timeZone?: string): string {
  const instant = utc ? new Date(utc) : null
  if (!instant || Number.isNaN(instant.getTime())) return 'TBC'
  const p = partsIn(instant, timeZone)
  return `${pad(p.hour)}:${pad(p.minute)}`
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** "15 Nov, 20:30" on the user's clock, for "last update from" lines. */
export function formatLocalDateTime(utc: string, timeZone?: string): string {
  const p = partsIn(new Date(utc), timeZone)
  return `${p.day} ${MONTHS[p.month - 1]}, ${pad(p.hour)}:${pad(p.minute)}`
}

/** "Sat 15 Nov 2026" for a calendar day. */
export function formatDay(day: string): string {
  const [y, m, d] = parseDay(day)
  const weekday = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][new Date(Date.UTC(y, m - 1, d)).getUTCDay()]
  return `${weekday} ${d} ${MONTHS[m - 1]} ${y}`
}

const PERIOD_END: Record<number, number> = { 1: 45, 2: 90, 3: 105, 4: 120 }

/**
 * The scoreboard minute of an event, from its own period and StatsBomb minute. StatsBomb counts
 * from 0 (46:10 is minute 46), football from 1, and time past the end of a period is written
 * against it: period 1, minute 46 is "45+2'"; period 2, minute 93 is "90+4'".
 */
export function minuteLabel(period: number, minute: number): string {
  const shown = minute + 1
  const end = PERIOD_END[period]
  return end != null && shown > end ? `${end}+${shown - end}'` : `${shown}'`
}
