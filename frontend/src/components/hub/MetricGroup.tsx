import type { Metric } from '../../api/types'
import { MetricRow } from '../ui/MetricRow'

type MetricGroupProps = {
  title: string
  /** The profile's metrics; only `keys` are shown, in that order. */
  metrics: Metric[]
  keys: readonly string[]
}

/** A titled list of MetricRows picked from the profile by key. */
export function MetricGroup({ title, metrics, keys }: MetricGroupProps) {
  const byKey = new Map(metrics.map((m) => [m.key, m]))
  const rows = keys.map((key) => byKey.get(key)).filter((m): m is Metric => m != null)
  if (rows.length === 0) return null
  return (
    <section aria-label={title} className="min-w-0">
      <h3 className="border-b border-line px-3 pt-3 pb-1.5 text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">
        {title}
      </h3>
      {rows.map((metric) => (
        <MetricRow key={metric.key} metric={metric} />
      ))}
    </section>
  )
}
