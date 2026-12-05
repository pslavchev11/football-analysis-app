import { CaretLeft, CaretRight } from '@phosphor-icons/react'
import { useLayoutEffect, useRef, useState } from 'react'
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

/** A caret button at one end of an overflowing strip; it scrolls the strip by most of its width. */
function ScrollCue({ side, onClick }: { side: 'left' | 'right'; onClick: () => void }) {
  const Caret = side === 'left' ? CaretLeft : CaretRight
  return (
    <button
      type="button"
      // Keyboard users move between tabs with the arrow keys, which scroll the focused tab into view.
      tabIndex={-1}
      aria-hidden
      title={side === 'left' ? 'Earlier tabs' : 'More tabs'}
      onClick={onClick}
      className={cx(
        'absolute top-0 flex h-9 w-8 items-center justify-center border-line bg-ground text-ink-2 hover:text-ink',
        side === 'left' ? 'left-0 border-r' : 'right-0 border-l',
      )}
    >
      <Caret size={14} weight="bold" />
    </button>
  )
}

/**
 * Tab strip only. The caller renders the panel for `value` (give it `role="tabpanel"`). When the
 * tabs do not fit, the strip scrolls sideways and never clips silently: a caret button marks each
 * end that has tabs out of view. The strip's line is an inset shadow so the scroller cannot clip
 * the active tab's 2px underline.
 */
export function Tabs<Id extends string>({ items, value, onChange, label }: TabsProps<Id>) {
  const list = useRef<HTMLDivElement>(null)
  const [hidden, setHidden] = useState({ left: false, right: false })
  useLayoutEffect(() => {
    const el = list.current
    if (!el) return
    const measure = () => {
      const left = el.scrollLeft > 1
      const right = el.scrollLeft + el.clientWidth < el.scrollWidth - 1
      setHidden((prev) => (prev.left === left && prev.right === right ? prev : { left, right }))
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    el.addEventListener('scroll', measure, { passive: true })
    return () => {
      observer.disconnect()
      el.removeEventListener('scroll', measure)
    }
  }, [items.length])
  const scrollBy = (direction: 1 | -1) => list.current?.scrollBy({ left: direction * list.current.clientWidth * 0.8, behavior: 'smooth' })

  return (
    <div className="relative">
    <div ref={list} role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto px-1 shadow-[inset_0_-1px_0_var(--color-line)] [scrollbar-width:thin]">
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
      {hidden.left && <ScrollCue side="left" onClick={() => scrollBy(-1)} />}
      {hidden.right && <ScrollCue side="right" onClick={() => scrollBy(1)} />}
    </div>
  )
}
