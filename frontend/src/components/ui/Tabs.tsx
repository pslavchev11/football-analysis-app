import { useRef } from 'react'
import { cx } from '../../lib/cx'
import { focusByRole, rovingTarget } from '../../lib/roving'

export type TabItem<Id extends string = string> = { id: Id; label: string }

type TabsProps<Id extends string> = {
  items: TabItem<Id>[]
  value: Id
  onChange: (id: Id) => void
  /** Names the tab list for assistive tech, e.g. "Opponent sections". */
  label: string
}

/**
 * Tab strip only. The caller renders the panel for `value` (give it `role="tabpanel"`). On a narrow
 * screen the strip scrolls sideways; its line is an inset shadow so the scroller cannot clip the
 * active tab's 2px underline.
 */
export function Tabs<Id extends string>({ items, value, onChange, label }: TabsProps<Id>) {
  const list = useRef<HTMLDivElement>(null)
  return (
    <div ref={list} role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto px-1 shadow-[inset_0_-1px_0_var(--color-line)] [scrollbar-width:none]">
      {items.map((item, index) => {
        const active = item.id === value
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={active}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(item.id)}
            onKeyDown={(event) => {
              const next = rovingTarget(event, index, items.length)
              if (next === null) return
              event.preventDefault()
              onChange(items[next].id)
              focusByRole(list.current, 'tab', next)
            }}
            className={cx(
              'h-9 shrink-0 border-b-2 px-2 text-xs font-semibold desk:px-3 tracking-[0.04em] uppercase transition-colors duration-150 ease-out',
              active ? 'border-accent text-ink' : 'border-transparent text-ink-2 hover:text-ink',
            )}
          >
            {item.label}
          </button>
        )
      })}
    </div>
  )
}
