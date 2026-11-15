import { scaleLinear } from 'd3-scale'
import { useLayoutEffect, useRef, useState } from 'react'
import type { TimelinePoint } from '../../api/types'

type Series = { teamId: number; name: string; points: TimelinePoint[] }

type XgTimelineProps = {
  home: Series
  away: Series
  /** Ends of the played periods on the continuous clock, in minutes (HT, FT, ET HT, end). */
  periodEnds: number[]
  /** A match in progress: the lines stop here (minutes on the continuous clock), not at the axis end. */
  until?: number
  /** The axis reaches at least this far, so a match in progress grows into a fixed frame. */
  minEnd?: number
}

const HEIGHT = 220
const M = { top: 20, right: 12, bottom: 24, left: 36 }
const PERIOD_LABELS = ['HT', 'FT', 'ET HT', 'End']

/** The step path of one team's cumulative xG, from kick-off to the final whistle. */
function stepPath(points: TimelinePoint[], end: number, x: (v: number) => number, y: (v: number) => number): string {
  let d = `M${x(0)},${y(0)}`
  for (const p of points) d += `H${x(p.t_min)}V${y(p.xg_cum)}`
  return `${d}H${x(end)}`
}

/** The last cumulative value of a series, for the accessible name. */
const total = (s: Series) => (s.points.at(-1)?.xg_cum ?? 0).toFixed(2)

/**
 * Cumulative xG for both teams on the continuous match clock (stoppage time does not overlap the
 * next period). Home is volt, away series-2; goals are filled dots with their scorer and minute.
 * The SVG is drawn at its measured pixel width so labels stay at 12px; the height is fixed.
 */
export function XgTimeline({ home, away, periodEnds, until, minEnd = 0 }: XgTimelineProps) {
  const box = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(720)
  useLayoutEffect(() => {
    const el = box.current
    if (!el) return
    const measure = () => {
      const w = el.getBoundingClientRect().width
      if (w > 0) setWidth(Math.round(w))
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const all = [...home.points, ...away.points]
  const end = Math.max(periodEnds.at(-1) ?? 90, minEnd, until ?? 0, ...all.map((p) => p.t_min))
  const top = Math.max(0.5, ...all.map((p) => p.xg_cum))
  const x = scaleLinear().domain([0, end]).range([M.left, width - M.right])
  const y = scaleLinear().domain([0, top]).nice().range([HEIGHT - M.bottom, M.top])
  const step = width < 480 ? 30 : 15
  const xTicks = Array.from({ length: Math.floor(end / step) + 1 }, (_, i) => i * step)
  const series = [
    { ...home, line: 'stroke-accent', dot: 'fill-accent' },
    { ...away, line: 'stroke-series-2', dot: 'fill-series-2' },
  ]

  return (
    <div ref={box} className="w-full">
      <ul aria-hidden className="mb-1 flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-2">
        {series.map((s) => (
          <li key={s.teamId} className="flex items-center gap-2">
            <svg width={16} height={2} className="shrink-0">
              <line x1={0} x2={16} y1={1} y2={1} strokeWidth={2} className={s.line} />
            </svg>
            {s.name} <span className="num text-ink">{total(s)}</span>
          </li>
        ))}
      </ul>
      <svg
        width={width}
        height={HEIGHT}
        viewBox={`0 0 ${width} ${HEIGHT}`}
        role="img"
        aria-label={`Cumulative xG: ${home.name} ${total(home)}, ${away.name} ${total(away)}`}
        className="block"
      >
        <g className="fill-ink-3 text-xs">
          {y.ticks(4).map((t) => (
            <g key={t}>
              <line x1={M.left} x2={width - M.right} y1={y(t)} y2={y(t)} className="stroke-line" strokeWidth={1} />
              <text x={M.left - 6} y={y(t)} dy="0.32em" textAnchor="end" className="num">
                {t.toFixed(1)}
              </text>
            </g>
          ))}
          {xTicks.map((t) => (
            <text key={t} x={x(t)} y={HEIGHT - 6} textAnchor="middle" className="num">
              {t}'
            </text>
          ))}
        </g>
        {periodEnds.map((t, i) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={M.top - 6} y2={HEIGHT - M.bottom} className="stroke-line-strong" strokeWidth={1} />
            <text x={x(t) - 4} y={M.top - 8} textAnchor="end" className="fill-ink-2 text-xs">
              {PERIOD_LABELS[i] ?? ''}
            </text>
          </g>
        ))}
        {series.map((s) => (
          <g key={s.teamId}>
            <path d={stepPath(s.points, until ?? end, x, y)} fill="none" strokeWidth={2} className={s.line} />
            {s.points
              .filter((p) => p.goal)
              .map((p, i) => (
                <circle key={i} cx={x(p.t_min)} cy={y(p.xg_cum)} r={5} strokeWidth={1.5} className={`${s.dot} stroke-ground`}>
                  <title>{`${s.name} goal: ${p.player ?? 'unknown'}, ${p.minute}'${p.own_goal ? ' (own goal)' : ''}`}</title>
                </circle>
              ))}
          </g>
        ))}
      </svg>
    </div>
  )
}
