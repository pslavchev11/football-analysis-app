import type { CSSProperties } from 'react'
import { cx } from '../../lib/cx'
import { monogram } from '../../lib/format'

const SIZES = {
  20: 'size-5 text-xs',
  28: 'size-7 text-xs',
  40: 'size-10 text-base',
} as const

type TeamBadgeProps = {
  teamId: number
  name: string
  size?: keyof typeof SIZES
}

/**
 * A monogram on a hue derived from the team id. It stands in for a crest: the data has none and
 * crests are trademarks. Decorative next to a team name, so it is hidden from assistive tech.
 */
export function TeamBadge({ teamId, name, size = 28 }: TeamBadgeProps) {
  const hue = (teamId * 47) % 360
  return (
    <span
      aria-hidden
      title={name}
      style={{ '--team-hue': hue } as CSSProperties}
      className={cx('team-hue display inline-flex shrink-0 items-center justify-center rounded-sm text-ink', SIZES[size])}
    >
      {monogram(name)}
    </span>
  )
}
