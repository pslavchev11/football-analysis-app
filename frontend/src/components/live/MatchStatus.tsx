import type { LiveMatch } from '../../api/live'
import { isPulsing, statusLabel } from '../../lib/live'
import { LiveDot } from '../ui/LiveDot'

/** The state of a match as a dot and words. The dot never pulses on delayed or stale scores, or on a replay. */
export function MatchStatus({ match }: { match: Pick<LiveMatch, 'provider' | 'status' | 'minute_label' | 'delayed' | 'stale'> }) {
  return <LiveDot live={isPulsing(match)} label={statusLabel(match)} />
}
