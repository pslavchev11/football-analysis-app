import { useNavigate, useParams, useSearchParams } from 'react-router'
import { useCompetitions, useCompetitionTable } from '../api/queries'
import type { CatalogueMetric, TableTeam } from '../api/types'
import { BaselineNotice } from '../components/hub/BaselineNotice'
import { QueryError } from '../components/hub/QueryError'
import { PageHeader } from '../components/shell/PageHeader'
import { TopBarActions } from '../components/shell/TopBar'
import { type Column, DataTable } from '../components/ui/DataTable'
import { SkeletonRows } from '../components/ui/Skeleton'
import { TeamBadge } from '../components/ui/TeamBadge'
import { formatMetric } from '../lib/format'
import { competitionTitle } from '../lib/competition'

/**
 * The metric columns, in order; decimals come from the catalogue in the response. `title` says what
 * the abbreviation measures, in the words the column key under the table shows.
 */
const METRIC_COLUMNS: { key: string; header: string; title: string }[] = [
  { key: 'npxg_p90', header: 'npxG/90', title: 'Non-penalty xG per 90' },
  { key: 'npxga_p90', header: 'npxGA/90', title: 'Non-penalty xG conceded per 90' },
  { key: 'ppda', header: 'PPDA', title: 'Opponent passes per defensive action; lower means a harder press' },
  { key: 'field_tilt', header: 'Tilt %', title: 'Field tilt: share of the final-third passes in its matches' },
  { key: 'goal_kick_long_pct', header: 'Long GK %', title: 'Goal kicks played long' },
  { key: 'sp_xg_p90', header: 'SP xG/90', title: 'Set-piece xG per 90' },
]

function columnsFor(metrics: CatalogueMetric[]): Column<TableTeam>[] {
  const byKey = new Map(metrics.map((m) => [m.key, m]))
  const teamName = (t: TableTeam) => t.name ?? `Team ${t.team_id}`
  return [
    {
      id: 'team',
      header: 'Team',
      accessor: teamName,
      sortable: true,
      cell: (t) => (
        <span className="flex min-w-0 items-center gap-2">
          <TeamBadge teamId={t.team_id} name={teamName(t)} size={20} />
          <span title={teamName(t)} className="truncate">
            {teamName(t)}
          </span>
        </span>
      ),
    },
    { id: 'mp', header: 'MP', headerTitle: 'Matches played', accessor: (t) => t.matches, numeric: true, sortable: true, width: '4rem' },
    { id: 'gf', header: 'GF', headerTitle: 'Goals for', accessor: (t) => t.goals, numeric: true, sortable: true, width: '4rem' },
    { id: 'ga', header: 'GA', headerTitle: 'Goals against', accessor: (t) => t.goals_against, numeric: true, sortable: true, width: '4rem' },
    ...METRIC_COLUMNS.flatMap(({ key, header, title }): Column<TableTeam>[] => {
      const metric = byKey.get(key)
      if (!metric) return []
      return [
        {
          id: key,
          header,
          headerTitle: title,
          accessor: (t) => t.values[key] ?? null,
          cell: (t) => formatMetric(t.values[key], metric.decimals),
          numeric: true,
          sortable: true,
          width: '7rem',
        },
      ]
    }),
  ]
}

/** `/c/:cid/:sid`: every team in the competition-season with its key numbers. */
export default function CompetitionTable() {
  const params = useParams()
  const cid = Number(params.cid)
  const sid = Number(params.sid)
  const navigate = useNavigate()
  const [search] = useSearchParams()
  const competitions = useCompetitions()
  const table = useCompetitionTable(cid, sid)
  const competition = competitions.data?.find((c) => c.competition_id === cid && c.season_id === sid)

  const title = competition ? competitionTitle(competition) : 'Competition'
  const meta = competition && (
    <span className="num">
      {table.data?.teams.length ?? competition.n_teams} teams, {competition.n_matches} matches
    </span>
  )

  const switcher = competitions.data && competitions.data.length > 1 && (
    <TopBarActions>
      <label className="flex items-center gap-2 text-sm text-ink-2">
        <span className="sr-only desk:not-sr-only">Competition</span>
        <select
          value={`${cid}/${sid}`}
          onChange={(event) => navigate(`/c/${event.target.value}`)}
          className="h-7 rounded-sm border border-line-strong bg-panel px-2 text-sm text-ink"
        >
          {competitions.data.map((c) => (
            <option key={`${c.competition_id}/${c.season_id}`} value={`${c.competition_id}/${c.season_id}`}>
              {competitionTitle(c)}
            </option>
          ))}
        </select>
      </label>
    </TopBarActions>
  )

  let body
  if (table.error) {
    body = <QueryError error={table.error} onRetry={() => void table.refetch()} back={{ to: '/', label: 'Back to opponents' }} />
  } else if (!table.data) {
    body = <SkeletonRows count={12} />
  } else {
    const valid = table.data.baseline.valid
    // Without a baseline (single-club data) the focus club has the most matches: put it first.
    const initialSort = valid ? { id: 'npxg_p90', direction: 'desc' as const } : { id: 'mp', direction: 'desc' as const }
    body = (
      <>
        {!valid && <BaselineNotice reason={table.data.baseline.reason} />}
        <DataTable
          key={`${cid}/${sid}`}
          caption={`${title}: teams`}
          columns={columnsFor(table.data.metrics)}
          rows={table.data.teams}
          getRowId={(t) => t.team_id}
          initialSort={initialSort}
          onRowClick={(t) => {
            // Changing team keeps the sample but never the selected finding.
            const keep = new URLSearchParams()
            for (const key of ['n', 'venue']) {
              const value = search.get(key)
              if (value) keep.set(key, value)
            }
            const query = keep.toString()
            navigate(`/c/${cid}/${sid}/team/${t.team_id}${query ? `?${query}` : ''}`)
          }}
          stickyHeader
          stickyFirstColumn
          showKey
        />
      </>
    )
  }

  return (
    <>
      {switcher}
      <PageHeader title={title} meta={meta} />
      {body}
    </>
  )
}
