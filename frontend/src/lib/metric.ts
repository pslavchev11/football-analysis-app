import type { Metric } from './types'

/** From this |z| a value is far enough from the pack to be called out. */
export const NOTABLE_Z = 1

/**
 * How a metric reads for the scouted team once its direction is taken into account.
 * `favourable` and `unfavourable` need a direction (`higher_is` better or worse); a metric with no
 * good side (PPDA, field tilt) can only be `unusual`.
 */
export type Standing = 'favourable' | 'unfavourable' | 'unusual' | 'typical'

export function standing(metric: Pick<Metric, 'z' | 'higher_is'>): Standing {
  const { z, higher_is } = metric
  if (z == null || Math.abs(z) < NOTABLE_Z) return 'typical'
  if (higher_is === 'neutral') return 'unusual'
  return z > 0 === (higher_is === 'better') ? 'favourable' : 'unfavourable'
}

/** 1 -> "1st", 2 -> "2nd", 11 -> "11th", 22 -> "22nd". */
export function ordinal(n: number): string {
  const tens = n % 100
  if (tens >= 11 && tens <= 13) return `${n}th`
  return `${n}${['th', 'st', 'nd', 'rd'][n % 10] ?? 'th'}`
}

/**
 * The API ranks every metric with 1 as the highest value, whatever the metric means. A bare
 * "22 of 24" for xG against reads as third worst when it is third best, so the rank is worded with
 * its direction: "3rd best of 24", "2nd worst of 24", or for a metric with no good side
 * "3rd lowest of 24". Counted from the nearer end. Null without a baseline.
 */
export function rankPhrase(metric: Pick<Metric, 'rank' | 'of' | 'higher_is'>): string | null {
  const { rank, of, higher_is } = metric
  if (rank == null || of == null) return null
  const fromTop = higher_is === 'worse' ? of - rank + 1 : rank
  const nearTop = fromTop <= of / 2
  const place = nearTop ? fromTop : of - fromTop + 1
  const word = higher_is === 'neutral' ? (nearTop ? 'highest' : 'lowest') : nearTop ? 'best' : 'worst'
  return place === 1 ? `${word[0].toUpperCase()}${word.slice(1)} of ${of}` : `${ordinal(place)} ${word} of ${of}`
}
