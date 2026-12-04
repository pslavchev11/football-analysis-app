import { useParams } from 'react-router'
import { type MatchShot, useMatch, useMatchShots, useMatchSummary } from '../api/queries'
import type { LineupPlayer, MatchDetail, MatchSummary, Shot } from '../api/types'
import { XgTimeline } from '../components/charts/XgTimeline'
import { ChartFigure } from '../components/hub/ChartFigure'
import { ComparisonBar } from '../components/ui/ComparisonBar'
import { QueryError } from '../components/hub/QueryError'
import { Pitch } from '../components/pitch/Pitch'
import { ShotLayer } from '../components/pitch/ShotLayer'
import { Skeleton, SkeletonRows } from '../components/ui/Skeleton'
import { TeamBadge } from '../components/ui/TeamBadge'
import { formatDate, formatKickOff } from '../lib/date'
import { EN_DASH, formatMetric } from '../lib/format'
import { formatScore } from '../lib/match'
import { nonPenalty, shotsSummary } from '../lib/summaries'

/** Shots of one team as the shot layer wants them: no shootout kicks, names from the line-ups. */
function teamShots(shots: MatchShot[], teamId: number, names: Map<number, string>): Shot[] {
  return shots
    .filter((s) => s.team_id === teamId && s.period < 5 && s.x != null && s.y != null)
    .map((s) => ({
      x: s.x!,
      y: s.y!,
      xg: s.shot_xg,
      outcome: s.outcome ?? '',
      sub_type: s.sub_type,
      minute: s.minute,
      player: s.player_id != null ? (names.get(s.player_id) ?? null) : null,
    }))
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
      <div className="grid min-w-0 flex-1 grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-4">
        <div className="flex min-w-0 items-center justify-end gap-3">
          <h1 title={match.home.name} className="display truncate text-2xl">
            {match.home.name}
          </h1>
          <TeamBadge teamId={match.home.id} name={match.home.name} size={40} />
        </div>
        <ScoreLine score={formatScore(match)} />
        <div className="flex min-w-0 items-center gap-3">
          <TeamBadge teamId={match.away.id} name={match.away.name} size={40} />
          <p title={match.away.name} className="display truncate text-2xl">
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

/**
 * In a two-team comparison an "against" metric is the other side's own number (Spain's npxG against
 * is England's npxG), so those rows would only repeat the table mirrored.
 */
const MIRRORED = new Set(['npxga_p90', 'sp_xga_p90'])

function Comparison({ summary }: { summary: MatchSummary }) {
  const [home, away] = summary.teams
  const awayByKey = new Map(away.metrics.map((m) => [m.key, m]))
  const rows = home.metrics.filter((m) => !MIRRORED.has(m.key))
  return (
    <section aria-label="Team comparison" className="min-w-0">
      <h2 className="border-b border-line px-3 pt-3 pb-1.5 text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">Team comparison</h2>
      <div className="grid h-9 grid-cols-[5rem_minmax(0,1fr)_5rem] items-center border-b border-line px-3 text-xs text-ink-3">
        <span className="truncate" title={home.team.name}>
          {home.team.name}
        </span>
        <span />
        <span className="truncate text-right" title={away.team.name}>
          {away.team.name}
        </span>
      </div>
      {rows.map((m) => {
        const other = awayByKey.get(m.key)
        return (
          <div key={m.key} className="grid min-h-9 grid-cols-[5rem_minmax(0,1fr)_5rem] items-center gap-x-3 border-b border-line px-3 py-1.5">
            <span className="num">{formatMetric(m.value, m.decimals)}</span>
            <span className="min-w-0">
              <span className="block text-center text-sm text-ink-2">
                {m.label} <span className="text-xs text-ink-3">{m.unit}</span>
              </span>
              <ComparisonBar left={m.value} right={other?.value} className="mt-1" />
            </span>
            <span className="num text-right">{formatMetric(other?.value, m.decimals)}</span>
          </div>
        )
      })}
    </section>
  )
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

/** `/match/:matchId`: score, xG timeline, both shot maps, team comparison and line-ups. */
export default function Match() {
  const matchId = Number(useParams().matchId)
  const match = useMatch(matchId)
  const summary = useMatchSummary(matchId)
  const shots = useMatchShots(matchId)

  const error = match.error ?? summary.error ?? shots.error
  if (error) {
    return (
      <QueryError
        error={error}
        onRetry={() => {
          void match.refetch()
          void summary.refetch()
          void shots.refetch()
        }}
        back={{ to: '/', label: 'Back to the competition table' }}
      />
    )
  }
  if (!match.data || !summary.data || !shots.data) {
    return (
      <div role="status" aria-label="Loading">
        <div className="border-b border-line px-4 py-4">
          <Skeleton className="mx-auto h-10 w-96 max-w-full" />
        </div>
        <Skeleton className="m-4 h-55" />
        <SkeletonRows count={10} />
      </div>
    )
  }

  const m = match.data
  const names = new Map([...m.lineups.home, ...m.lineups.away].map((p) => [p.player_id, p.display_name]))
  const timeline = new Map(summary.data.xg_timeline.map((s) => [s.team_id, s.points]))
  const sides = [
    { team: m.home, tone: 'accent' as const, shots: teamShots(shots.data, m.home.id, names) },
    { team: m.away, tone: 'series-2' as const, shots: teamShots(shots.data, m.away.id, names) },
  ]

  return (
    <>
      <Header match={m} />
      <div className="border-b border-line p-3">
        <ChartFigure
          title="Cumulative xG"
          summary={`${m.home.name} ${(timeline.get(m.home.id)?.at(-1)?.xg_cum ?? 0).toFixed(2)} xG, ${m.away.name} ${(timeline.get(m.away.id)?.at(-1)?.xg_cum ?? 0).toFixed(2)} xG, penalties included and shootout kicks excluded.`}
          chartName="xg_timeline"
          className="p-0"
        >
          <XgTimeline
            home={{ teamId: m.home.id, name: m.home.name, points: timeline.get(m.home.id) ?? [] }}
            away={{ teamId: m.away.id, name: m.away.name, points: timeline.get(m.away.id) ?? [] }}
            periodEnds={summary.data.period_ends}
          />
        </ChartFigure>
      </div>
      <div className="grid border-b border-line desk:grid-cols-2">
        {sides.map(({ team, tone, shots: list }) => {
          const text = shotsSummary(list, 'shots')
          return (
            <ChartFigure key={team.id} title={`${team.name} shots`} summary={text} chartName="shots">
              <div className="max-w-md">
                <Pitch half="attacking" aria-label={`${team.name} shots. ${text}`}>
                  <ShotLayer shots={nonPenalty(list)} tone={tone} />
                </Pitch>
              </div>
            </ChartFigure>
          )
        })}
      </div>
      <div className="grid gap-x-6 desk:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Comparison summary={summary.data} />
        <div className="grid grid-cols-2 gap-x-4">
          <Lineup title={m.home.name} players={m.lineups.home} />
          <Lineup title={m.away.name} players={m.lineups.away} />
        </div>
      </div>
    </>
  )
}
