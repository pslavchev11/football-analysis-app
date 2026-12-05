import { cx } from '../../lib/cx'
import { formatMetric } from '../../lib/format'
import { THIRD_KEYS, THIRD_LABELS, thirdShares } from '../../lib/matchTabs'
import { PITCH, rectToSvg, toSvg } from '../../lib/pitch'
import type { Thirds } from '../../lib/types'
import { LABEL_PX, usePitch } from './context'

const BOUNDS = [0, 40, 80, PITCH.length] as const
/**
 * Where each third's label sits: clear of the markings (penalty areas, arcs, centre circle), so
 * the numbers never cross a line. Between the box and the third's edge along the length, and
 * between the touchline and the box across.
 */
const LABEL_AT = { x: [29, 54, 91], y: 13 } as const

type ThirdsLayerProps = {
  /** Counts per third in the acting team's own frame: defensive is x < 40, final is x >= 80. */
  thirds: Thirds
}

/**
 * The pitch split into its three thirds along the length, each with its share and count. The
 * busiest third is the one in accent, as the busiest lane is in ZoneLayer.
 */
export function ThirdsLayer({ thirds }: ThirdsLayerProps) {
  const { orientation, unitsPerPx } = usePitch()
  const shares = thirdShares(thirds)
  const largest = Math.max(...THIRD_KEYS.map((k) => (shares[k] == null ? -Infinity : thirds[k])))
  const line = LABEL_PX.medium * unitsPerPx

  return (
    <g>
      {THIRD_KEYS.map((key, i) => {
        const top = shares[key] != null && thirds[key] === largest
        const [x, y] = toSvg(LABEL_AT.x[i], LABEL_AT.y, orientation)
        return (
          <g key={key}>
            <rect
              {...rectToSvg(BOUNDS[i], 0, BOUNDS[i + 1], PITCH.width, orientation)}
              strokeWidth={1}
              vectorEffect="non-scaling-stroke"
              fillOpacity={top ? 0.22 : 0.06}
              className="fill-accent stroke-pitch-line"
            />
            <text x={x} y={y - line * 0.25} textAnchor="middle" fontSize={line} className={cx('num font-semibold', top ? 'fill-accent' : 'fill-ink')}>
              {shares[key] == null ? formatMetric(null, 0) : `${formatMetric(shares[key], 0)}%`}
            </text>
            <text x={x} y={y + line * 1.05} textAnchor="middle" fontSize={LABEL_PX.small * unitsPerPx} className="num fill-ink-2">
              {thirds[key]}
            </text>
            <text x={x} y={y + line * 2.2} textAnchor="middle" fontSize={LABEL_PX.small * unitsPerPx} className="fill-ink-3">
              {THIRD_LABELS[key]}
            </text>
          </g>
        )
      })}
    </g>
  )
}
