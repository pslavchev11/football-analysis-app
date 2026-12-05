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
