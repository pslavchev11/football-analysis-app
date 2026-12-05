import type { ReactNode } from 'react'
import { useNavigate, useParams } from 'react-router'
import { useMatch } from '../../api/queries'
import type { MatchDetail } from '../../api/types'
import { QueryError } from '../../components/hub/QueryError'
import { Skeleton, SkeletonRows } from '../../components/ui/Skeleton'
import { Tabs } from '../../components/ui/Tabs'
import { TeamBadge } from '../../components/ui/TeamBadge'
import { formatDate, formatKickOff } from '../../lib/date'
import { EN_DASH } from '../../lib/format'
import { formatScore } from '../../lib/match'
import { MATCH_TABS, type MatchTabId, resolveMatchTab } from '../../lib/matchTabs'
import ChancesTab from './ChancesTab'
import OverviewTab from './OverviewTab'
import PlayersTab from './PlayersTab'
import PressingTab from './PressingTab'

const PANELS: Record<MatchTabId, (props: { match: MatchDetail }) => ReactNode> = {
  overview: OverviewTab,
  pressing: PressingTab,
  chances: ChancesTab,
  players: PlayersTab,
}

/** "1–1 (5–3 pens)": the score large, the qualifier beneath it at body size. */
function ScoreLine({ score }: { score: string }) {
  const [main, qualifier] = score.split(' (')
  return (
    <div className="text-center whitespace-nowrap">
      <div className="num text-3xl text-ink">{main}</div>
      {qualifier && <div className="num text-sm text-ink-2">({qualifier}</div>}
    </div>
  )
}

function Header({ match }: { match: MatchDetail }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3 border-b border-line px-4 py-4">
      <div className="grid min-w-0 flex-1 grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-3 desk:gap-4">
        <div className="flex min-w-0 items-center justify-end gap-3">
          <h1 title={match.home.name} className="display truncate text-xl desk:text-2xl">
            {match.home.name}
          </h1>
          <TeamBadge teamId={match.home.id} name={match.home.name} size={40} />
        </div>
        <ScoreLine score={formatScore(match)} />
        <div className="flex min-w-0 items-center gap-3">
          <TeamBadge teamId={match.away.id} name={match.away.name} size={40} />
          <p title={match.away.name} className="display truncate text-xl desk:text-2xl">
            {match.away.name}
          </p>
        </div>
      </div>
      <p className="text-sm text-ink-2">
        {match.stage ?? EN_DASH} · <span className="num">{formatDate(match.date)}</span> ·{' '}
        <span className="num">{formatKickOff(match.kick_off)}</span> local
        {match.stadium && <> · {match.stadium}</>}
      </p>
    </div>
  )
}

/** `/match/:matchId/:tab?`: the score, then Overview, Pressing, Chances and Players. The tab is in the URL. */
export default function Match() {
  const params = useParams()
  const matchId = Number(params.matchId)
  const tab = resolveMatchTab(params.tab)
  const navigate = useNavigate()
  const match = useMatch(matchId)

  if (match.error) {
    return (
      <QueryError
        error={match.error}
        onRetry={() => void match.refetch()}
        back={{ to: '/', label: 'Back to the competition table' }}
      />
    )
  }

  const Panel = PANELS[tab]
  return (
    <>
      {match.data ? (
        <Header match={match.data} />
      ) : (
        <div role="status" aria-label="Loading match" className="border-b border-line px-4 py-4">
          <Skeleton className="mx-auto h-10 w-96 max-w-full" />
        </div>
      )}
      <Tabs
        items={MATCH_TABS.map(({ id, label }) => ({ id, label }))}
        value={tab}
        onChange={(id) => navigate(`/match/${matchId}${id === 'overview' ? '' : `/${id}`}`)}
        label="Match sections"
      />
      <div role="tabpanel" aria-label={MATCH_TABS.find((t) => t.id === tab)?.label} className="min-w-0">
        {match.data ? <Panel match={match.data} /> : <SkeletonRows count={10} />}
      </div>
    </>
  )
}
