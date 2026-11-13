import type { ReactNode } from 'react'

type StatProps = {
  value: ReactNode
  label: string
  /** A short qualifier under the label, e.g. "rank 3 of 24". */
  sub?: string
}

/**
 * A headline number. Deliberately not a heading, and the label sits below the value in normal
 * case: a small uppercase label above a big number is the pattern this system avoids.
 */
export function Stat({ value, label, sub }: StatProps) {
  return (
    <div className="min-w-0 px-4 first:pl-0">
      <div className="num display text-2xl text-ink">{value}</div>
      <div className="text-xs text-ink-3">{label}</div>
      {sub && <div className="text-xs text-ink-2">{sub}</div>}
    </div>
  )
}

/** Three to six Stats in a line, separated by 1px rules. No boxes. */
export function StatRow({ children }: { children: ReactNode }) {
  return <div className="flex flex-wrap gap-y-3 divide-x divide-line">{children}</div>
}
