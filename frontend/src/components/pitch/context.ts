import { createContext, useContext } from 'react'
import type { Orientation } from '../../lib/pitch'

export type PitchFrame = {
  orientation: Orientation
  /**
   * Pitch units per screen pixel. SVG text scales with the viewBox, so layers size labels as
   * `12 * unitsPerPx` to hold them at 12px on screen whatever size the pitch is drawn at.
   */
  unitsPerPx: number
}

export const PitchContext = createContext<PitchFrame | null>(null)

/** For layers: the frame of the Pitch they are drawn in. */
export function usePitch(): PitchFrame {
  const frame = useContext(PitchContext)
  if (!frame) throw new Error('Pitch layers must be rendered inside <Pitch>')
  return frame
}

/** Label sizes in screen pixels, matching the type ramp's 12 and 13 steps. */
export const LABEL_PX = { small: 12, medium: 13 } as const
