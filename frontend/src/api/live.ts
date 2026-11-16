/** The match centre's API: shapes of `/api/live/*`, their hooks, and the one SSE stream per page. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { dayRangeUtc } from '../lib/time'
import { apiGet, apiPost } from './client'
import type { MatchSummary, ShotRow } from './types'

export type LiveStatus = 'SCHEDULED' | 'LIVE' | 'HT' | 'FT' | 'POSTPONED' | 'CANCELLED' | 'UNKNOWN'
export type IncidentKind = 'goal' | 'own_goal' | 'penalty_goal' | 'yellow' | 'second_yellow' | 'red' | 'sub'

export type LiveSide = { name: string; short_name: string | null; score: number | null }

export type Incident = {
  minute_label: string
  sort_key: number
  kind: IncidentKind
  side: 'home' | 'away'
  player: string | null
  detail: string | null
}

export type LiveMatch = {
  provider: string
  match_id: string
  competition: string
  /** Null when the time is not fixed, and always null for a replay (its kick-off is venue-local). */
  kickoff_utc: string | null
  status: LiveStatus
  minute_label: string | null
  home: LiveSide
  away: LiveSide
  /** Shootout kicks, never part of `score`. */
  shootout: [number, number] | null
  incidents: Incident[]
  has_incidents: boolean
  delayed: boolean
  stale: boolean
  fetched_at: string
  statsbomb_match_id: number | null
}

export type ProviderState = 'live' | 'delayed' | 'key_needed' | 'off'
export type ProviderInfo = {
  name: string
  label: string
  enabled: boolean
  needs_key: boolean
  capabilities: string[]
  delayed: boolean
  state: ProviderState
  budget: { used: number; limit: number; window: 'minute' | 'day' } | null
  note: string | null
}

export type ProviderError = { provider: string; label: string; message: string }
export type LiveMatches = { matches: LiveMatch[]; errors: ProviderError[] }

export type ReplaySummary = MatchSummary & {
  match: {
    match_id: number
    date: string
    stage: string | null
    competition_id: number
    season_id: number
    home: { id: number; name: string }
    away: { id: number; name: string }
  }
  /** Where the replay is on the continuous clock, in minutes. */
  t_min: number
  first_half_over: boolean
  shots: ShotRow[]
  speed: number
}

export type Insight = {
  metric_key: string
  label: string
  unit: string
  decimals: number
  now: number
  usual: number
  direction: 'up' | 'down'
  score: number
  clause: string
  text: string
}
export type InsightResponse = { available: boolean; insights: Insight[]; reason: string | null }

const POLL = 60_000

export const useProviders = () =>
  useQuery({
    queryKey: ['live-providers'],
    queryFn: () => apiGet<ProviderInfo[]>('/live/providers'),
    refetchInterval: POLL,
    staleTime: 0,
  })

/**
 * Fixtures of one local day. The page asks once a minute; how often a provider is really called
 * is the server's decision (its cache follows what is being played), so this cannot spend a quota.
 */
export const useLiveMatches = (day: string) =>
  useQuery({
    queryKey: ['live-matches', day],
    queryFn: () => apiGet<LiveMatches>('/live/matches', dayRangeUtc(day)),
    refetchInterval: POLL,
    staleTime: 0,
  })

export const liveMatchKey = (provider: string, matchId: string) => ['live-match', provider, matchId] as const

export const useLiveMatch = (provider: string, matchId: string) =>
  useQuery({
    queryKey: liveMatchKey(provider, matchId),
    queryFn: () => apiGet<LiveMatch>(`/live/matches/${provider}/${encodeURIComponent(matchId)}`),
    staleTime: Infinity, // the stream keeps it current; a manual refetch is the "Load detail" button
  })

export type StreamState = 'off' | 'connecting' | 'open' | 'reconnecting' | 'ended'

/**
 * One `EventSource` for the page. Each `snapshot` event is a whole `LiveMatch` and replaces the
 * cached one, so a reconnect needs no catching up. Closed on unmount and at full time: browsers
 * allow about six connections per host, and an open stream keeps the server polling the provider.
 */
export function useMatchStream(provider: string, matchId: string, enabled: boolean): StreamState {
  const client = useQueryClient()
  const url = `/api/live/stream/${provider}/${encodeURIComponent(matchId)}`
  // The state belongs to one stream: after a navigation the old value is not this stream's.
  const [reported, setReported] = useState<{ url: string; state: StreamState } | null>(null)
  useEffect(() => {
    if (!enabled) return
    const report = (state: StreamState) => setReported({ url, state })
    const source = new EventSource(url)
    source.addEventListener('open', () => report('open'))
    source.addEventListener('snapshot', (event) => {
      let snapshot: LiveMatch
      try {
        snapshot = JSON.parse((event as MessageEvent<string>).data) as LiveMatch
      } catch {
        return // a frame cut off mid-flight: the next snapshot is whole and replaces everything
      }
      client.setQueryData(liveMatchKey(provider, matchId), snapshot)
      if (snapshot.status === 'FT') {
        source.close() // the server ends the stream here; without this the browser would reconnect
        report('ended')
      }
    })
    source.addEventListener('error', () => {
      // CLOSED means the server refused the stream (unknown match); otherwise the browser retries.
      report(source.readyState === EventSource.CLOSED ? 'ended' : 'reconnecting')
    })
    return () => source.close()
  }, [client, provider, matchId, url, enabled])
  if (!enabled) return 'off'
  return reported?.url === url ? reported.state : 'connecting'
}

export function useStartReplay() {
  return useMutation({
    mutationFn: (body: { match_id: number; speed: number; start_minute: number }) =>
      apiPost<{ session_id: string }>('/live/replay', undefined, body),
  })
}

/** The growing summary of a replay. Polled while the match is in play, read once when it is not. */
export const useReplaySummary = (sessionId: string, status: LiveStatus | undefined) =>
  useQuery({
    queryKey: ['replay-summary', sessionId, status ?? null],
    queryFn: () => apiGet<ReplaySummary>(`/live/replay/${sessionId}/summary`),
    enabled: status != null,
    refetchInterval: status === 'LIVE' ? 4_000 : false,
    staleTime: 0,
    placeholderData: (previous) => previous, // keep the chart on screen across HT and FT
  })

/** First half against the team's usual first half. It cannot change after half-time. */
export const useReplayInsight = (sessionId: string, teamId: number | undefined, enabled: boolean) =>
  useQuery({
    queryKey: ['replay-insight', sessionId, teamId],
    queryFn: () => apiGet<InsightResponse>(`/live/replay/${sessionId}/insight`, { team_id: teamId }),
    enabled: enabled && teamId != null,
    staleTime: Infinity,
  })
