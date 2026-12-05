import { formatMetric } from '../../lib/format'
import type { ComparisonRowData } from '../../lib/matchTabs'
import { ComparisonBar } from './ComparisonBar'

type ComparisonTableProps = {
  /** The section heading, e.g. "Match stats". */
  title: string
  /** The first-listed side (drawn in volt) and the other side (series-2). */
  leftName: string
  rightName: string
  rows: ComparisonRowData[]
}

/**
 * Two teams side by side, one metric per row: both numbers at the ends, the label and a
 * `ComparisonBar` between them. The bar says which number is larger, never which is better.
 */
export function ComparisonTable({ title, leftName, rightName, rows }: ComparisonTableProps) {
  return (
    <section aria-label={title} className="min-w-0">
      <h2 className="border-b border-line px-3 pt-3 pb-1.5 text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">{title}</h2>
      <div className="grid h-9 grid-cols-[5rem_minmax(0,1fr)_5rem] items-center border-b border-line px-3 text-xs text-ink-3">
        <span className="truncate" title={leftName}>
          {leftName}
        </span>
        <span />
        <span className="truncate text-right" title={rightName}>
          {rightName}
        </span>
      </div>
      {rows.map((m) => (
        <div key={m.key} className="grid min-h-9 grid-cols-[5rem_minmax(0,1fr)_5rem] items-center gap-x-3 border-b border-line px-3 py-1.5">
          <span className="num">{formatMetric(m.left, m.decimals)}</span>
          <span className="min-w-0">
            <span className="block text-center text-sm text-ink-2">
              {m.label} {m.unit && <span className="text-xs text-ink-3">{m.unit}</span>}
            </span>
            <ComparisonBar left={m.left} right={m.right} className="mt-1" />
          </span>
          <span className="num text-right">{formatMetric(m.right, m.decimals)}</span>
        </div>
      ))}
    </section>
  )
}
