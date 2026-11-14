import { cx } from '../../lib/cx'
import { formatMetric } from '../../lib/format'
import { LANES, PITCH, rectToSvg, toSvg } from '../../lib/pitch'
import { LABEL_PX, usePitch } from './context'

/** Where the final third starts. */
const FINAL_THIRD_X = 80

const LANE_NAMES = ['Left', 'Centre', 'Right'] as const

type ZoneLayerProps = {
  /** Share of final-third entries per lane, in percent, from the attacking team's own view. */
  left: number | null
  centre: number | null
  right: number | null
}

/**
 * The three lanes of the final third, each with its share of entries. The largest lane is the
 * one in accent. "Left" is the attacking team's left: the top of a horizontal pitch, the left of
 * a vertical one.
 */
export function ZoneLayer({ left, centre, right }: ZoneLayerProps) {
  const { orientation, unitsPerPx } = usePitch()
  const values = [left, centre, right]
  const largest = Math.max(...values.map((v) => v ?? -Infinity))
  const line = LABEL_PX.medium * unitsPerPx

  return (
    <g>
      {values.map((value, i) => {
        const top = value != null && value === largest
        const [x, y] = toSvg((FINAL_THIRD_X + PITCH.length) / 2, (LANES[i] + LANES[i + 1]) / 2, orientation)
        return (
          <g key={LANE_NAMES[i]}>
            <rect
              {...rectToSvg(FINAL_THIRD_X, LANES[i], PITCH.length, LANES[i + 1], orientation)}
              strokeWidth={1}
              vectorEffect="non-scaling-stroke"
              fillOpacity={top ? 0.22 : 0.06}
              className="fill-accent stroke-pitch-line"
            />
            <text
              x={x}
              y={y}
              textAnchor="middle"
              fontSize={line}
              className={cx('num font-semibold', top ? 'fill-accent' : 'fill-ink')}
            >
              {value == null ? formatMetric(null, 1) : `${formatMetric(value, 1)}%`}
            </text>
            <text x={x} y={y + line * 1.25} textAnchor="middle" fontSize={LABEL_PX.small * unitsPerPx} className="fill-ink-2">
              {LANE_NAMES[i]}
            </text>
          </g>
        )
      })}
    </g>
  )
}
