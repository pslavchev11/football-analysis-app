import { ArrowRight, ArrowUp } from '@phosphor-icons/react'
import { type ReactNode, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { PITCH, type Orientation } from '../../lib/pitch'
import { PitchContext } from './context'

/** Room around the outline for the goals and for line strokes that sit on the edge. */
const PAD = 2

type PitchProps = {
  orientation?: Orientation
  /** `attacking` crops to x 60..120, `defending` to x 0..60 (the half the scouted team defends). */
  half?: 'attacking' | 'defending' | 'full'
  /** Says what is plotted, e.g. "Spain shots, final against England". */
  'aria-label': string
  /** Layers: ShotLayer, HeatGridLayer, NetworkLayer, ZoneLayer. Drawn over the markings. */
  children?: ReactNode
}

/**
 * The pitch, in StatsBomb units (120 x 80, penalty area 18 x 44), always attacking toward x = 120.
 * Horizontal: attack left to right, the attacking team's left wing at the top.
 * Vertical: attack bottom to top, the left wing on the left.
 *
 * Markings are written once in pitch coordinates and placed by the group transform; for the
 * vertical case that transform is the matrix form of lib/pitch `toSvg`: (x, y) -> (y, 120 - x).
 */
export function Pitch({ orientation = 'horizontal', half = 'full', 'aria-label': ariaLabel, children }: PitchProps) {
  const svg = useRef<SVGSVGElement>(null)
  const horizontal = orientation === 'horizontal'
  const attacking = half === 'attacking'
  const defending = half === 'defending'
  const fromX = attacking ? PITCH.length / 2 : 0
  const shown = half === 'full' ? PITCH.length : PITCH.length / 2

  // The crop edge of a half view is the halfway line, so it gets little padding.
  const padStart = attacking ? 0.5 : PAD
  const padEnd = defending ? 0.5 : PAD
  const box = horizontal
    ? { x: fromX - padStart, y: -PAD, w: shown + padStart + padEnd, h: PITCH.width + 2 * PAD }
    : { x: -PAD, y: defending ? PITCH.length / 2 - 0.5 : -PAD, w: PITCH.width + 2 * PAD, h: shown + padStart + padEnd }

  const [unitsPerPx, setUnitsPerPx] = useState(0.25)
  useLayoutEffect(() => {
    const el = svg.current
    if (!el) return
    const measure = () => {
      const width = el.getBoundingClientRect().width
      if (width > 0) setUnitsPerPx(box.w / width)
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [box.w])

  const frame = useMemo(() => ({ orientation, unitsPerPx }), [orientation, unitsPerPx])
  const DirectionArrow = horizontal ? ArrowRight : ArrowUp

  return (
    <figure className="m-0">
      <svg
        ref={svg}
        role="img"
        aria-label={ariaLabel}
        viewBox={`${box.x} ${box.y} ${box.w} ${box.h}`}
        style={{ aspectRatio: `${box.w} / ${box.h}` }}
        className="block h-auto w-full"
      >
        <g
          transform={horizontal ? undefined : `matrix(0 -1 1 0 0 ${PITCH.length})`}
          className="fill-none stroke-pitch-line"
          strokeWidth={1}
        >
          <rect x={0} y={0} width={PITCH.length} height={PITCH.width} className="fill-pitch" vectorEffect="non-scaling-stroke" />
          {/* halfway line, centre circle and spot */}
          <path d="M60 0V80" vectorEffect="non-scaling-stroke" />
          <circle cx={60} cy={40} r={10} vectorEffect="non-scaling-stroke" />
          <circle cx={60} cy={40} r={0.4} className="fill-pitch-line stroke-none" />
          {/* defended end: penalty area, six-yard box, spot, arc, goal */}
          <rect x={0} y={18} width={18} height={44} vectorEffect="non-scaling-stroke" />
          <rect x={0} y={30} width={6} height={20} vectorEffect="non-scaling-stroke" />
          <circle cx={12} cy={40} r={0.4} className="fill-pitch-line stroke-none" />
          <path d="M18 32A10 10 0 0 1 18 48" vectorEffect="non-scaling-stroke" />
          <rect x={-1.5} y={36} width={1.5} height={8} vectorEffect="non-scaling-stroke" />
          {/* attacked end */}
          <rect x={102} y={18} width={18} height={44} vectorEffect="non-scaling-stroke" />
          <rect x={114} y={30} width={6} height={20} vectorEffect="non-scaling-stroke" />
          <circle cx={108} cy={40} r={0.4} className="fill-pitch-line stroke-none" />
          <path d="M102 32A10 10 0 0 0 102 48" vectorEffect="non-scaling-stroke" />
          <rect x={120} y={36} width={1.5} height={8} vectorEffect="non-scaling-stroke" />
        </g>
        <PitchContext.Provider value={frame}>{children}</PitchContext.Provider>
      </svg>
      <figcaption className="mt-1 flex items-center gap-1 text-xs text-ink-3">
        Attack
        <DirectionArrow size={12} weight="bold" aria-hidden />
      </figcaption>
    </figure>
  )
}
