import { describe, expect, it } from 'vitest'
import {
  type GroundedSection,
  type LlmStatus,
  STREAM_FAILED,
  elapsedSeconds,
  fellBack,
  readWording,
  startStream,
  streamReducer,
  unavailableReason,
  wordingCredit,
  writeWording,
} from './llm'

const status = (state: LlmStatus['state']): LlmStatus => ({
  state,
  model: state === 'ready' ? 'Ministral-3-8B' : null,
  local: true,
  playbook_notes: 18,
  embedder: 'BAAI/bge-small-en-v1.5',
})

const section = (over: Partial<GroundedSection> = {}): GroundedSection => ({
  section: 'how_they_play',
  title: 'How they play',
  lines: [{ text: 'Avoid risky passes across your own third.', finding_ids: ['F03'], note_ids: [] }],
  source: 'model',
  reason_code: null,
  reason: null,
  attempts: 1,
  seconds: 12.5,
  ...over,
})

describe('wording in the URL', () => {
  it('defaults to the rule-based report', () => {
    expect(readWording(new URLSearchParams(''))).toBe('rules')
    expect(readWording(new URLSearchParams('w=nonsense'))).toBe('rules')
    expect(readWording(new URLSearchParams('w=model'))).toBe('model')
  })

  it('keeps the other parameters', () => {
    expect(writeWording(new URLSearchParams('n=3'), 'model').toString()).toBe('n=3&w=model')
    expect(writeWording(new URLSearchParams('n=3&w=model'), 'rules').toString()).toBe('n=3')
  })
})

describe('unavailableReason', () => {
  it('says how to start a model that is down, and that loading is not down', () => {
    expect(unavailableReason(status('down'), false)).toBe('Start the model with make llm.')
    expect(unavailableReason(status('loading'), false)).toBe('Model is loading.')
    expect(unavailableReason(status('ready'), false)).toBeNull()
  })

  it('covers the status not being known', () => {
    expect(unavailableReason(undefined, false)).toBe('Checking the model.')
    expect(unavailableReason(undefined, true)).toBe('The model status cannot be read.')
  })
})

describe('wordingCredit', () => {
  it('names the model and never calls a hosted one local', () => {
    expect(wordingCredit('Ministral-3-8B', true)).toBe(
      'Wording by a local language model (Ministral-3-8B). Every number is checked against the cited findings.',
    )
    expect(wordingCredit(null, false)).toContain('hosted language model (findings were sent off this machine).')
  })
})

describe('fellBack', () => {
  it('is true only when the model was meant to write the section', () => {
    expect(fellBack(section())).toBe(false)
    expect(fellBack(section({ source: 'rule_based', reason_code: 'rejected' }))).toBe(true)
    expect(fellBack(section({ source: 'rule_based', reason_code: 'llm_error' }))).toBe(true)
    expect(fellBack(section({ source: 'rule_based', reason_code: 'down' }))).toBe(true)
    expect(fellBack(section({ source: 'rule_based', reason_code: 'caveats' }))).toBe(false)
    expect(fellBack(section({ source: 'rule_based', reason_code: 'empty_section' }))).toBe(false)
  })
})

describe('streamReducer', () => {
  const done = { cache_key: 'k', model: 'Ministral-3-8B', seconds: 80, cached: false, notes: [] }

  it('collects sections in arrival order and restarts the counter at each one', () => {
    let state = startStream(1_000)
    state = streamReducer(state, { type: 'section', section: section(), at: 13_500 })
    state = streamReducer(state, { type: 'section', section: section({ section: 'caveats' }), at: 20_000 })
    expect(state.sections.map((s) => s.section)).toEqual(['how_they_play', 'caveats'])
    expect(state.waitingSince).toBe(20_000)
    expect(state.phase).toBe('streaming')
  })

  it('treats the close after done as the end, not as a failure', () => {
    const finished = streamReducer(startStream(0), { type: 'done', done })
    expect(finished.phase).toBe('done')
    expect(streamReducer(finished, { type: 'failed' })).toBe(finished)
  })

  it('reports a busy model and a broken stream', () => {
    const busy = streamReducer(startStream(0), { type: 'busy', message: 'The model is busy with another report.' })
    expect([busy.phase, busy.message]).toEqual(['busy', 'The model is busy with another report.'])
    const failed = streamReducer(startStream(0), { type: 'failed' })
    expect([failed.phase, failed.message]).toEqual(['failed', STREAM_FAILED])
  })
})

describe('elapsedSeconds', () => {
  it('counts whole seconds and never goes negative', () => {
    expect(elapsedSeconds(1_000, 13_900)).toBe(12)
    expect(elapsedSeconds(5_000, 1_000)).toBe(0)
  })
})
