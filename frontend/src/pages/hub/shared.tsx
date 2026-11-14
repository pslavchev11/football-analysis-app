import type { UseQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import type { Finding } from '../../api/types'
import { QueryError } from '../../components/hub/QueryError'
import { Skeleton } from '../../components/ui/Skeleton'
import { FindingRow } from '../../components/ui/FindingRow'
import { useHub } from './context'

/** Findings of the given categories (all of them when `categories` is null), at the top of a tab. */
export function TabFindings({ categories, limit }: { categories: readonly string[] | null; limit?: number }) {
  const { findings, profile, selected, selectFinding } = useHub()
  const shown: Finding[] = (categories ? findings.filter((f) => categories.includes(f.category)) : findings).slice(0, limit)
  if (shown.length === 0) return null
  return (
    <section aria-label="Findings for this section" className="border-b border-line">
      {shown.map((finding) => (
        <FindingRow
          key={finding.id}
          finding={finding}
          matches={profile.sample.matches}
          onSelect={selectFinding}
          selected={finding.id === selected?.id}
          compact
        />
      ))}
    </section>
  )
}

/** A chart query's three states. The skeleton holds the pitch's shape so nothing jumps. */
export function ChartSlot<T>({
  query,
  aspect = 'aspect-[124/84]',
  children,
}: {
  query: UseQueryResult<T>
  /** The aspect class of the chart that will appear. */
  aspect?: string
  children: (data: T) => ReactNode
}) {
  if (query.error) return <QueryError error={query.error} onRetry={() => void query.refetch()} />
  if (query.data === undefined) {
    return (
      <div role="status" aria-label="Loading chart" className="p-3">
        <Skeleton className="mb-2 h-4 w-40" />
        <Skeleton className={`w-full ${aspect}`} />
      </div>
    )
  }
  return <>{children(query.data)}</>
}

/** A titled block of a tab. */
export function TabSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="border-b border-line">
      <h2 className="px-3 pt-3 text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">{title}</h2>
      {children}
    </section>
  )
}
