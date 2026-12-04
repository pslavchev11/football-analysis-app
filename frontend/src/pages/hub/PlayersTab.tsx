import { usePlayers } from '../../api/queries'
import type { PlayerRow } from '../../api/types'
import { QueryError } from '../../components/hub/QueryError'
import { AttributeCell } from '../../components/ui/AttributeCell'
import { type Column, DataTable } from '../../components/ui/DataTable'
import { SkeletonRows } from '../../components/ui/Skeleton'
import { formatMetric } from '../../lib/format'
import { ATTRIBUTE_KEYS, ATTRIBUTE_LABELS, ATTRIBUTE_SHORT } from '../../lib/types'
import { useHub } from './context'
import { TabFindings } from './shared'

const COLUMNS: Column<PlayerRow>[] = [
  { id: 'number', header: '#', headerTitle: 'Shirt number', accessor: (p) => p.jersey_number, numeric: true, sortable: true, width: '3.5rem' },
  {
    id: 'name',
    header: 'Player',
    accessor: (p) => p.display_name,
    sortable: true,
    width: '13rem',
    cell: (p) => (
      <span title={p.display_name} className="block max-w-52 truncate">
        {p.display_name}
      </span>
    ),
  },
  { id: 'group', header: 'Pos', headerTitle: 'Position group', accessor: (p) => p.position_group, sortable: true, width: '4rem' },
  { id: 'mp', header: 'MP', headerTitle: 'Matches played', accessor: (p) => p.matches, numeric: true, sortable: true, width: '3.5rem' },
  { id: 'starts', header: 'GS', headerTitle: 'Starts', accessor: (p) => p.starts, numeric: true, sortable: true, width: '3.5rem' },
  { id: 'mins', header: 'Min', headerTitle: 'Minutes', accessor: (p) => p.mins, cell: (p) => Math.round(p.mins), numeric: true, sortable: true, width: '4.5rem' },
  {
    id: 'npxg',
    header: 'npxG/90',
    headerTitle: 'Non-penalty xG per 90',
    accessor: (p) => p.per90.npxg,
    cell: (p) => formatMetric(p.per90.npxg, 2),
    numeric: true,
    sortable: true,
    width: '6rem',
  },
  {
    id: 'xa',
    header: 'xA/90',
    headerTitle: 'Expected assists per 90',
    accessor: (p) => p.per90.xa,
    cell: (p) => formatMetric(p.per90.xa, 2),
    numeric: true,
    sortable: true,
    width: '5.5rem',
  },
  ...ATTRIBUTE_KEYS.map(
    (key): Column<PlayerRow> => ({
      id: key,
      header: ATTRIBUTE_SHORT[key],
      headerTitle: ATTRIBUTE_LABELS[key],
      accessor: (p) => p.attributes?.[key] ?? null,
      cell: (p) => <AttributeCell value={p.attributes?.[key]} />,
      numeric: true,
      sortable: true,
      width: '3.75rem',
    }),
  ),
]

export default function PlayersTab() {
  const { teamId, cid, sid, sample, profile } = useHub()
  const players = usePlayers(teamId, cid, sid, sample)
  return (
    <>
      <TabFindings tab="players" />
      {players.error ? (
        <QueryError error={players.error} onRetry={() => void players.refetch()} />
      ) : !players.data ? (
        <SkeletonRows count={16} />
      ) : (
        <>
          <DataTable
            caption={`${profile.team.name ?? 'Team'} players`}
            columns={COLUMNS}
            rows={players.data.players}
            getRowId={(p) => p.player_id}
            initialSort={{ id: 'mins', direction: 'desc' }}
            stickyHeader
            stickyFirstColumn
            showKey
          />
          <p className="px-3 py-2 text-xs text-ink-3">
            {players.data.attributes_available
              ? `${players.data.attributes_note} Attributes cover the whole competition-season.`
              : (players.data.attributes_reason ?? players.data.attributes_note)}
          </p>
        </>
      )}
    </>
  )
}
