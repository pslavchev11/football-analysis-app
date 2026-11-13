import { WarningCircle } from '@phosphor-icons/react'
import { Button } from './Button'

type ErrorStateProps = {
  /** What went wrong, in the words the user needs. */
  message: string
  onRetry?: () => void
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-x-4 gap-y-2 px-3 py-6">
      <p className="flex items-center gap-2 text-bad">
        <WarningCircle size={18} aria-hidden className="shrink-0" />
        {message}
      </p>
      {onRetry && (
        <Button size="sm" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  )
}
