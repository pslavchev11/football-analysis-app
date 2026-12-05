import { useMatchStats, useMatchSummary } from '../../api/queries'
import type { LineupPlayer, MatchDetail, MatchSummary } from '../../api/types'
import { XgTimeline } from '../../components/charts/XgTimeline'
import { ChartFigure } from '../../components/hub/ChartFigure'
import { ComparisonTable } from '../../components/ui/ComparisonTable'
import { Skeleton, SkeletonRows } from '../../components/ui/Skeleton'
import { EN_DASH } from '../../lib/format'
import { boxScoreSpecs, type ComparisonRowData, comparisonRows } from '../../lib/matchTabs'
import { Loaded } from './shared'

/**
 * In a two-team comparison an "against" metric is the other side's own number (Spain's npxG against
 * is England's npxG), so those rows would only repeat the table mirrored.
 */
const MIRRORED = new Set(['npxga_p90', 'sp_xga_p90'])

/** The summary's per-90 metrics as comparison rows: home on the left. */
function rateRows(summary: MatchSummary): ComparisonRowData[] {
  const [home, away] = summary.teams
  const awayByKey = new Map(away.metrics.map((m) => [m.key, m]))
  return home.metrics
    .filter((m) => !MIRRORED.has(m.key))
    .map((m) => ({ key: m.key, label: m.label, unit: m.unit, decimals: m.decimals, left: m.value, right: awayByKey.get(m.key)?.value ?? null }))
    .filter((r) => r.left != null || r.right != null)
}

function Lineup({ title, players }: { title: string; players: LineupPlayer[] }) {
  const starters = players.filter((p) => p.started)
  const subs = players.filter((p) => !p.started)
  const row = (p: LineupPlayer) => (
    <li key={p.player_id} className="grid h-8 grid-cols-[2.5rem_minmax(0,1fr)] items-center border-b border-line px-3">
      <span className="num text-ink-2">{p.jersey_number ?? EN_DASH}</span>
      <span title={p.display_name} className="truncate">
        {p.display_name}
        {p.position && <span className="ml-2 text-xs text-ink-3">{p.position}</span>}
      </span>
    </li>
  )
  return (
    <section aria-label={`${title} line-up`} className="min-w-0">
      <h3 className="truncate border-b border-line px-3 pt-3 pb-1.5 text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">{title}</h3>
      <ul>{starters.map(row)}</ul>
      {subs.length > 0 && (
        <>
          <p className="px-3 pt-3 pb-1 text-xs text-ink-3">Substitutes used</p>
          <ul>{subs.map(row)}</ul>
        </>
      )}
    </section>
  )
}

/** Box score and cumulative xG side by side, then the per-90 comparison and both line-ups. */
export default function OverviewTab({ match }: { match: MatchDetail }) {
  const stats = useMatchStats(match.match_id)
  const summary = useMatchSummary(match.match_id)

  return (
    <>
      <div className="grid border-b border-line desk:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <Loaded query={stats} skeleton={<SkeletonRows count={9} />}>
          {(data) => {
            const [home, away] = data.teams
            return (
              <div>
                <ComparisonTable
                  title="Match stats"
                  leftName={match.home.name}
                  rightName={match.away.name}
                  rows={comparisonRows(home, away, boxScoreSpecs(data.big_chance_xg))}
                />
                <p className="max-w-prose px-3 py-2 text-xs text-pretty text-ink-3">
                  Pass share is each side's share of the match's passes. Possession time is not in the event data, so it is not shown.
                </p>
              </div>
            )
          }}
        </Loaded>
        <div className="min-w-0 border-line desk:border-l">
          <Loaded
            query={summary}
            skeleton={
              <div className="p-3">
                <Skeleton className="mb-2 h-4 w-40" />
                <Skeleton className="h-55 w-full" />
              </div>
            }
          >
            {(data) => {
              const timeline = new Map(data.xg_timeline.map((s) => [s.team_id, s.points]))
              const total = (id: number) => (timeline.get(id)?.at(-1)?.xg_cum ?? 0).toFixed(2)
              return (
                <ChartFigure
                  title="xG timeline"
                  summary={`${match.home.name} ${total(match.home.id)} xG, ${match.away.name} ${total(match.away.id)} xG by the final whistle; penalties included, shootout kicks excluded. Filled dots are goals.`}
                  chartName="xg_timeline"
                >
                  <XgTimeline
                    home={{ teamId: match.home.id, name: match.home.name, points: timeline.get(match.home.id) ?? [] }}
                    away={{ teamId: match.away.id, name: match.away.name, points: timeline.get(match.away.id) ?? [] }}
                    periodEnds={data.period_ends}
                  />
                </ChartFigure>
              )
            }}
          </Loaded>
        </div>
      </div>
      <div className="grid gap-x-6 desk:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Loaded query={summary} skeleton={<SkeletonRows count={12} />}>
          {(data) => <ComparisonTable title="Rates and style" leftName={match.home.name} rightName={match.away.name} rows={rateRows(data)} />}
        </Loaded>
        <div className="grid grid-cols-2 gap-x-4">
          <Lineup title={match.home.name} players={match.lineups.home} />
          <Lineup title={match.away.name} players={match.lineups.away} />
        </div>
      </div>
    </>
  )
}
