import { Link } from 'react-router'
import { ApiError } from '../../api/client'
import { ErrorState } from '../ui/ErrorState'

type QueryErrorProps = {
  error: unknown
  onRetry: () => void
  /** Where a "not found" sends the user back to, e.g. the competition table. */
  back?: { to: string; label: string }
}

/**
 * The one way a failed query is shown. A 404 says what the API said and links back; anything else
 * (the API is not running, a server error) offers Retry.
 */
export function QueryError({ error, onRetry, back }: QueryErrorProps) {
  const notFound = error instanceof ApiError && error.status >= 400 && error.status < 500
  const message = error instanceof Error ? error.message : 'Something went wrong.'
  return (
    <div>
      <ErrorState message={message} onRetry={notFound ? undefined : onRetry} />
      {back && (
        <p className="px-3 pb-6">
          <Link to={back.to} className="text-accent underline underline-offset-2">
            {back.label}
          </Link>
        </p>
      )}
    </div>
  )
}
