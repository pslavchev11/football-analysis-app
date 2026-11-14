/** Response shapes for every endpoint the app reads. Read from real responses; nulls included. */
export type {
  AttributeKey,
  Confidence,
  EntryZones,
  Finding,
  FindingSection,
  HeatGrid,
  Metric,
  PassNetwork,
  Player,
  Shot,
} from '../lib/types'
import type { Confidence, Metric, Shot } from '../lib/types'

export type Health = { status: string; data_ready: boolean; competition_seasons: number }

export type Competition = {
  competition_id: number
  season_id: number
  competition_name: string
  season_name: string
  country_name: string
  international: boolean | null
  gender: string
  n_matches: number
  n_teams: number
  coverage: 'full' | 'single_team'
  focus_team_id: number | null
}

export type CatalogueMetric = Omit<Metric, 'value' | 'mean' | 'sd' | 'z' | 'rank' | 'of'>

export type BaselineInfo = { valid: boolean; n_teams: number; reason: string | null }

export type TableTeam = {
  team_id: number
  name: string | null
  matches: number
  goals: number
  goals_against: number
  values: Record<string, number | null>
}

export type CompetitionTable = { metrics: CatalogueMetric[]; baseline: BaselineInfo; teams: TableTeam[] }

export type Profile = {
  team: { id: number; name: string | null }
  sample: { matches: number; minutes: number; match_ids: number[]; confidence: Confidence; max_period: number }
  baseline: BaselineInfo
  metrics: Metric[]
  record: { goals: number; goals_against: number }
}

export type ReportLine = { text: string; finding_ids: string[] }
export type Report = {
  team: { id: number; name: string | null }
  sections: { key: string; title: string; lines: ReportLine[] }[]
}

export type PlayerRow = import('../lib/types').Player & {
  per90: { npxg: number; xa: number }
}
export type PlayersResponse = {
  attributes_note: string
  attributes_available: boolean
  attributes_reason: string | null
  attributes: { key: string; label: string }[]
  players: PlayerRow[]
}

/** A shot row from the shots chart; `set_piece` uses the set-piece metrics' attribution. */
export type ShotRow = Shot & { set_piece: boolean; team_id: number; match_id: number }

export type Formations = {
  formations: { formation: string | null; starts: number }[]
  shifts: { match_id: number; minute: number; period: number; from: string | null; to: string | null }[]
}

export type MatchSide = { id: number; name: string; score: number | null }
export type MatchRow = {
  match_id: number
  date: string
  kick_off: string | null
  stage: string | null
  match_week: number | null
  home: MatchSide
  away: MatchSide
  decided_by: 'regular' | 'extra_time' | 'penalties' | string | null
  shootout: { home: number | null; away: number | null } | null
  has_360: boolean | null
}

export type LineupPlayer = {
  player_id: number
  name: string
  display_name: string
  jersey_number: number | null
  started: boolean
  position: string | null
}
export type MatchDetail = MatchRow & {
  stadium: string | null
  referee: string | null
  lineups: { home: LineupPlayer[]; away: LineupPlayer[] }
}

export type TimelinePoint = {
  t_min: number
  minute: number
  period: number
  xg: number | null
  xg_cum: number
  goal: boolean
  own_goal: boolean
  player: string | null
}
export type MatchSummary = {
  match_id: number
  max_period: number
  minutes: number | null
  teams: {
    side: 'home' | 'away'
    team: { id: number; name: string }
    goals: number | null
    goals_against: number | null
    metrics: Metric[]
  }[]
  xg_timeline: { team_id: number; points: TimelinePoint[] }[]
  period_ends: number[]
}
