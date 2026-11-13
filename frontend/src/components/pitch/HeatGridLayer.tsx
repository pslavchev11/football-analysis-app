import { PITCH, rectToSvg } from '../../lib/pitch'
import { usePitch } from './context'

type HeatGridLayerProps = {
  cols: number
  rows: number
  /** Row-major, `rows * cols` long; row 0 is y = 0, the team's left. */
  cells: number[]
  /** The value drawn at full strength. Defaults to the largest cell; pass one to compare two grids. */
  max?: number
  /** Formats a cell's value for its tooltip. */
  format?: (value: number) => string
}

/** A grid of accent rectangles whose opacity carries the value. */
export function HeatGridLayer({ cols, rows, cells, max, format = (v) => v.toFixed(1) }: HeatGridLayerProps) {
  const { orientation } = usePitch()
  const top = max ?? Math.max(...cells, 0)
  const w = PITCH.length / cols
  const h = PITCH.width / rows
  return (
    <g className="fill-accent">
      {cells.map((value, i) => {
        const col = i % cols
        const row = Math.floor(i / cols)
        const strength = top > 0 ? Math.min(value / top, 1) : 0
        return (
          <rect key={i} {...rectToSvg(col * w, row * h, (col + 1) * w, (row + 1) * h, orientation)} fillOpacity={0.08 + 0.72 * strength}>
            <title>{format(value)}</title>
          </rect>
        )
      })}
    </g>
  )
}
