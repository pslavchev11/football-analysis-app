import type { ReactNode } from 'react'

/**
 * A panel's small uppercase heading over a 1px line, e.g. "Match stats" or a team's line-up.
 * Uppercase at 0.04em is allowed here, as on tab labels and table headers. One line: it truncates.
 */
export function SectionHeading({ level = 2, children }: { level?: 2 | 3; children: ReactNode }) {
  const Tag = level === 2 ? 'h2' : 'h3'
  return <Tag className="truncate border-b border-line px-3 pt-3 pb-1.5 text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">{children}</Tag>
}
