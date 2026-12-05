import { useRef } from 'react'
import { cx } from '../../lib/cx'
import { focusByRole, rovingTarget } from '../../lib/roving'

export type SegmentedOption<Value extends string = string> = {
  value: Value
  label: string
  /** Cannot be chosen right now. Say why next to the control; a greyed label explains nothing. */
  disabled?: boolean
}

type SegmentedProps<Value extends string> = {
  options: SegmentedOption<Value>[]
  value: Value
  onChange: (value: Value) => void
  /** Names the group for assistive tech, e.g. "Sample". */
  label: string
  /** Also writes the label beside the control, for a choice that is not explained by its options. */
  showLabel?: boolean
}

/** A small exclusive choice, such as "All / Last 5 / Last 3". */
export function Segmented<Value extends string>({ options, value, onChange, label, showLabel }: SegmentedProps<Value>) {
  const group = useRef<HTMLDivElement>(null)
  const control = (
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
            disabled={option.disabled}
            onClick={() => onChange(option.value)}
            onKeyDown={(event) => {
              const next = rovingTarget(event, index, options.length)
              if (next === null) return
              event.preventDefault()
              if (options[next].disabled) return
              onChange(options[next].value)
              focusByRole(group.current, 'radio', next)
            }}
            className={cx(
              'h-7 px-3 text-sm whitespace-nowrap transition-colors duration-150 ease-out',
              'disabled:pointer-events-none disabled:opacity-50',
              checked ? 'bg-ink-2 font-semibold text-ground' : 'text-ink-2 hover:text-ink',
            )}
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
  if (!showLabel) return control
  return (
    <span className="inline-flex items-center gap-2 text-sm text-ink-2">
      <span aria-hidden>{label}</span>
      {control}
    </span>
  )
}
