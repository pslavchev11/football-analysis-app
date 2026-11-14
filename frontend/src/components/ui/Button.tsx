import type { ComponentProps } from 'react'
import { cx } from '../../lib/cx'

type ButtonProps = ComponentProps<'button'> & {
  /** `primary` is the one main action on a screen; everything else is `quiet`. */
  variant?: 'primary' | 'quiet'
  size?: 'sm' | 'md'
}

export function Button({ variant = 'quiet', size = 'md', type = 'button', className, ...rest }: ButtonProps) {
  return (
    <button
      type={type}
      className={cx(
        'inline-flex shrink-0 items-center justify-center gap-1.5 rounded-sm px-3 text-sm font-semibold whitespace-nowrap',
        'transition-[background-color,filter] duration-150 ease-out active:translate-y-px',
        'disabled:pointer-events-none disabled:opacity-50',
        size === 'sm' ? 'h-7' : 'h-8',
        variant === 'primary'
          ? 'bg-accent text-accent-ink hover:brightness-110'
          : 'border border-line-strong text-ink hover:bg-raised',
        className,
      )}
      {...rest}
    />
  )
}
