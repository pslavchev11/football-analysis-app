import { scaleLinear } from 'd3-scale'
import { cx } from '../../lib/cx'
import { formatMetric } from '../../lib/format'
import type { Metric } from '../../lib/types'

/** The track spans the mean plus and minus this many standard deviations. */
const RANGE_SD = 2.5
/** From this |z| the value is far enough from the pack to earn the accent. */
const NOTABLE_Z = 1

/**
 * One profile metric: label, value, where it sits in the competition, and its rank.
 * Without a valid baseline (single-club data, fewer than 8 teams) there is no mean or sd, so the
 * track and rank are left out and the row shows the value alone.
 */
export function MetricRow({ metric }: { metric: Metric }) {
  const { label, unit, value, decimals, mean, sd, z, rank, of } = metric
  const hasBaseline = value != null && mean != null && sd != null && sd > 0
  const notable = z != null && Math.abs(z) >= NOTABLE_Z

  let track = null
  if (hasBaseline) {
    const position = scaleLinear()
      .domain([mean - RANGE_SD * sd, mean + RANGE_SD * sd])
      .range([0, 100])
      .clamp(true)
    track = (
      <div
        role="img"
        aria-label={`${formatMetric(value, decimals)} against a competition average of ${formatMetric(mean, decimals)}`}
        className="relative h-4 w-30"
      >
        <div className="absolute inset-x-0 top-1/2 h-px bg-line-strong" />
        <div className="absolute top-1 h-2 w-px bg-ink-3" style={{ left: `${position(mean)}%` }} />
        <div
          className={cx('absolute top-0.5 h-3 w-1.5 -translate-x-1/2 rounded-sm', notable ? 'bg-accent' : 'bg-ink-2')}
          style={{ left: `${position(value)}%` }}
        />
      </div>
    )
  }

  return (
    <div className="grid min-h-9 grid-cols-[minmax(0,1fr)_4.5rem_7.5rem_4.5rem] items-center gap-x-4 border-b border-line px-3">
      <div className="truncate">
        {label} <span className="text-xs text-ink-3">{unit}</span>
      </div>
      <div className={cx('num text-right', notable && 'font-semibold text-accent')}>{formatMetric(value, decimals)}</div>
      <div>{track}</div>
      <div className="num text-right text-xs text-ink-3">{hasBaseline && rank != null && of != null ? `${rank} of ${of}` : ''}</div>
    </div>
  )
}
