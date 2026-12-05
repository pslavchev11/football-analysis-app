import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type Sample, sampleToApi } from '../lib/sample'
import { ApiError, apiGet, apiPost } from './client'
import type {
  Competition,
  CompetitionTable,
  Formations,
  Health,
  MatchDetail,
  MatchPlayers,
  MatchPressing,
  MatchRow,
  MatchShotRow,
  MatchStats,
  MatchSummary,
  Profile,
  Report,
  PlayersResponse,
  ShotRow,
  EntryZones,
  HeatGrid,
  PassNetwork,
  Finding,
} from './types'

/** Do not retry a 404: the thing is not there, asking again will not make it so. */
export const retryPolicy = (failures: number, error: unknown) =>
  !(error instanceof ApiError && error.status > 0 && error.status < 500) && failures < 1

const teamParams = (cid: number, sid: number, sample: Sample) => ({
  competition_id: cid,
  season_id: sid,
  ...sampleToApi(sample),
})

/** Every parameter that changes the response is in the key, or a changed sample shows stale numbers. */
const sampleKey = (sample: Sample) => [sample.n ?? 'all', sample.venue ?? 'both'] as const

export const useHealth = () => useQuery({ queryKey: ['health'], queryFn: () => apiGet<Health>('/health') })

export const useCompetitions = () =>
  useQuery({ queryKey: ['competitions'], queryFn: () => apiGet<Competition[]>('/competitions') })

export const useCompetitionTable = (cid: number, sid: number) =>
  useQuery({
    queryKey: ['table', cid, sid],
    queryFn: () => apiGet<CompetitionTable>(`/competitions/${cid}/${sid}/table`),
  })

export const useProfile = (teamId: number, cid: number, sid: number, sample: Sample) =>
  useQuery({
    queryKey: ['profile', teamId, cid, sid, ...sampleKey(sample)],
    queryFn: () => apiGet<Profile>(`/teams/${teamId}/profile`, teamParams(cid, sid, sample)),
  })

export const useFindings = (teamId: number, cid: number, sid: number, sample: Sample) =>
  useQuery({
    queryKey: ['findings', teamId, cid, sid, ...sampleKey(sample)],
    queryFn: () => apiGet<Finding[]>(`/teams/${teamId}/findings`, teamParams(cid, sid, sample)),
  })

export const usePlayers = (teamId: number, cid: number, sid: number, sample: Sample) =>
  useQuery({
    queryKey: ['players', teamId, cid, sid, ...sampleKey(sample)],
    queryFn: () => apiGet<PlayersResponse>(`/teams/${teamId}/players`, teamParams(cid, sid, sample)),
  })

export const useReport = (teamId: number, cid: number, sid: number, sample: Sample) =>
  useQuery({
    queryKey: ['report', teamId, cid, sid, ...sampleKey(sample)],
    queryFn: () => apiGet<Report>(`/teams/${teamId}/report`, teamParams(cid, sid, sample)),
  })

type ChartMap = {
  shots: ShotRow[]
  pressure_grid: HeatGrid
  pass_network: PassNetwork
  entries: EntryZones
  formations: Formations
}

export function useChart<K extends keyof ChartMap>(
  name: K,
  teamId: number,
  cid: number,
  sid: number,
  sample: Sample,
  side?: 'for' | 'against',
) {
  return useQuery({
    queryKey: ['chart', name, side ?? null, teamId, cid, sid, ...sampleKey(sample)],
    queryFn: () =>
      apiGet<ChartMap[K]>(`/teams/${teamId}/charts/${name}`, { ...teamParams(cid, sid, sample), side }),
  })
}

export const useTeamMatches = (teamId: number, cid: number, sid: number) =>
  useQuery({
    queryKey: ['team-matches', teamId, cid, sid],
    queryFn: () => apiGet<MatchRow[]>(`/competitions/${cid}/${sid}/matches`, { team_id: teamId }),
  })

/** Every match of a competition-season (the replay launcher's list). */
export const useCompetitionMatches = (cid: number | undefined, sid: number | undefined) =>
  useQuery({
    queryKey: ['competition-matches', cid, sid],
    queryFn: () => apiGet<MatchRow[]>(`/competitions/${cid}/${sid}/matches`),
    enabled: cid != null && sid != null,
  })

export const useMatch = (matchId: number) =>
  useQuery({ queryKey: ['match', matchId], queryFn: () => apiGet<MatchDetail>(`/matches/${matchId}`) })

export const useMatchSummary = (matchId: number) =>
  useQuery({
    queryKey: ['match-summary', matchId],
    queryFn: () => apiGet<MatchSummary>(`/matches/${matchId}/summary`),
  })

/** Both teams' shots in match order, with names and outcome flags. */
export const useMatchShots = (matchId: number) =>
  useQuery({ queryKey: ['match-shots', matchId], queryFn: () => apiGet<MatchShotRow[]>(`/matches/${matchId}/shots`) })

export const useMatchStats = (matchId: number) =>
  useQuery({ queryKey: ['match-stats', matchId], queryFn: () => apiGet<MatchStats>(`/matches/${matchId}/stats`) })

export const useMatchPressing = (matchId: number) =>
  useQuery({ queryKey: ['match-pressing', matchId], queryFn: () => apiGet<MatchPressing>(`/matches/${matchId}/pressing`) })

export const useMatchPlayers = (matchId: number) =>
  useQuery({ queryKey: ['match-players', matchId], queryFn: () => apiGet<MatchPlayers>(`/matches/${matchId}/players`) })

export function useRefresh() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => apiPost<Health>('/admin/refresh'),
    onSuccess: () => client.invalidateQueries(),
  })
}
