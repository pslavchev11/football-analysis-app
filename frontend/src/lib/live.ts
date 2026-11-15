/** Wording and ordering for the match centre, kept apart from the components so it can be tested. */
import type { LiveMatch, ProviderInfo, ProviderState } from '../api/live'
import type { MatchRow } from '../api/types'
import { formatDate } from './date'
import { EN_DASH } from './format'

const STATUS_WORDS: Record<LiveMatch['status'], string> = {
  SCHEDULED: 'Not started',
  LIVE: 'Live',
  HT: 'HT',
  FT: 'FT',
  POSTPONED: 'Postponed',
  CANCELLED: 'Cancelled',
  UNKNOWN: 'Status unknown',
}

type StatusInput = Pick<LiveMatch, 'status' | 'minute_label'> & { provider?: string }

/** "Live 67'", "HT", "FT": the words for a match's state. A replay in play says "Replay 67'". */
export function statusLabel(match: StatusInput): string {
  if (match.status !== 'LIVE') return STATUS_WORDS[match.status]
  const word = match.provider === 'replay' ? 'Replay' : 'Live'
  return match.minute_label ? `${word} ${match.minute_label}` : word
}

/**
 * Whether the live dot may pulse: only for a real match in play on a source that is really live.
 * A pulse on delayed or stale scores, or on a replay, would tell a coach something untrue.
 */
export function isPulsing(match: Pick<LiveMatch, 'status' | 'delayed' | 'stale'> & { provider?: string }): boolean {
  return match.status === 'LIVE' && !match.delayed && !match.stale && match.provider !== 'replay'
}

/** "2–1", "0–0 (3–0 pens)", or "v" before kick-off. Shootout kicks are never added to the score. */
export function scoreText(match: Pick<LiveMatch, 'home' | 'away' | 'shootout'>): string {
  if (match.home.score == null || match.away.score == null) return 'v'
  const base = `${match.home.score}${EN_DASH}${match.away.score}`
  return match.shootout ? `${base} (${match.shootout[0]}${EN_DASH}${match.shootout[1]} pens)` : base
}

export type FixtureGroup = { title: string; matches: LiveMatch[] }

/** Replays first, then competitions in the order of their first kick-off; unconfirmed times last. */
export function groupFixtures(matches: LiveMatch[]): FixtureGroup[] {
  const groups = new Map<string, FixtureGroup>()
  const ordered = [...matches].sort((a, b) => {
    const replay = Number(b.provider === 'replay') - Number(a.provider === 'replay')
    if (replay !== 0) return replay
    if (a.kickoff_utc == null || b.kickoff_utc == null) return Number(a.kickoff_utc == null) - Number(b.kickoff_utc == null)
    return a.kickoff_utc.localeCompare(b.kickoff_utc)
  })
  for (const match of ordered) {
    const title = match.provider === 'replay' ? `Replays: ${match.competition}` : match.competition
    const group = groups.get(title) ?? { title, matches: [] }
    group.matches.push(match)
    groups.set(title, group)
  }
  return [...groups.values()]
}

const PROVIDER_WORDS: Record<ProviderState, string> = {
  live: 'Live',
  delayed: 'Delayed',
  key_needed: 'Key needed',
  off: 'Off',
}

/**
 * The word for a source's state. "Live" is a promise about real matches: the replay is simulated
 * ("Ready"), and a source with no live scores is only read when asked ("On demand").
 */
export function providerStateLabel(provider: Pick<ProviderInfo, 'name' | 'state' | 'capabilities'>): string {
  if (provider.state === 'live' && provider.name === 'replay') return 'Ready'
  if (provider.state === 'live' && !provider.capabilities.includes('live_scores')) return 'On demand'
  return PROVIDER_WORDS[provider.state]
}

/** "14 Jul 2024 · Spain v England · Final". No score: a replay should not give away its ending. */
export function replayMatchLabel(match: Pick<MatchRow, 'date' | 'home' | 'away' | 'stage'>): string {
  const fixture = `${formatDate(match.date)} · ${match.home.name} v ${match.away.name}`
  return match.stage ? `${fixture} · ${match.stage}` : fixture
}
