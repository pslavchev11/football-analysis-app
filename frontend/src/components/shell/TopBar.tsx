import { type ReactNode, useContext } from 'react'
import { createPortal } from 'react-dom'
import { Link } from 'react-router'
import { DATA_ATTRIBUTION } from './NavRail'
import { TopBarSlotContext } from './topBarSlot'

export type Crumb = { label: ReactNode; to?: string }

export function Breadcrumb({ items }: { items: Crumb[] }) {
  return (
    <nav aria-label="Breadcrumb" className="min-w-0">
      <ol className="flex items-center gap-2 text-sm">
        {items.map((item, i) => {
          const last = i === items.length - 1
          return (
            <li key={i} className="flex min-w-0 items-center gap-2">
              {i > 0 && (
                <span aria-hidden className="text-ink-3">
                  /
                </span>
              )}
              {item.to && !last ? (
                <Link to={item.to} className="truncate text-ink-2 hover:text-ink">
                  {item.label}
                </Link>
              ) : (
                <span aria-current={last ? 'page' : undefined} className="truncate text-ink">
                  {item.label}
                </span>
              )}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

type TopBarProps = {
  /** Left slot: normally a Breadcrumb. */
  left?: ReactNode
  /** Right slot. */
  children?: ReactNode
}

export function TopBar({ left, children }: TopBarProps) {
  return (
    <header className="flex min-w-0 items-center justify-between gap-4 border-b border-line px-4 print:hidden">
      {left}
      <div className="flex shrink-0 items-center gap-3">
        {children}
        <span className="text-xs text-ink-3 desk:hidden">{DATA_ATTRIBUTION}</span>
      </div>
    </header>
  )
}


/** Puts page controls, such as the hub's sample control, into the right side of the top bar. */
export function TopBarActions({ children }: { children: ReactNode }) {
  const slot = useContext(TopBarSlotContext)
  return slot ? createPortal(children, slot) : null
}
