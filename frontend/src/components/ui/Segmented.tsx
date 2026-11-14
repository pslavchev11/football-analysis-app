import { useRef } from 'react'
import { cx } from '../../lib/cx'
import { focusByRole, rovingTarget } from '../../lib/roving'

export type SegmentedOption<Value extends string = string> = { value: Value; label: string }

type SegmentedProps<Value extends string> = {
  options: SegmentedOption<Value>[]
  value: Value
  onChange: (value: Value) => void
  /** Names the group for assistive tech, e.g. "Sample". */
  label: string
}

/** A small exclusive choice, such as "All / Last 5 / Last 3". */
export function Segmented<Value extends string>({ options, value, onChange, label }: SegmentedProps<Value>) {
  const group = useRef<HTMLDivElement>(null)
  return (
    <div
      ref={group}
      role="radiogroup"
      aria-label={label}
      className="inline-flex divide-x divide-line-strong rounded-sm border border-line-strong"
    >
      {options.map((option, index) => {
        const checked = option.value === value
        return (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={checked}
            tabIndex={checked ? 0 : -1}
            onClick={() => onChange(option.value)}
            onKeyDown={(event) => {
              const next = rovingTarget(event, index, options.length)
              if (next === null) return
              event.preventDefault()
              onChange(options[next].value)
              focusByRole(group.current, 'radio', next)
            }}
            className={cx(
              'h-7 px-3 text-sm whitespace-nowrap transition-colors duration-150 ease-out',
              checked ? 'bg-ink-2 font-semibold text-ground' : 'text-ink-2 hover:text-ink',
            )}
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}
