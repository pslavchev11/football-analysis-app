import { SHOT_OUTCOME_LABELS, type ShotOutcome } from '../../lib/matchTabs'
import { OUTCOME_MARKS } from './marks'

const ORDER: ShotOutcome[] = ['goal', 'saved', 'off', 'blocked']

/** The key to a ShotLayer coloured by outcome, and to what a mark's size means. */
export function ShotLegend() {
  return (
    <ul aria-label="Shot map key" className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-2">
      {ORDER.map((outcome) => (
        <li key={outcome} className="flex items-center gap-1.5">
          <svg viewBox="-6 -6 12 12" className="size-3" aria-hidden>
            <circle r={4.5} strokeWidth={1.5} strokeDasharray={OUTCOME_MARKS[outcome].dash} className={OUTCOME_MARKS[outcome].className} />
          </svg>
          {SHOT_OUTCOME_LABELS[outcome]}
        </li>
      ))}
      <li className="text-ink-3">Size is xG. Penalties are not drawn.</li>
    </ul>
  )
}
