import { useMemo, useState } from 'react'
import { useMatchShots, useMatchStats } from '../../api/queries'
import type { MatchDetail, MatchShotRow } from '../../api/types'
import { ChartFigure } from '../../components/hub/ChartFigure'
import { Pitch } from '../../components/pitch/Pitch'
import { ShotLayer } from '../../components/pitch/ShotLayer'
import { ShotLegend } from '../../components/pitch/ShotLegend'
import { type Column, DataTable } from '../../components/ui/DataTable'
import { EmptyState } from '../../components/ui/EmptyState'
import { SectionHeading } from '../../components/ui/SectionHeading'
import { Segmented } from '../../components/ui/Segmented'
import { Skeleton, SkeletonRows } from '../../components/ui/Skeleton'
import { Stat, StatRow } from '../../components/ui/Stat'
import { Tag } from '../../components/ui/Tag'
import { EN_DASH, formatMetric } from '../../lib/format'
import { SHOT_OUTCOME_LABELS, type ShotTableRow, shotTableRows, shotTally, toShots } from '../../lib/matchTabs'
import { shotsSummary } from '../../lib/summaries'
import { Loaded } from './shared'

const COLUMNS: Column<ShotTableRow>[] = [
  { id: 'minute', header: 'Min', headerTitle: 'Minute', accessor: (s) => s.order, cell: (s) => s.minuteText, numeric: true, sortable: true, width: '5rem' },
  { id: 'team', header: 'Team', accessor: (s) => s.team, sortable: true, width: '9rem' },
  {
    id: 'player',
    header: 'Player',
    accessor: (s) => s.player,
    sortable: true,
    width: '12rem',
    cell: (s) => (
      <span title={s.player ?? undefined} className="block max-w-48 truncate">
        {s.player ?? EN_DASH}
      </span>
    ),
  },
  { id: 'xg', header: 'xG', headerTitle: 'Expected goals', accessor: (s) => s.xg, cell: (s) => formatMetric(s.xg, 2), numeric: true, sortable: true, width: '4.5rem' },
  {
    id: 'outcome',
    header: 'Outcome',
    accessor: (s) => SHOT_OUTCOME_LABELS[s.result],
    sortable: true,
    width: '8rem',
    cell: (s) => <span className={s.result === 'goal' ? 'font-semibold text-accent' : undefined}>{SHOT_OUTCOME_LABELS[s.result]}</span>,
  },
  { id: 'situation', header: 'Situation', accessor: (s) => s.situation, sortable: true, width: '7rem' },
  { id: 'body', header: 'Body part', accessor: (s) => s.body_part, cell: (s) => s.body_part ?? EN_DASH, sortable: true, width: '7rem' },
  {
    id: 'big',
    header: 'Big chance',
    accessor: (s) => (s.big_chance ? 1 : 0),
    cell: (s) => (s.big_chance ? <Tag tone="strong">Big chance</Tag> : null),
    sortable: true,
  },
]

function TeamShots({ name, shots }: { name: string; shots: MatchShotRow[] }) {
  const tally = shotTally(shots)
  const summary = shotsSummary(shots, 'shots').replace(' in this sample', '')
  return (
    <ChartFigure title={`${name} shots`} summary={summary} chartName="match_shots">
      <div className="mb-3">
        <StatRow>
          <Stat value={tally.shots} label="Shots" />
          <Stat value={tally.onTarget} label="On target" />
          <Stat value={tally.bigChances} label="Big chances" />
          <Stat value={tally.npxg.toFixed(2)} label="Non-penalty xG" />
        </StatRow>
      </div>
      <div className="max-w-md">
        <Pitch half="attacking" aria-label={`${name} shots, attacking half. ${summary}`}>
          <ShotLayer shots={toShots(shots)} colorBy="outcome" />
        </Pitch>
      </div>
    </ChartFigure>
  )
}

type Filter = 'all' | 'home' | 'away'

/** Both shot maps coloured by outcome, then every shot in a table. */
export default function ChancesTab({ match }: { match: MatchDetail }) {
  const shots = useMatchShots(match.match_id)
  const threshold = useMatchStats(match.match_id).data?.big_chance_xg
  const [filter, setFilter] = useState<Filter>('all')
  const names = useMemo(
    () =>
      new Map([
        [match.home.id, match.home.name],
        [match.away.id, match.away.name],
      ]),
    [match],
  )

  return (
    <Loaded
      query={shots}
      skeleton={
        <>
          <div className="grid desk:grid-cols-2">
            {[0, 1].map((i) => (
              <div key={i} className="p-3">
                <Skeleton className="mb-3 h-12 w-64" />
                <Skeleton className="aspect-[62/84] w-full max-w-md" />
              </div>
            ))}
          </div>
          <SkeletonRows count={8} />
        </>
      }
    >
      {(data) => {
        const rows = shotTableRows(data, names)
        const shown = filter === 'all' ? rows : rows.filter((r) => r.team_id === match[filter].id)
        return (
          <>
            <div className="grid border-b border-line desk:grid-cols-2">
              <TeamShots name={match.home.name} shots={data.filter((s) => s.team_id === match.home.id)} />
              <TeamShots name={match.away.name} shots={data.filter((s) => s.team_id === match.away.id)} />
            </div>
            <div className="border-b border-line px-3 py-2">
              <ShotLegend />
              <p className="mt-1 max-w-prose text-xs text-pretty text-ink-3">
                Both teams attack to the right.
                {threshold != null && ` A big chance is a shot worth at least ${threshold.toFixed(2)} xG, penalties included: the event data has no big-chance tag.`}
              </p>
            </div>
            <SectionHeading>All shots</SectionHeading>
            <div className="px-3 py-2">
              <Segmented
                label="Team"
                value={filter}
                onChange={setFilter}
                options={[
                  { value: 'all', label: 'Both teams' },
                  { value: 'home', label: match.home.name },
                  { value: 'away', label: match.away.name },
                ]}
              />
            </div>
            {shown.length === 0 ? (
              <EmptyState message={data.length === 0 ? 'No shots in this match.' : 'No shots by this team.'} />
            ) : (
              <DataTable
                caption={`Shots, ${filter === 'all' ? 'both teams' : match[filter].name}`}
                columns={COLUMNS}
                rows={shown}
                getRowId={(s) => s.order}
                initialSort={{ id: 'minute', direction: 'asc' }}
                stickyFirstColumn
              />
            )}
          </>
        )
      }}
    </Loaded>
  )
}
