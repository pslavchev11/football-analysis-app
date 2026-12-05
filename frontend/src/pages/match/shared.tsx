import type { UseQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { QueryError } from '../../components/hub/QueryError'

/** A panel query's three states: the error with Retry, a placeholder shaped like the content, the content. */
export function Loaded<T>({ query, skeleton, children }: { query: UseQueryResult<T>; skeleton: ReactNode; children: (data: T) => ReactNode }) {
  if (query.error) return <QueryError error={query.error} onRetry={() => void query.refetch()} />
  if (query.data === undefined) {
    return (
      <div role="status" aria-label="Loading">
        {skeleton}
      </div>
    )
  }
  return <>{children(query.data)}</>
}

/** A small uppercase section heading, as the tables and the comparison use. */
export function PanelHeading({ children }: { children: ReactNode }) {
  return <h2 className="border-b border-line px-3 pt-3 pb-1.5 text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">{children}</h2>
}
