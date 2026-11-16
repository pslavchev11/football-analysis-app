import type { Params } from 'react-router'
import { useLiveMatch } from '../api/live'
import { useCompetitions, useCompetitionTable, useMatch } from '../api/queries'
import { competitionTitle } from '../lib/competition'

export function CompetitionCrumb({ params }: { params: Params }) {
  const { data } = useCompetitions()
  const c = data?.find((x) => String(x.competition_id) === params.cid && String(x.season_id) === params.sid)
  return <>{c ? competitionTitle(c) : 'Competition'}</>
}

export function TeamCrumb({ params }: { params: Params }) {
  const { data } = useCompetitionTable(Number(params.cid), Number(params.sid))
  const team = data?.teams.find((t) => String(t.team_id) === params.teamId)
  return <>{team?.name ?? 'Team'}</>
}

export function MatchCrumb({ params }: { params: Params }) {
  const { data } = useMatch(Number(params.matchId))
  return <>{data ? `${data.home.name} v ${data.away.name}` : 'Match'}</>
}

export function LiveMatchCrumb({ params }: { params: Params }) {
  const { data } = useLiveMatch(params.provider ?? '', params.matchId ?? '')
  return <>{data ? `${data.home.name} v ${data.away.name}` : 'Match'}</>
}
