import type { ReactNode } from 'react'
import { cx } from '../../lib/cx'

export type TagTone = 'neutral' | 'strong' | 'accent' | 'warn' | 'bad'

const TONES: Record<TagTone, string> = {
  neutral: 'border-line-strong text-ink-2',
  strong: 'border-ink-2 font-semibold text-ink',
  accent: 'border-accent/50 text-accent',
  warn: 'border-warn/50 text-warn',
  bad: 'border-bad/50 text-bad',
}

/** An inline label. The text carries the meaning; the tone only reinforces it. */
export function Tag({ tone = 'neutral', children }: { tone?: TagTone; children: ReactNode }) {
  return (
    <span className={cx('inline-flex h-5 items-center rounded-sm border px-2 text-xs whitespace-nowrap', TONES[tone])}>
      {children}
    </span>
  )
}
