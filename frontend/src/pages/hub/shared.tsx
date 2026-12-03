import type { UseQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { QueryError } from '../../components/hub/QueryError'
import { Skeleton } from '../../components/ui/Skeleton'
import { FindingRow } from '../../components/ui/FindingRow'
import { NO_FINDINGS } from '../../components/hub/FindingsRail'
import { useHub } from './context'
import { groupBySection, type HubTabId, tabFindings } from './tabs'

/** The findings of a tab's own categories, full width at its top. The rail holds the rest. */
export function TabFindings({ tab }: { tab: Exclude<HubTabId, 'overview' | 'report' | 'matches'> }) {
  const { findings, profile, selected, selectFinding } = useHub()
  const shown = tabFindings(tab, findings)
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
        />
      ))}
    </section>
  )
}

/**
 * Overview's scouting summary: every finding once, grouped the way the report is, so a coach can
 * brief from it. A section with nothing in it says so rather than disappearing.
 */
export function ScoutingSummary() {
  const { findings, profile, selected, selectFinding } = useHub()
  if (findings.length === 0) {
    return <p className="border-b border-line px-4 py-4 text-ink-2">{NO_FINDINGS}</p>
  }
  return (
    <div className="border-b border-line">
      {groupBySection(findings).map((group) => (
        <section key={group.section} aria-labelledby={`summary-${group.section}`}>
          <h2
            id={`summary-${group.section}`}
            className="flex items-baseline gap-2 border-b border-line bg-panel px-3 py-1.5 text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase"
          >
            {group.title}
            <span className="num font-normal text-ink-3">{group.findings.length}</span>
          </h2>
          {group.findings.length === 0 ? (
            <p className="border-b border-line px-3 py-2.5 text-sm text-ink-3">{group.empty}</p>
          ) : (
            group.findings.map((finding) => (
              <FindingRow
                key={finding.id}
                finding={finding}
                matches={profile.sample.matches}
                onSelect={selectFinding}
                selected={finding.id === selected?.id}
              />
            ))
          )}
        </section>
      ))}
    </div>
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
