import type { ReactNode } from 'react'

type PageHeaderProps = {
  title: string
  /** Secondary facts about the page. Sits beside or under the title, never above it. */
  meta?: ReactNode
  actions?: ReactNode
}

export function PageHeader({ title, meta, actions }: PageHeaderProps) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2 border-b border-line px-4 py-3">
      <div className="flex min-w-0 flex-wrap items-baseline gap-x-4 gap-y-1">
        <h1 className="display text-2xl">{title}</h1>
        {meta && <div className="text-sm text-ink-2">{meta}</div>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  )
}
