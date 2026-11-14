import type { MatchRow } from '../api/types'
import { EN_DASH } from './format'

type ScoreInput = Pick<MatchRow, 'decided_by' | 'shootout'> & {
  home: { score: number | null }
  away: { score: number | null }
}

/** "2–1", "1–1 (aet)", "0–0 (3–0 pens)". Scores never include shootout kicks. */
export function formatScore(match: ScoreInput): string {
  const { home, away, decided_by, shootout } = match
  if (home.score == null || away.score == null) return EN_DASH
  const base = `${home.score}${EN_DASH}${away.score}`
  if (decided_by === 'penalties' && shootout && shootout.home != null && shootout.away != null) {
    return `${base} (${shootout.home}${EN_DASH}${shootout.away} pens)`
  }
  if (decided_by === 'extra_time') return `${base} (aet)`
  return base
}

/** The match seen from `teamId`'s side: that team's score (and shootout kicks) first. */
export function fromSide<T extends ScoreInput & { home: { id: number }; away: { id: number } }>(match: T, teamId: number): ScoreInput {
  if (match.home.id === teamId) return match
  const shootout = match.shootout && { home: match.shootout.away, away: match.shootout.home }
  return { home: match.away, away: match.home, decided_by: match.decided_by, shootout }
}

export type Result ={ letter: 'W' | 'D' | 'L'; note: string | null }

/** The result from `teamId`'s side. A shootout is a draw with a note: "(pens W)" or "(pens L)". */
export function resultFor(match: ScoreInput & { home: { id: number }; away: { id: number } }, teamId: number): Result | null {
  const ours = match.home.id === teamId ? match.home : match.away
  const theirs = match.home.id === teamId ? match.away : match.home
  if (ours.score == null || theirs.score == null) return null
  if (ours.score !== theirs.score) return { letter: ours.score > theirs.score ? 'W' : 'L', note: null }
  const shootout = match.shootout
  if (match.decided_by === 'penalties' && shootout && shootout.home != null && shootout.away != null) {
    const [a, b] = match.home.id === teamId ? [shootout.home, shootout.away] : [shootout.away, shootout.home]
    return { letter: 'D', note: a > b ? 'pens W' : 'pens L' }
  }
  return { letter: 'D', note: null }
}
