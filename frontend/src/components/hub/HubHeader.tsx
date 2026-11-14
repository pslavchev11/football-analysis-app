import type { Profile } from '../../api/types'
import { formatMetric } from '../../lib/format'
import { Stat, StatRow } from '../ui/Stat'
import { Tag } from '../ui/Tag'
import { TeamBadge } from '../ui/TeamBadge'

/** Metrics in the header's stat row, in order. Labels are the short forms coaches use. */
const HEADLINE = [
  { key: 'npxg_p90', label: 'npxG/90' },
  { key: 'npxga_p90', label: 'npxGA/90' },
  { key: 'ppda', label: 'PPDA' },
] as const

/** The scouted team, its sample, and the five numbers a coach reads first. All from `/profile`. */
export function HubHeader({ profile }: { profile: Profile }) {
  const { team, sample, record, metrics } = profile
  const name = team.name ?? `Team ${team.id}`
  const byKey = new Map(metrics.map((m) => [m.key, m]))
  const low = sample.confidence === 'low'

  return (
    <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-3 border-b border-line px-4 py-3">
      <div className="flex min-w-0 items-center gap-3">
        <TeamBadge teamId={team.id} name={name} size={40} />
        <div className="min-w-0">
          <h1 title={name} className="display truncate text-2xl">
            {name}
          </h1>
          <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-ink-2">
            <span className="num">
              {sample.matches} {sample.matches === 1 ? 'match' : 'matches'}
            </span>
            <span aria-hidden className="text-ink-3">
              ·
            </span>
            <span className="num">{Math.round(sample.minutes)} min</span>
            <span aria-hidden className="text-ink-3">
              ·
            </span>
            {low ? <Tag tone="warn">Confidence: low</Tag> : <span>Confidence: {sample.confidence}</span>}
          </p>
        </div>
      </div>
      <StatRow>
        <Stat value={record.goals} label="Goals for" />
        <Stat value={record.goals_against} label="Goals against" />
        {HEADLINE.map(({ key, label }) => {
          const metric = byKey.get(key)
          return <Stat key={key} value={formatMetric(metric?.value, metric?.decimals ?? 2)} label={label} />
        })}
      </StatRow>
    </div>
  )
}
