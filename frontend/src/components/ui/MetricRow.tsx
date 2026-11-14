import { CaretLeft, CaretRight } from '@phosphor-icons/react'
import { scaleLinear } from 'd3-scale'
import { cx } from '../../lib/cx'
import { formatMetric } from '../../lib/format'
import { rankPhrase, type Standing, standing } from '../../lib/metric'
import type { Metric } from '../../lib/types'

/** The track spans the mean plus and minus this many standard deviations. */
const RANGE_SD = 2.5

/**
 * Volt is the scouted team's advantage and nothing else: unusually good is volt, unusually bad is
 * `bad`, and unusual on a metric with no good side is plain bold ink. The rank text beside it says
 * the same thing in words, so the colour is never the only signal.
 */
const TONES: Record<Standing, { value: string; bar: string; caret: string; rank: string }> = {
  favourable: { value: 'font-semibold text-accent', bar: 'bg-accent', caret: 'text-accent', rank: 'text-ink-2' },
  unfavourable: { value: 'font-semibold text-bad', bar: 'bg-bad', caret: 'text-bad', rank: 'text-ink-2' },
  unusual: { value: 'font-semibold text-ink', bar: 'bg-ink', caret: 'text-ink', rank: 'text-ink-2' },
  typical: { value: 'text-ink', bar: 'bg-ink-2', caret: 'text-ink-2', rank: 'text-ink-3' },
}

/**
 * One profile metric: label, value, where it sits in the competition, and its rank in words.
 * Without a valid baseline (single-club data, fewer than 8 teams) there is no mean or sd, so the
 * track and rank are left out and the row shows the value alone.
 */
export function MetricRow({ metric }: { metric: Metric }) {
  const { label, unit, value, decimals, mean, sd, z } = metric
  const hasBaseline = value != null && mean != null && sd != null && sd > 0
  const tone = TONES[standing(metric)]
  const rank = hasBaseline ? rankPhrase(metric) : null

  let track = null
  if (hasBaseline) {
    const position = scaleLinear()
      .domain([mean - RANGE_SD * sd, mean + RANGE_SD * sd])
      .range([0, 100])
      .clamp(true)
    // Past the end of the track the marker becomes a caret: the value is further out than drawn.
    const beyond = z != null && Math.abs(z) > RANGE_SD
    const Beyond = z != null && z > 0 ? CaretRight : CaretLeft
    track = (
      <div
        role="img"
        aria-label={`${formatMetric(value, decimals)} against a competition average of ${formatMetric(mean, decimals)}`}
        className="relative h-4 w-30"
      >
        <div className="absolute inset-x-0 top-1/2 h-px bg-line-strong" />
        <div className="absolute top-1 h-2 w-px bg-ink-3" style={{ left: `${position(mean)}%` }} />
        {beyond ? (
          <Beyond
            size={12}
            weight="fill"
            aria-hidden
            className={cx('absolute top-0.5', tone.caret, z != null && z > 0 ? '-right-1' : '-left-1')}
          />
        ) : (
          <div
            className={cx('absolute top-0.5 h-3 w-1.5 -translate-x-1/2 rounded-sm', tone.bar)}
            style={{ left: `${position(value)}%` }}
          />
        )}
      </div>
    )
  }

  return (
    <div
      className={cx(
        'grid min-h-9 items-center gap-x-3 border-b border-line px-3 py-1.5',
        hasBaseline ? 'grid-cols-[minmax(0,1fr)_4rem_7.5rem_7rem]' : 'grid-cols-[minmax(0,1fr)_4rem]',
      )}
    >
      <div>
        {label} <span className="text-xs text-ink-3">{unit}</span>
      </div>
      <div className={cx('num text-right', tone.value)}>{formatMetric(value, decimals)}</div>
      {hasBaseline && (
        <>
          <div>{track}</div>
          <div className={cx('text-right text-xs whitespace-nowrap', tone.rank)}>{rank}</div>
        </>
      )}
    </div>
  )
}
