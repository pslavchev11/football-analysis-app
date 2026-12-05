import { useState } from 'react'
import { useMatchPressing } from '../../api/queries'
import type { MatchDetail, MatchTeamPressing } from '../../api/types'
import { ChartFigure } from '../../components/hub/ChartFigure'
import { HeatGridLayer } from '../../components/pitch/HeatGridLayer'
import { Pitch } from '../../components/pitch/Pitch'
import { ThirdsLayer } from '../../components/pitch/ThirdsLayer'
import { ComparisonTable } from '../../components/ui/ComparisonTable'
import { EmptyState } from '../../components/ui/EmptyState'
import { Segmented } from '../../components/ui/Segmented'
import { Skeleton, SkeletonRows } from '../../components/ui/Skeleton'
import { comparisonRows, pressingSpecs, sharedMax, thirdsSummary } from '../../lib/matchTabs'
import { Loaded } from './shared'

type Kind = 'pressures' | 'regains'
type View = 'grid' | 'thirds'

const NOUN: Record<Kind, { one: string; many: string }> = {
  pressures: { one: 'pressure', many: 'pressures' },
  regains: { one: 'regain', many: 'regains' },
}

function TeamPitch({ team, kind, view, max }: { team: MatchTeamPressing; kind: Kind; view: View; max: number }) {
  const thirds = team.thirds[kind]
  const summary = thirdsSummary(thirds, NOUN[kind].many)
  const total = team[kind]
  return (
    <ChartFigure title={`${team.team.name} ${NOUN[kind].many}`} summary={summary} chartName={`match_${kind}`}>
      {total === 0 ? (
        <EmptyState message={`No ${NOUN[kind].many} recorded for ${team.team.name}.`} />
      ) : (
        <div className="mx-auto max-w-xs">
          <Pitch orientation="vertical" aria-label={`${team.team.name} ${NOUN[kind].many} by ${view === 'grid' ? '10-yard cell' : 'third'}. ${summary}`}>
            {view === 'grid' ? (
              <HeatGridLayer
                {...team.grids[kind]}
                max={max}
                format={(v) => `${v} ${v === 1 ? NOUN[kind].one : NOUN[kind].many}`}
              />
            ) : (
              <ThirdsLayer thirds={thirds} />
            )}
          </Pitch>
        </div>
      )}
    </ChartFigure>
  )
}

/** PPDA and pressing counts beside both teams' pressures (or regains) on the pitch. */
export default function PressingTab({ match }: { match: MatchDetail }) {
  const pressing = useMatchPressing(match.match_id)
  const [kind, setKind] = useState<Kind>('pressures')
  const [view, setView] = useState<View>('grid')

  return (
    <Loaded
      query={pressing}
      skeleton={
        <div className="grid desk:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <SkeletonRows count={8} />
          <div className="grid grid-cols-2 gap-3 p-3">
            <Skeleton className="aspect-[84/124] w-full" />
            <Skeleton className="aspect-[84/124] w-full" />
          </div>
        </div>
      }
    >
      {(data) => {
        const [home, away] = data.teams
        const max = sharedMax([home.grids[kind], away.grids[kind]])
        return (
          <div className="grid border-b border-line desk:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
            <div className="min-w-0">
              <ComparisonTable title="Pressing" leftName={home.team.name} rightName={away.team.name} rows={comparisonRows(home, away, pressingSpecs(data.window_seconds))} />
              <p className="max-w-prose px-3 py-2 text-xs text-pretty text-ink-3">
                PPDA: the opponent's passes in their own 60% of the pitch per defensive action there; lower means a more aggressive press. A regain is a ball
                recovery, an interception or a won tackle. A pressure is successful when the pressing team wins the ball or starts a possession within{' '}
                {data.window_seconds} seconds.
              </p>
            </div>
            <div className="min-w-0 border-line desk:border-l">
              <div className="flex flex-wrap items-center gap-x-6 gap-y-2 px-3 pt-3">
                <span className="flex items-center gap-2 text-sm text-ink-2">
                  Show
                  <Segmented
                    label="Show"
                    value={kind}
                    onChange={setKind}
                    options={[
                      { value: 'pressures', label: 'Pressures' },
                      { value: 'regains', label: 'Regains' },
                    ]}
                  />
                </span>
                <span className="flex items-center gap-2 text-sm text-ink-2">
                  View
                  <Segmented
                    label="View"
                    value={view}
                    onChange={setView}
                    options={[
                      { value: 'grid', label: 'Heat map' },
                      { value: 'thirds', label: 'Thirds' },
                    ]}
                  />
                </span>
              </div>
              <div className="grid grid-cols-2">
                <TeamPitch team={home} kind={kind} view={view} max={max} />
                <TeamPitch team={away} kind={kind} view={view} max={max} />
              </div>
              <p className="max-w-prose px-3 pb-3 text-xs text-pretty text-ink-3">
                Each team attacks upwards, so its defensive third is at the bottom. {view === 'grid' ? 'Cells are 10 yards square; both pitches share one scale.' : 'The busiest third is in volt.'}
              </p>
            </div>
          </div>
        )
      }}
    </Loaded>
  )
}
