import { shotOutcome } from '../../lib/matchTabs'
import { toSvg } from '../../lib/pitch'
import { minuteLabel } from '../../lib/time'
import type { Shot } from '../../lib/types'
import { usePitch } from './context'
import { OUTCOME_MARKS } from './marks'

const TONES = {
  accent: { goal: 'fill-accent stroke-accent', miss: 'fill-accent/10 stroke-accent' },
  'series-2': { goal: 'fill-series-2 stroke-series-2', miss: 'fill-series-2/10 stroke-series-2' },
} as const

type ShotLayerProps = {
  shots: Shot[]
  /** `accent` for the scouted team, `series-2` for the other side. Ignored when colouring by outcome. */
  tone?: keyof typeof TONES
  /** `team` (default): goals filled in the tone, others rings. `outcome`: four marks, see OUTCOME_MARKS. */
  colorBy?: 'team' | 'outcome'
  /** Penalties sit on the spot at 0.78 xG and drown the open-play picture, so they are off by default. */
  showPenalties?: boolean
}

function describe(shot: Shot): string {
  const parts = [
    shot.player,
    // Only the event's own period and minute give the scoreboard minute; StatsBomb's counts from 0.
    shot.minute != null && shot.period != null ? minuteLabel(shot.period, shot.minute) : null,
    shot.xg != null ? `xG ${shot.xg.toFixed(2)}` : null,
    shot.outcome,
  ]
  return parts.filter(Boolean).join(', ')
}

/** Shots sized by xG. Goals are filled; everything else is a ring. */
export function ShotLayer({ shots, tone = 'accent', colorBy = 'team', showPenalties = false }: ShotLayerProps) {
  const { orientation } = usePitch()
  const visible = shots.filter((shot) => showPenalties || shot.sub_type !== 'Penalty')
  // Big shots first, so a small one on top of a big one stays visible and hoverable.
  const ordered = [...visible].sort((a, b) => (b.xg ?? 0) - (a.xg ?? 0))
  return (
    <g>
      {ordered.map((shot, i) => {
        const [sx, sy] = toSvg(shot.x, shot.y, orientation)
        const goal = shot.outcome === 'Goal'
        const mark = colorBy === 'outcome' ? OUTCOME_MARKS[shotOutcome(shot.outcome)] : { className: goal ? TONES[tone].goal : TONES[tone].miss }
        return (
          <circle
            key={i}
            cx={sx}
            cy={sy}
            r={0.6 + 2.2 * Math.sqrt(shot.xg ?? 0)}
            strokeWidth={1}
            strokeDasharray={mark.dash}
            vectorEffect="non-scaling-stroke"
            className={mark.className}
          >
            <title>{describe(shot)}</title>
          </circle>
        )
      })}
    </g>
  )
}
