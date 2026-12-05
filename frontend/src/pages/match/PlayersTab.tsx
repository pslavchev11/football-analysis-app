import { useState } from 'react'
import { useMatchPlayers, useMatchShots } from '../../api/queries'
import type { MatchDetail, MatchPlayer } from '../../api/types'
import { PlayerCard } from '../../components/match/PlayerCard'
import { type Column, DataTable } from '../../components/ui/DataTable'
import { EmptyState } from '../../components/ui/EmptyState'
import { Segmented } from '../../components/ui/Segmented'
import { SkeletonRows } from '../../components/ui/Skeleton'
import { EN_DASH, formatMetric, positionAbbr } from '../../lib/format'
import { tacklesInterceptions, toShots } from '../../lib/matchTabs'
import { Loaded } from './shared'

const count = (id: string, header: string, headerTitle: string, value: (p: MatchPlayer) => number, width = '4rem'): Column<MatchPlayer> => ({
  id,
  header,
  headerTitle,
  accessor: value,
  numeric: true,
  sortable: true,
  width,
})

const COLUMNS: Column<MatchPlayer>[] = [
  {
    id: 'name',
    header: 'Player',
    accessor: (p) => p.display_name,
    sortable: true,
    width: '12rem',
    cell: (p) => (
      <span title={p.display_name} className="flex max-w-48 items-center gap-2">
        <span className="truncate">{p.display_name}</span>
        {!p.started && <span className="text-xs text-ink-3">sub</span>}
      </span>
    ),
  },
  { id: 'number', header: '#', headerTitle: 'Shirt number', accessor: (p) => p.jersey_number, numeric: true, sortable: true, width: '3.5rem' },
  { id: 'pos', header: 'Pos', headerTitle: 'Position', accessor: (p) => p.position, cell: (p) => (p.position ? positionAbbr(p.position) : EN_DASH), sortable: true, width: '4.5rem' },
  { id: 'mins', header: 'Min', headerTitle: 'Minutes played', accessor: (p) => p.mins, cell: (p) => Math.floor(p.mins), numeric: true, sortable: true, width: '4rem' },
  count('goals', 'G', 'Goals', (p) => p.goals, '3.25rem'),
  count('assists', 'A', 'Assists', (p) => p.assists, '3.25rem'),
  { id: 'xg', header: 'xG', headerTitle: 'Expected goals', accessor: (p) => p.xg, cell: (p) => formatMetric(p.xg, 2), numeric: true, sortable: true, width: '4.5rem' },
  { id: 'xa', header: 'xA', headerTitle: 'Expected assists', accessor: (p) => p.xa, cell: (p) => formatMetric(p.xa, 2), numeric: true, sortable: true, width: '4.5rem' },
  count('kp', 'KP', 'Key passes', (p) => p.key_passes),
  count('prgp', 'PrgP', 'Progressive passes', (p) => p.progressive_passes, '4.5rem'),
  count('prgc', 'PrgC', 'Progressive carries', (p) => p.progressive_carries, '4.5rem'),
  count('prs', 'Prs', 'Pressures', (p) => p.pressures),
  count('tklint', 'Tkl+Int', 'Tackles plus interceptions', tacklesInterceptions, '5.5rem'),
]

type Side = 'home' | 'away'

/** One team's players, sortable; a row opens that player's card under it. */
export default function PlayersTab({ match }: { match: MatchDetail }) {
  const players = useMatchPlayers(match.match_id)
  const shots = useMatchShots(match.match_id)
  const [side, setSide] = useState<Side>('home')
  const [open, setOpen] = useState<number | null>(null)

  return (
    <>
      <div className="flex flex-wrap items-center gap-2 px-3 py-2 text-sm text-ink-2">
        Team
        <Segmented
          label="Team"
          value={side}
          onChange={(next) => {
            setSide(next)
            setOpen(null)
          }}
          options={[
            { value: 'home', label: match.home.name },
            { value: 'away', label: match.away.name },
          ]}
        />
      </div>
      <Loaded query={players} skeleton={<SkeletonRows count={14} />}>
        {(data) => {
          const team = data.teams.find((t) => t.side === side)
          if (!team || team.players.length === 0) return <EmptyState message={`No player data for ${match[side].name} in this match.`} />
          const playerShots = (id: number) => toShots((shots.data ?? []).filter((s) => s.player_id === id))
          return (
            <>
              <DataTable
                caption={`${team.team.name} players`}
                columns={COLUMNS}
                rows={team.players}
                getRowId={(p) => p.player_id}
                initialSort={{ id: 'mins', direction: 'desc' }}
                onRowClick={(p) => setOpen((current) => (current === p.player_id ? null : p.player_id))}
                expandedRowId={open}
                renderExpanded={(p) => <PlayerCard player={p} shots={playerShots(p.player_id)} />}
                stickyHeader
                stickyFirstColumn
                showKey
              />
              <p className="max-w-prose px-3 pb-3 text-xs text-pretty text-ink-3">
                Select a player for their card. Match totals; minutes come from the events, stoppage and extra time included. Progressive: a completed open-play
                pass or a carry that gains at least 10 yards and ends in the opponent's half. Key passes led to a shot. xG includes penalties.
              </p>
            </>
          )
        }}
      </Loaded>
    </>
  )
}
