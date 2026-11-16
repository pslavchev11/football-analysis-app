import { Link, useParams } from 'react-router'
import {
  type LiveMatch as LiveMatchData,
  type ReplaySummary,
  type StreamState,
  useLiveMatch,
  useMatchStream,
  useProviders,
  useReplayInsight,
  useReplaySummary,
} from '../../api/live'
import { XgTimeline } from '../../components/charts/XgTimeline'
import { ChartFigure } from '../../components/hub/ChartFigure'
import { QueryError } from '../../components/hub/QueryError'
import { HalftimeInsight } from '../../components/live/HalftimeInsight'
import { IncidentTimeline } from '../../components/live/IncidentTimeline'
import { MatchStatus } from '../../components/live/MatchStatus'
import { Pitch } from '../../components/pitch/Pitch'
import { ShotLayer } from '../../components/pitch/ShotLayer'
import { Button } from '../../components/ui/Button'
import { Skeleton, SkeletonRows } from '../../components/ui/Skeleton'
import { Tag } from '../../components/ui/Tag'
import { TeamBadge } from '../../components/ui/TeamBadge'
import { EN_DASH } from '../../lib/format'
import { nonPenalty, shotsSummary } from '../../lib/summaries'
import { formatLocalDateTime, formatLocalTime, minuteLabel } from '../../lib/time'

function Header({ match, ids, speed }: { match: LiveMatchData; ids?: { home: number; away: number }; speed?: number }) {
  const played = match.home.score != null && match.away.score != null
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3 border-b border-line px-4 py-4">
      <div className="grid min-w-0 flex-1 grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-4">
        <div className="flex min-w-0 items-center justify-end gap-3">
          <h1 title={match.home.name} className="display truncate text-2xl">
            {match.home.name}
          </h1>
          {ids && <TeamBadge teamId={ids.home} name={match.home.name} size={40} />}
        </div>
        <div className="text-center whitespace-nowrap">
          <div className="num text-3xl text-ink" aria-live="polite" aria-atomic>
            {played ? `${match.home.score}${EN_DASH}${match.away.score}` : 'v'}
          </div>
          {match.shootout && (
            <div className="num text-sm text-ink-2">
              ({match.shootout[0]}
              {EN_DASH}
              {match.shootout[1]} pens)
            </div>
          )}
          <div className="mt-1 flex justify-center">
            <MatchStatus match={match} />
          </div>
        </div>
        <div className="flex min-w-0 items-center gap-3">
          {ids && <TeamBadge teamId={ids.away} name={match.away.name} size={40} />}
          <p title={match.away.name} className="display truncate text-2xl">
            {match.away.name}
          </p>
        </div>
      </div>
      <p className="flex flex-wrap items-center gap-2 text-sm text-ink-2">
        <span>{match.competition}</span>
        {match.kickoff_utc && (
          <span>
            · <span className="num">{formatLocalDateTime(match.kickoff_utc)}</span> your time
          </span>
        )}
        {speed != null && <Tag>Replay at {speed}x</Tag>}
        {match.delayed && <Tag tone="warn">Delayed</Tag>}
      </p>
    </div>
  )
}

/** One line under the header for anything the user should know about how current this is. */
function Notices({ match, stream }: { match: LiveMatchData; stream: StreamState }) {
  const lines: string[] = []
  if (match.stale) lines.push(`Showing the last update from ${formatLocalDateTime(match.fetched_at)}. The source is not answering.`)
  if (match.delayed) lines.push('Scores from this source are delayed, so the match may be further on than shown.')
  if (stream === 'reconnecting') lines.push('Connection to the ScoutIQ API lost. Reconnecting.')
  if (lines.length === 0) return null
  return (
    <div role="status" className="border-b border-line px-4 py-2 text-sm text-warn">
      {lines.map((line) => (
        <p key={line}>{line}</p>
      ))}
    </div>
  )
}

/** The opening column of a replay: the xG race, then what is unusual about this first half. */
function ReplayOverview({ sessionId, match, summary }: { sessionId: string; match: LiveMatchData; summary: ReplaySummary }) {
  const { home, away } = summary.match
  const homeInsight = useReplayInsight(sessionId, home.id, summary.first_half_over)
  const awayInsight = useReplayInsight(sessionId, away.id, summary.first_half_over)
  const timeline = new Map(summary.xg_timeline.map((s) => [s.team_id, s.points]))
  const total = (teamId: number) => (timeline.get(teamId)?.at(-1)?.xg_cum ?? 0).toFixed(2)
  const last = summary.xg_timeline.flatMap((s) => s.points).sort((a, b) => b.t_min - a.t_min)[0]
  // The frame is a regulation match until extra time starts; then it widens once.
  const frame = summary.t_min > 100 || summary.period_ends.length > 2 ? 125 : 95

  return (
    <div className="min-w-0">
      <div className="border-b border-line p-3">
        <ChartFigure
          title="Cumulative xG"
          summary={`${home.name} ${total(home.id)} xG, ${away.name} ${total(away.id)} xG${match.status === 'FT' ? '' : ' so far'}, penalties included.${
            last ? ` Latest shot: ${last.player ?? 'unknown'}, ${minuteLabel(last.period, last.minute)}.` : ''
          }`}
          chartName="xg_timeline"
          className="p-0"
        >
          <XgTimeline
            home={{ teamId: home.id, name: home.name, points: timeline.get(home.id) ?? [] }}
            away={{ teamId: away.id, name: away.name, points: timeline.get(away.id) ?? [] }}
            periodEnds={summary.period_ends}
            until={match.status === 'FT' ? undefined : summary.t_min}
            minEnd={match.status === 'FT' ? 0 : frame}
          />
        </ChartFigure>
      </div>
      <section aria-label="Halftime insight">
        <div className="border-b border-line px-3 pt-3 pb-2">
          <h2 className="font-semibold">Halftime insight</h2>
          <p className="text-sm text-ink-2">
            {summary.first_half_over
              ? 'This first half against each team\u2019s earlier first halves in the competition.'
              : 'Available once the first half is over.'}
          </p>
        </div>
        {summary.first_half_over && (
          <div className="grid gap-x-6 desk:grid-cols-2">
            <HalftimeInsight team={home.name} data={homeInsight.data} error={homeInsight.error?.message} />
            <HalftimeInsight team={away.name} data={awayInsight.data} error={awayInsight.error?.message} />
          </div>
        )}
      </section>
    </div>
  )
}

function ReplayShotMaps({ summary }: { summary: ReplaySummary }) {
  const sides = [
    { team: summary.match.home, tone: 'accent' as const },
    { team: summary.match.away, tone: 'series-2' as const },
  ]
  return (
    <div className="grid border-t border-line desk:grid-cols-2">
      {sides.map(({ team, tone }) => {
        const shots = summary.shots.filter((s) => s.team_id === team.id)
        const text = shotsSummary(shots, 'shots')
        return (
          <ChartFigure key={team.id} title={`${team.name} shots`} summary={text} chartName="shots">
            <div className="max-w-md">
              <Pitch half="attacking" aria-label={`${team.name} shots. ${text}`}>
                <ShotLayer shots={nonPenalty(shots)} tone={tone} />
              </Pitch>
            </div>
          </ChartFigure>
        )
      })}
    </div>
  )
}

/** `/live/:provider/:matchId`: one match, kept current by a single event stream. */
export default function LiveMatch() {
  const { provider = '', matchId = '' } = useParams()
  const providers = useProviders()
  const match = useLiveMatch(provider, matchId)
  const info = providers.data?.find((p) => p.name === provider)
  // A source that is never polled (API-Football) has nothing to stream: it is read on demand.
  const streams = info?.capabilities.includes('live_scores') ?? false
  const finished = match.data?.status === 'FT'
  const stream = useMatchStream(provider, matchId, streams && !match.error && !finished)
  const replay = provider === 'replay'
  const summary = useReplaySummary(matchId, replay ? match.data?.status : undefined)

  if (match.error) {
    return <QueryError error={match.error} onRetry={() => void match.refetch()} back={{ to: '/live', label: 'Back to the match centre' }} />
  }
  if (!match.data) {
    return (
      <div role="status" aria-label="Loading">
        <div className="border-b border-line px-4 py-4">
          <Skeleton className="mx-auto h-10 w-96 max-w-full" />
        </div>
        <SkeletonRows count={8} />
      </div>
    )
  }

  const m = match.data
  const ids = summary.data && { home: summary.data.match.home.id, away: summary.data.match.away.id }
  const timeline = <IncidentTimeline incidents={m.incidents} home={m.home.name} away={m.away.name} available={m.has_incidents} newestFirst={m.status === 'LIVE' || m.status === 'HT'} />

  return (
    <>
      <Header match={m} ids={ids} speed={summary.data?.speed} />
      <Notices match={m} stream={stream} />
      {info && !streams && (
        <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-2 text-sm text-ink-2">
          <Button size="sm" onClick={() => void match.refetch()} disabled={match.isFetching}>
            {match.isFetching ? 'Loading' : 'Load detail'}
          </Button>
          <span>
            {info.label} is read on demand, not followed. Last read at <span className="num">{formatLocalTime(m.fetched_at)}</span>.
          </span>
        </div>
      )}
      {replay ? (
        <>
        <div className="grid desk:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]">
          {summary.error ? (
            <QueryError error={summary.error} onRetry={() => void summary.refetch()} />
          ) : summary.data ? (
            <ReplayOverview sessionId={matchId} match={m} summary={summary.data} />
          ) : (
            <div role="status" aria-label="Loading analysis">
              <Skeleton className="m-3 h-55" />
              <SkeletonRows count={4} />
            </div>
          )}
          <div className="min-w-0 border-line desk:border-l">
            {timeline}
            {finished && m.statsbomb_match_id != null && (
              <p className="px-3 py-3">
                <Link to={`/match/${m.statsbomb_match_id}`} className="text-accent underline underline-offset-2">
                  Open the full match page
                </Link>
              </p>
            )}
          </div>
        </div>
        {summary.data && <ReplayShotMaps summary={summary.data} />}
        </>
      ) : (
        <div className="max-w-3xl">{timeline}</div>
      )}
    </>
  )
}
