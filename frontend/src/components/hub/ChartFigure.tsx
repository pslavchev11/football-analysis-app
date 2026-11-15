import { type ReactNode, useEffect, useRef } from 'react'
import type { Finding } from '../../api/types'
import { cx } from '../../lib/cx'
import { figureMatches } from '../../lib/evidence'

type ChartFigureProps = {
  title: string
  /** One sentence computed from the same data as the chart; the chart's text equivalent. */
  summary: string
  /** The chart endpoint this figure draws, matched against a finding's `evidence.chart`. */
  chartName: string
  /** The figure's chart parameters; a finding's `evidence.params` must agree with every one it names. */
  chartParams?: Record<string, string | number | boolean>
  /** The finding selected with `?f=`, if any. */
  selected?: Finding | null
  children: ReactNode
  className?: string
}

/**
 * Every chart sits in a figure with a title and a one-sentence summary. When the selected finding's
 * evidence is this chart, the figure is outlined and scrolled into view once per finding.
 */
export function ChartFigure({ title, summary, chartName, chartParams, selected, children, className }: ChartFigureProps) {
  const ref = useRef<HTMLElement>(null)
  const highlighted = figureMatches(selected, chartName, chartParams)
  const selectedId = highlighted ? selected!.id : null

  // Keyed on the finding ID, not on data: a refetch must not drag the page back to the figure.
  useEffect(() => {
    if (selectedId) ref.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [selectedId])

  return (
    <figure
      ref={ref}
      className={cx('m-0 min-w-0 rounded-sm p-3 outline-offset-0', highlighted ? 'outline outline-accent' : 'outline-none', className)}
    >
      <figcaption className="mb-2">
        <span className="block text-sm font-semibold text-ink">{title}</span>
        <span className="block text-sm text-ink-2">{summary}</span>
      </figcaption>
      {children}
    </figure>
  )
}
