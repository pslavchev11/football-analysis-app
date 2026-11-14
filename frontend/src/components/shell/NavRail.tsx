import type { Icon } from '@phosphor-icons/react'
import { NavLink, useLocation } from 'react-router'
import { cx } from '../../lib/cx'

export type NavItem = {
  to: string
  label: string
  icon: Icon
  /** Other path prefixes that belong to this section, e.g. "/c/" for Opponents. */
  sections?: string[]
}

/** The attribution StatsBomb requires wherever its data is shown. */
export const DATA_ATTRIBUTION = 'Data: StatsBomb Open Data'

export function NavRail({ items }: { items: NavItem[] }) {
  const { pathname } = useLocation()
  return (
    <nav aria-label="Main" className="flex h-full flex-col">
      <div className="flex h-12 shrink-0 items-center justify-center border-b border-line px-4 desk:justify-start">
        <span className="display text-xl" aria-label="ScoutIQ">
          <span className="hidden desk:inline">Scout</span>
          <span className="text-accent">IQ</span>
        </span>
      </div>
      <ul className="flex flex-1 flex-col gap-0.5 p-2">
        {items.map(({ to, label, icon: ItemIcon, sections }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={to === '/'}
              title={label}
              className={({ isActive: exact }) => {
                const isActive = exact || (sections ?? []).some((prefix) => pathname.startsWith(prefix))
                return cx(
                  'flex h-9 items-center justify-center gap-3 rounded-sm px-3 transition-colors duration-150 ease-out desk:justify-start',
                  isActive ? 'bg-raised font-semibold text-ink' : 'text-ink-2 hover:bg-raised hover:text-ink',
                )
              }}
            >
              <ItemIcon size={18} weight="regular" aria-hidden className="shrink-0" />
              <span className="sr-only desk:not-sr-only">{label}</span>
            </NavLink>
          </li>
        ))}
      </ul>
      {/* The collapsed rail has no room for this line; TopBar shows it there instead. */}
      <p className="hidden px-4 py-3 text-xs text-ink-3 desk:block">{DATA_ATTRIBUTION}</p>
    </nav>
  )
}
