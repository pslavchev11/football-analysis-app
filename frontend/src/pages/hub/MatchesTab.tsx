import { useNavigate } from 'react-router'
import { useTeamMatches } from '../../api/queries'
import type { MatchRow } from '../../api/types'
import { QueryError } from '../../components/hub/QueryError'
import { type Column, DataTable } from '../../components/ui/DataTable'
import { SkeletonRows } from '../../components/ui/Skeleton'
import { TeamBadge } from '../../components/ui/TeamBadge'
import { formatDate } from '../../lib/date'
import { EN_DASH } from '../../lib/format'
import { formatScore, fromSide, resultFor } from '../../lib/match'
import { useHub } from './context'

function columns(teamId: number): Column<MatchRow>[] {
  const opponent = (m: MatchRow) => (m.home.id === teamId ? m.away : m.home)
  return [
    { id: 'date', header: 'Date', accessor: (m) => m.date, cell: (m) => <span className="num">{formatDate(m.date)}</span>, sortable: true, width: '8rem' },
    { id: 'stage', header: 'Stage', accessor: (m) => m.stage ?? null, cell: (m) => m.stage ?? EN_DASH, sortable: true, width: '10rem' },
    {
      id: 'opponent',
      header: 'Opponent',
      accessor: (m) => opponent(m).name,
      sortable: true,
      cell: (m) => {
        const o = opponent(m)
        return (
          <span className="flex min-w-0 items-center gap-2">
            <TeamBadge teamId={o.id} name={o.name} size={20} />
            <span title={o.name} className="truncate">
              {o.name}
            </span>
            <span className="text-xs text-ink-3" title={m.home.id === teamId ? 'Listed first (home)' : 'Listed second (away)'}>
              {m.home.id === teamId ? 'H' : 'A'}
            </span>
          </span>
        )
      },
    },
    { id: 'score', header: 'Score', accessor: (m) => formatScore(fromSide(m, teamId)), numeric: true, width: '9rem' },
    {
      id: 'result',
      header: 'Result',
      accessor: (m) => resultFor(m, teamId)?.letter ?? null,
      cell: (m) => {
        const r = resultFor(m, teamId)
        if (!r) return EN_DASH
        return (
          <span className="num">
            {r.letter}
            {r.note && <span className="text-ink-2"> ({r.note})</span>}
          </span>
        )
      },
      sortable: true,
      width: '7rem',
    },
  ]
}

/** All the team's matches in the competition-season, newest first; the sample control does not filter it. */
export default function MatchesTab() {
  const { teamId, cid, sid, profile } = useHub()
  const navigate = useNavigate()
  const matches = useTeamMatches(teamId, cid, sid)
  if (matches.error) return <QueryError error={matches.error} onRetry={() => void matches.refetch()} />
  if (!matches.data) return <SkeletonRows count={8} />
  return (
    <DataTable
      caption={`${profile.team.name ?? 'Team'} matches`}
      columns={columns(teamId)}
      rows={matches.data}
      getRowId={(m) => m.match_id}
      onRowClick={(m) => navigate(`/match/${m.match_id}`)}
      stickyHeader
    />
  )
}
