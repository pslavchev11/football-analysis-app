/** The model wording's API: status, the grounded report as one stream, ask, playbook, feedback. */
import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import {
  type AskResponse,
  type GroundedDone,
  type GroundedSection,
  type LlmStatus,
  type PlaybookNote,
  type ReportStream,
  type StreamEvent,
  startStream,
  streamReducer,
} from '../lib/llm'
import { type Sample, sampleToApi } from '../lib/sample'
import { apiGet, apiPost } from './client'

/** Polled, because the model is started and stopped outside the app and takes a while to load. */
export const useLlmStatus = () =>
  useQuery({
    queryKey: ['llm-status'],
    queryFn: () => apiGet<LlmStatus>('/llm/status'),
    refetchInterval: 10_000,
    staleTime: 0,
  })

function parse<T>(event: Event): T | null {
  try {
    return JSON.parse((event as MessageEvent<string>).data) as T
  } catch {
    return null
  }
}

/** Opening is delayed a moment so a mount that is undone at once (a fast tab switch, React's
 * development double-mount) never reaches the server: a request that starts a generation holds
 * the model until its current section is written, even after the browser has gone. */
const OPEN_DELAY = 150

/**
 * The grounded report, section by section, over one `EventSource`. The stream is closed on
 * `done`, on an error, and on unmount. `attempt` reopens it; a `refresh` attempt bypasses the
 * server's cache.
 */
export function useGroundedReport(
  teamId: number,
  cid: number,
  sid: number,
  sample: Sample,
  enabled: boolean,
  attempt: { n: number; refresh: boolean },
): ReportStream | null {
  const search = new URLSearchParams({ competition_id: String(cid), season_id: String(sid) })
  for (const [key, value] of Object.entries(sampleToApi(sample))) search.set(key, String(value))
  if (attempt.refresh) search.set('refresh', '1')
  const url = `/api/teams/${teamId}/report/grounded?${search.toString()}`
  const key = `${url}#${attempt.n}`
  // The state belongs to one stream: after the sample changes, the old sections are not this report's.
  const [held, setHeld] = useState<{ key: string; stream: ReportStream } | null>(null)

  useEffect(() => {
    if (!enabled) return
    let source: EventSource | null = null
    const apply = (event: StreamEvent) =>
      setHeld((current) => {
        const stream = current?.key === key ? current.stream : startStream(Date.now())
        return { key, stream: streamReducer(stream, event) }
      })
    const timer = window.setTimeout(() => {
      setHeld({ key, stream: startStream(Date.now()) })
      source = new EventSource(url)
      source.addEventListener('section', (event) => {
        const section = parse<GroundedSection>(event)
        if (section) apply({ type: 'section', section, at: Date.now() })
      })
      source.addEventListener('done', (event) => {
        source?.close() // the server ends the stream here; without this the browser would reconnect
        const done = parse<GroundedDone>(event)
        apply(done ? { type: 'done', done } : { type: 'failed' })
      })
      source.addEventListener('error', (event) => {
        source?.close() // never auto-reconnect: a reconnect would start the generation again
        const refused = 'data' in event ? parse<{ code: string; message: string }>(event) : null
        apply(refused?.code === 'busy' ? { type: 'busy', message: refused.message } : { type: 'failed' })
      })
    }, OPEN_DELAY)
    return () => {
      window.clearTimeout(timer)
      source?.close()
    }
  }, [url, key, enabled])

  if (!enabled) return null
  return held?.key === key ? held.stream : null
}

type AskBody = { question: string; competition_id: number; season_id: number; last_n?: number; venue?: string }

export function useAsk(teamId: number, cid: number, sid: number, sample: Sample) {
  return useMutation({
    mutationFn: (question: string) =>
      apiPost<AskResponse>(`/teams/${teamId}/ask`, undefined, {
        question,
        competition_id: cid,
        season_id: sid,
        ...sampleToApi(sample),
      } satisfies AskBody),
  })
}

/** A note never changes within a session; it is fetched when its chip is first opened. */
export const usePlaybookNote = (noteId: string, enabled: boolean) =>
  useQuery({
    queryKey: ['playbook-note', noteId],
    queryFn: () => apiGet<PlaybookNote>(`/playbook/${noteId}`),
    enabled,
    staleTime: Infinity,
  })

export type FeedbackBody = {
  cache_key: string
  section: string
  line_index: number
  rating: 1 | -1
  comment?: string
}

export const sendFeedback = (body: FeedbackBody) => apiPost<{ ok: boolean }>('/llm/feedback', undefined, body)
