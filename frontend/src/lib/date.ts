import { EN_DASH } from './format'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/**
 * "2024-07-14" -> "14 Jul 2024". Built from the string's parts: `new Date("2024-07-14")` is UTC
 * midnight and reads as 13 July anywhere west of Greenwich.
 */
export function formatDate(iso: string | null | undefined): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '')
  if (!match) return iso ?? EN_DASH
  const month = MONTHS[Number(match[2]) - 1]
  return month ? `${Number(match[3])} ${month} ${match[1]}` : (iso ?? EN_DASH)
}

/** "19:00:00.000" -> "19:00". Venue-local, shown as given and never converted. */
export function formatKickOff(value: string | null | undefined): string {
  const match = /^(\d{2}:\d{2})/.exec(value ?? '')
  return match ? match[1] : EN_DASH
}
