import type { ShotOutcome } from '../../lib/matchTabs'

/**
 * Outcome marks: a goal is the one filled volt mark, a save a white ring, a miss a grey ring, a
 * block a dashed grey ring. Fill and dash carry the outcome as well as colour (see ShotLegend).
 */
export const OUTCOME_MARKS: Record<ShotOutcome, { className: string; dash?: string }> = {
  goal: { className: 'fill-accent stroke-accent' },
  saved: { className: 'fill-ink/15 stroke-ink' },
  off: { className: 'fill-none stroke-ink-3' },
  blocked: { className: 'fill-none stroke-ink-3', dash: '2 2' },
}
