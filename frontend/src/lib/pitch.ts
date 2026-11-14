/**
 * Pitch geometry in StatsBomb units: x 0..120 along the length, y 0..80 across the width.
 * Every team attacks toward x = 120 and y = 0 is the attacking team's left touchline.
 * These are data units, not metres: the penalty area is 18 deep and 44 wide.
 */
export const PITCH = { length: 120, width: 80 } as const

/** Boundaries of the three lanes (left, centre, right) used for final-third entries. */
export const LANES = [0, 26.67, 53.33, 80] as const

export type Orientation = 'horizontal' | 'vertical'

/**
 * Pitch coordinates to SVG coordinates.
 * - horizontal: identity. Attack runs left to right; the attacking team's left wing is at the top.
 * - vertical: (x, y) -> (y, 120 - x). Attack runs bottom to top; the left wing is on the left.
 */
export function toSvg(x: number, y: number, orientation: Orientation = 'horizontal'): [number, number] {
  return orientation === 'horizontal' ? [x, y] : [y, PITCH.length - x]
}

/** The SVG rectangle covering the pitch area x0..x1, y0..y1. */
export function rectToSvg(
  x0: number,
  y0: number,
  x1: number,
  y1: number,
  orientation: Orientation = 'horizontal',
): { x: number; y: number; width: number; height: number } {
  const [ax, ay] = toSvg(x0, y0, orientation)
  const [bx, by] = toSvg(x1, y1, orientation)
  return { x: Math.min(ax, bx), y: Math.min(ay, by), width: Math.abs(bx - ax), height: Math.abs(by - ay) }
}

/**
 * Row-major cell index on a cols x rows grid (row 0 is y = 0, the attacking team's left).
 * Points on the far touchline or goal line (x = 120, y = 80) belong to the last cell.
 */
export function binIndex(x: number, y: number, cols: number, rows: number): number {
  const clamp = (v: number, n: number) => Math.min(Math.max(Math.floor(v), 0), n - 1)
  const col = clamp((x / PITCH.length) * cols, cols)
  const row = clamp((y / PITCH.width) * rows, rows)
  return row * cols + col
}

/**
 * A shot conceded, seen from the scouted team's own goal. Shots "against" arrive in the shooter's
 * frame (shooter attacks toward x = 120, y = 0 is the shooter's left). Rotating 180 degrees puts
 * them on the half the scouted team defends, with y = 0 the scouted team's own left.
 */
export function toDefensiveFrame(x: number, y: number): [number, number] {
  return [PITCH.length - x, PITCH.width - y]
}
