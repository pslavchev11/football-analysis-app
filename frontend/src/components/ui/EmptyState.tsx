import type { ReactNode } from 'react'

type EmptyStateProps = {
  /** One line saying why there is nothing here. */
  message: string
  /** The one thing the user can do about it, normally a Button. */
  action?: ReactNode
}

export function EmptyState({ message, action }: EmptyStateProps) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-3 py-6">
      <p className="text-ink-2">{message}</p>
      {action}
    </div>
  )
}
