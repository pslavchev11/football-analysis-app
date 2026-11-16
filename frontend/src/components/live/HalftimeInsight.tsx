import type { Insight, InsightResponse } from '../../api/live'
import { formatMetric } from '../../lib/format'
import { Skeleton } from '../ui/Skeleton'

const shown = (value: number, insight: Insight) => `${formatMetric(value, insight.decimals)}${insight.unit === '%' ? '%' : ''}`

type HalftimeInsightProps = {
  team: string
  /** Undefined while loading. */
  data: InsightResponse | undefined
  error?: string | null
}

/**
 * Up to three statements about one team: where its first half departs most from its usual first
 * half. Each quotes both numbers; with too few earlier matches it says so instead of guessing.
 */
export function HalftimeInsight({ team, data, error }: HalftimeInsightProps) {
  return (
    <section aria-label={`${team} halftime insight`} className="min-w-0">
      <h3 className="truncate border-b border-line px-3 pt-3 pb-1.5 text-sm font-semibold">{team}</h3>
      {error ? (
        <p className="px-3 py-3 text-bad">{error}</p>
      ) : !data ? (
        <div role="status" aria-label="Loading" className="space-y-2 px-3 py-3">
          <Skeleton className="h-4 w-64 max-w-full" />
          <Skeleton className="h-4 w-48 max-w-full" />
        </div>
      ) : data.insights.length === 0 ? (
        <p className="px-3 py-3 text-ink-2">{data.reason ?? 'Nothing stands out: this half is close to their usual first half.'}</p>
      ) : (
        <ol>
          {data.insights.map((insight) => (
            <li key={insight.metric_key} className="border-b border-line px-3 py-2">
              <p className="font-semibold text-pretty">{insight.clause}</p>
              <p className="mt-0.5 text-sm text-ink-2">
                {insight.label}
                {insight.unit === 'per 90' && ' per 90'}: <span className="num text-ink">{shown(insight.now, insight)}</span> in the first half, usual{' '}
                <span className="num text-ink">{shown(insight.usual, insight)}</span>
              </p>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
