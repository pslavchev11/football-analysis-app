export const EN_DASH = '–'

/** 4231 -> "4-2-3-1". Null or 0 (no formation recorded) gives an en dash. */
export function formatFormation(formation: number | null | undefined): string {
  return formation ? String(formation).split('').join('-') : EN_DASH
}

/** A fixed-decimals number; an en dash for null, because the API sends null for a zero denominator. */
export function formatMetric(value: number | null | undefined, decimals: number): string {
  return value == null || !Number.isFinite(value) ? EN_DASH : value.toFixed(decimals)
}

/**
 * Stand-in for a crest. Two or more words (split on spaces and hyphens): first letter of each,
 * at most three. One word: its first three letters. Always uppercase.
 */
export function monogram(name: string): string {
  const words = name.split(/[\s-]+/).filter(Boolean)
  const letters =
    words.length >= 2
      ? words
          .slice(0, 3)
          .map((w) => w[0])
          .join('')
      : (words[0] ?? '').slice(0, 3)
  return letters.toUpperCase()
}

/** "Left Center Back" -> "LCB", "Right Wing" -> "RW", "Goalkeeper" -> "GK". */
export function positionAbbr(position: string): string {
  if (position === 'Goalkeeper') return 'GK'
  return position
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => w[0])
    .join('')
    .toUpperCase()
}
