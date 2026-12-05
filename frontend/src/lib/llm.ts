/** Shapes of `/api/llm/*` and the pure logic of the model wording: no fetching, no React. */

export type ModelState = 'ready' | 'loading' | 'down'

export type LlmStatus = {
  state: ModelState
  model: string | null
  /** False when the model URL points off this machine: findings then leave it. */
  local: boolean
  playbook_notes: number
  embedder: string
}

export type GroundedLine = { text: string; finding_ids: string[]; note_ids: string[] }

export type ReasonCode = 'down' | 'loading' | 'no_findings' | 'empty_section' | 'rejected' | 'llm_error' | 'caveats'

export type GroundedSection = {
  section: string
  title: string
  lines: GroundedLine[]
  source: 'model' | 'rule_based'
  reason_code: ReasonCode | null
  reason: string | null
  attempts: number
  seconds: number
}

export type GroundedDone = {
  cache_key: string
  model: string | null
  seconds: number
  cached: boolean
  notes: { id: string; title: string }[]
}

export type PlaybookNote = { id: string; title: string; applies_to: string[]; body: string }

export type AskLine = { text: string; fact_ids: string[] }
export type AskResponse = {
  intent: string
  lines: AskLine[]
  facts: { id: string; text: string }[]
  source: 'model' | 'rule_based'
}

export type Wording = 'rules' | 'model'

/** The wording is in the URL (`?w=model`), like everything else the hub shows. */
export function readWording(params: URLSearchParams): Wording {
  return params.get('w') === 'model' ? 'model' : 'rules'
}

export function writeWording(params: URLSearchParams, wording: Wording): URLSearchParams {
  const next = new URLSearchParams(params)
  if (wording === 'model') next.set('w', 'model')
  else next.delete('w')
  return next
}

/** Why the model cannot be used right now, in the words shown next to the disabled control. */
export function unavailableReason(status: LlmStatus | undefined, statusFailed: boolean): string | null {
  if (statusFailed) return 'The model status cannot be read.'
  if (!status) return 'Checking the model.'
  if (status.state === 'loading') return 'Model is loading.'
  if (status.state === 'down') return 'Start the model with make llm.'
  return null
}

/** The line under a model-worded report. A hosted model must not read as a local one. */
export function wordingCredit(model: string | null, local: boolean): string {
  const where = local ? 'a local language model' : 'a hosted language model (findings were sent off this machine)'
  return `Wording by ${where}${model ? ` (${model})` : ''}. Every number is checked against the cited findings.`
}

/**
 * A section that should say it fell back. A section with no findings, the caveats, and a report
 * with nothing to rephrase are rule-based by design, not by failure.
 */
export function fellBack(section: GroundedSection): boolean {
  return (
    section.source === 'rule_based' &&
    section.reason_code !== null &&
    section.reason_code !== 'caveats' &&
    section.reason_code !== 'empty_section'
  )
}

export type ReportStream = {
  phase: 'streaming' | 'done' | 'busy' | 'failed'
  sections: GroundedSection[]
  done: GroundedDone | null
  /** Shown for `busy` and `failed`. */
  message: string | null
  /** When the section now being written was started (ms), for the elapsed counter. */
  waitingSince: number
}

export type StreamEvent =
  | { type: 'section'; section: GroundedSection; at: number }
  | { type: 'done'; done: GroundedDone }
  | { type: 'busy'; message: string }
  | { type: 'failed' }

export const startStream = (at: number): ReportStream => ({
  phase: 'streaming',
  sections: [],
  done: null,
  message: null,
  waitingSince: at,
})

export const STREAM_FAILED = 'The report could not be loaded. Is the API running?'

export function streamReducer(state: ReportStream, event: StreamEvent): ReportStream {
  switch (event.type) {
    case 'section':
      return { ...state, sections: [...state.sections, event.section], waitingSince: event.at }
    case 'done':
      return { ...state, phase: 'done', done: event.done }
    case 'busy':
      return { ...state, phase: 'busy', message: event.message }
    case 'failed':
      // After `done` the server closes the stream; that close is not a failure.
      return state.phase === 'done' ? state : { ...state, phase: 'failed', message: STREAM_FAILED }
  }
}

/** Whole seconds since `since`, never negative. */
export function elapsedSeconds(since: number, now: number): number {
  return Math.max(0, Math.floor((now - since) / 1000))
}

export const MAX_QUESTION = 300

export const EXAMPLE_QUESTIONS = [
  'How do they play?',
  'What is their PPDA?',
  'Who are their most dangerous players?',
  'How good are they at set pieces?',
] as const
