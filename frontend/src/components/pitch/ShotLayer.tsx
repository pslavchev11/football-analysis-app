import { toSvg } from '../../lib/pitch'
import type { Shot } from '../../lib/types'
import { usePitch } from './context'

const TONES = {
  accent: { goal: 'fill-accent stroke-accent', miss: 'fill-accent/10 stroke-accent' },
  'series-2': { goal: 'fill-series-2 stroke-series-2', miss: 'fill-series-2/10 stroke-series-2' },
} as const

type ShotLayerProps = {
  shots: Shot[]
  /** `accent` for the scouted team, `series-2` for the other side. */
  tone?: keyof typeof TONES
  /** Penalties sit on the spot at 0.78 xG and drown the open-play picture, so they are off by default. */
  showPenalties?: boolean
}

function describe(shot: Shot): string {
  const parts = [
    shot.player,
    shot.minute != null ? `${shot.minute}'` : null,
    shot.xg != null ? `xG ${shot.xg.toFixed(2)}` : null,
    shot.outcome,
  ]
  return parts.filter(Boolean).join(', ')
}

/** Shots sized by xG. Goals are filled; everything else is a ring. */
export function ShotLayer({ shots, tone = 'accent', showPenalties = false }: ShotLayerProps) {
  const { orientation } = usePitch()
  const visible = shots.filter((shot) => showPenalties || shot.sub_type !== 'Penalty')
  // Big shots first, so a small one on top of a big one stays visible and hoverable.
  const ordered = [...visible].sort((a, b) => (b.xg ?? 0) - (a.xg ?? 0))
  return (
    <g>
      {ordered.map((shot, i) => {
        const [sx, sy] = toSvg(shot.x, shot.y, orientation)
        const goal = shot.outcome === 'Goal'
        return (
          <circle
            key={i}
            cx={sx}
            cy={sy}
            r={0.6 + 2.2 * Math.sqrt(shot.xg ?? 0)}
            strokeWidth={1}
            vectorEffect="non-scaling-stroke"
            className={goal ? TONES[tone].goal : TONES[tone].miss}
          >
            <title>{describe(shot)}</title>
          </circle>
        )
      })}
    </g>
  )
}
