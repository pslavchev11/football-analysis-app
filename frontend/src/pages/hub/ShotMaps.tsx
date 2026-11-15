import { useChart } from '../../api/queries'
import type { ShotRow } from '../../api/types'
import { ChartFigure } from '../../components/hub/ChartFigure'
import { Pitch } from '../../components/pitch/Pitch'
import { ShotLayer } from '../../components/pitch/ShotLayer'
import { toDefensiveFrame } from '../../lib/pitch'
import { nonPenalty, shotsSummary } from '../../lib/summaries'
import { useHub } from './context'
import { ChartSlot } from './shared'

/**
 * Conceded shots arrive in the shooter's frame. Flipped, they sit in the half the scouted team
 * defends, and y = 0 is the scouted team's own left, so "they concede down their left" reads right.
 */
function flip(shots: ShotRow[]): ShotRow[] {
  return shots.map((s) => {
    const [x, y] = toDefensiveFrame(s.x, s.y)
    return { ...s, x, y }
  })
}

/** "Shots they take" and "Shots they concede", side by side. `setPieces` keeps set-piece shots only. */
export function ShotMaps({ setPieces = false }: { setPieces?: boolean }) {
  const { teamId, cid, sid, sample, profile, selected } = useHub()
  const taken = useChart('shots', teamId, cid, sid, sample, 'for')
  const conceded = useChart('shots', teamId, cid, sid, sample, 'against')
  const name = profile.team.name ?? 'The team'
  const keep = (shots: ShotRow[]) => (setPieces ? shots.filter((s) => s.set_piece) : shots)
  const what = setPieces ? 'set-piece shots' : 'shots'

  return (
    <div className="grid border-b border-line desk:grid-cols-2">
      <ChartSlot query={taken} aspect="aspect-[62/84]">
        {(data) => {
          const shots = keep(data)
          const summary = shotsSummary(shots, what)
          return (
            <ChartFigure
              title={setPieces ? 'Set-piece shots they take' : 'Shots they take'}
              summary={summary}
              chartName="shots"
              chartParams={{ side: 'for', set_piece: setPieces }}
              selected={selected}
            >
              <div className="max-w-md">
                <Pitch half="attacking" aria-label={`${name} ${what}, attacking half. ${summary}`}>
                  <ShotLayer shots={nonPenalty(shots)} tone="accent" />
                </Pitch>
              </div>
            </ChartFigure>
          )
        }}
      </ChartSlot>
      <ChartSlot query={conceded} aspect="aspect-[62/84]">
        {(data) => {
          const shots = keep(data)
          const summary = shotsSummary(shots, `${what} conceded`)
          return (
            <ChartFigure
              title={setPieces ? 'Set-piece shots they concede' : 'Shots they concede'}
              summary={`${summary} Drawn at the goal ${name} defends.`}
              chartName="shots"
              chartParams={{ side: 'against', set_piece: setPieces }}
              selected={selected}
            >
              <div className="max-w-md">
                <Pitch half="defending" aria-label={`${what} conceded by ${name}, defending half. ${summary}`}>
                  <ShotLayer shots={flip(nonPenalty(shots))} tone="series-2" />
                </Pitch>
              </div>
            </ChartFigure>
          )
        }}
      </ChartSlot>
    </div>
  )
}
