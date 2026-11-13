import { cx } from '../../lib/cx'

type LiveDotProps = {
  /** True only while the match is in play. This is the one pulse in the product. */
  live: boolean
  /** Always shown: "Live", "HT", "FT". The dot never carries the state alone. */
  label: string
}

export function LiveDot({ live, label }: LiveDotProps) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink">
      <span aria-hidden className={cx('size-2 rounded-full', live ? 'bg-bad motion-safe:animate-pulse' : 'bg-ink-3')} />
      {label}
    </span>
  )
}
