import type { ComponentProps, ReactNode } from 'react'
import { cx } from '../../lib/cx'

const CONTROL =
  'h-8 min-w-0 rounded-sm border border-line-strong bg-raised px-2 text-base text-ink transition-colors duration-150 ease-out hover:border-ink-2 disabled:pointer-events-none disabled:opacity-50'

type FieldProps = {
  /** Always visible, beside the control's top edge. A placeholder is not a label. */
  label: string
  children: ReactNode
  className?: string
}

/** A labelled form control. The label wraps the control, so clicking it focuses the control. */
export function Field({ label, children, className }: FieldProps) {
  return (
    <label className={cx('flex min-w-0 flex-col gap-1 text-sm text-ink-2', className)}>
      {label}
      {children}
    </label>
  )
}

export type SelectOption = { value: string; label: string }

type SelectProps = Omit<ComponentProps<'select'>, 'onChange' | 'value'> & {
  options: SelectOption[]
  value: string
  onChange: (value: string) => void
  /** Shown as a disabled first entry while nothing is chosen. */
  placeholder?: string
}

/** A native select: the list can be hundreds of matches long and the platform's picker handles that. */
export function Select({ options, value, onChange, placeholder, className, ...rest }: SelectProps) {
  return (
    <select value={value} onChange={(event) => onChange(event.target.value)} className={cx(CONTROL, 'pr-1', className)} {...rest}>
      {placeholder && (
        <option value="" disabled>
          {placeholder}
        </option>
      )}
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  )
}

type TextInputProps = Omit<ComponentProps<'input'>, 'onChange' | 'value'> & {
  value: string
  onChange: (value: string) => void
}

/** A one-line input for text, numbers and dates; numbers and dates are set in the numeric face. */
export function TextInput({ value, onChange, type = 'text', className, ...rest }: TextInputProps) {
  return (
    <input
      type={type}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className={cx(CONTROL, type !== 'text' && 'num', className)}
      {...rest}
    />
  )
}
