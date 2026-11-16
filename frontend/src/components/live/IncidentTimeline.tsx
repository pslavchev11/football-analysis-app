import { ArrowsLeftRight, type Icon, Rectangle, SoccerBall } from '@phosphor-icons/react'
import type { Incident, IncidentKind } from '../../api/live'
import { cx } from '../../lib/cx'
import { EN_DASH } from '../../lib/format'

const KIND: Record<IncidentKind, { word: string; icon: Icon; tone: string; filled?: boolean }> = {
  goal: { word: 'Goal', icon: SoccerBall, tone: 'text-ink', filled: true },
  penalty_goal: { word: 'Penalty goal', icon: SoccerBall, tone: 'text-ink', filled: true },
  own_goal: { word: 'Own goal', icon: SoccerBall, tone: 'text-ink' },
  yellow: { word: 'Yellow card', icon: Rectangle, tone: 'text-warn', filled: true },
  second_yellow: { word: 'Second yellow', icon: Rectangle, tone: 'text-bad' },
  red: { word: 'Red card', icon: Rectangle, tone: 'text-bad', filled: true },
  sub: { word: 'Substitution', icon: ArrowsLeftRight, tone: 'text-ink-3' },
}

const isGoal = (kind: IncidentKind) => kind === 'goal' || kind === 'penalty_goal' || kind === 'own_goal'

function Entry({ incident, align }: { incident: Incident; align: 'left' | 'right' }) {
  const kind = KIND[incident.kind]
  const KindIcon = kind.icon
  return (
    <span className={cx('flex min-w-0 items-center gap-2', align === 'right' && 'flex-row-reverse text-right')}>
      <KindIcon size={16} weight={kind.filled ? 'fill' : 'regular'} aria-hidden className={cx('shrink-0', kind.tone)} />
      <span className="min-w-0">
        <span className={cx('block truncate', isGoal(incident.kind) && 'font-semibold')} title={incident.player ?? undefined}>
          {incident.player ?? 'Unknown player'}
        </span>
        <span className="block text-xs text-pretty text-ink-3">
          {kind.word}
          {incident.detail && `, ${incident.detail}`}
        </span>
      </span>
    </span>
  )
}

type IncidentTimelineProps = {
  incidents: Incident[]
  home: string
  away: string
  /** False when the source (or its free tier) cannot supply goals and cards at all. */
  available: boolean
  /** While a match is in play the latest incident is the one that matters, so it leads. */
  newestFirst?: boolean
}

/**
 * Goals, cards and substitutions down the page in match order (or newest first while in play):
 * the home side's on the left of the minute, the away side's on the right. Every entry says what
 * it is in words; the icon repeats it.
 */
export function IncidentTimeline({ incidents, home, away, available, newestFirst = false }: IncidentTimelineProps) {
  const heading = (
    <div className="grid grid-cols-[minmax(0,1fr)_4.5rem_minmax(0,1fr)] border-b border-line px-3 pt-3 pb-1.5 text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">
      <span className="truncate text-right">{home}</span>
      <span />
      <span className="truncate">{away}</span>
    </div>
  )
  if (!available) {
    return (
      <section aria-label="Match incidents">
        {heading}
        <p className="px-3 py-6 text-ink-2">This source does not provide goals and cards on the free tier.</p>
      </section>
    )
  }
  const ordered = [...incidents].sort((a, b) => (newestFirst ? b.sort_key - a.sort_key : a.sort_key - b.sort_key))
  return (
    <section aria-label="Match incidents">
      {heading}
      {ordered.length === 0 ? (
        <p className="px-3 py-6 text-ink-2">No goals, cards or substitutions yet.</p>
      ) : (
        <ol>
          {ordered.map((incident, i) => (
            <li
              key={`${incident.sort_key}-${incident.kind}-${i}`}
              className="grid min-h-11 grid-cols-[minmax(0,1fr)_4.5rem_minmax(0,1fr)] items-center border-b border-line px-3 py-1"
            >
              {incident.side === 'home' ? <Entry incident={incident} align="right" /> : <span />}
              <span className="num text-center text-ink-2">{incident.minute_label || EN_DASH}</span>
              {incident.side === 'away' ? <Entry incident={incident} align="left" /> : <span />}
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
