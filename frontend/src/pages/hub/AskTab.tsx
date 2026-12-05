import { useEffect, useState } from 'react'
import { useAsk, useLlmStatus } from '../../api/llm'
import { ModelStatus } from '../../components/llm/ModelStatus'
import { Button } from '../../components/ui/Button'
import { ErrorState } from '../../components/ui/ErrorState'
import { Field, TextInput } from '../../components/ui/Field'
import { Skeleton } from '../../components/ui/Skeleton'
import { Tag } from '../../components/ui/Tag'
import { EXAMPLE_QUESTIONS, MAX_QUESTION, elapsedSeconds, unavailableReason } from '../../lib/llm'
import { useHub } from './context'

/**
 * One question at a time, no history. The model picks one of a fixed set of queries, the backend
 * runs it, and the model phrases the result; "Built from" shows the facts the answer rests on.
 */
export default function AskTab() {
  const { teamId, cid, sid, sample, profile } = useHub()
  const status = useLlmStatus()
  const ask = useAsk(teamId, cid, sid, sample)
  const [question, setQuestion] = useState('')
  const [asked, setAsked] = useState<{ text: string; at: number } | null>(null)
  const reason = unavailableReason(status.data, status.isError)
  const blocked = reason !== null || ask.isPending

  const submit = (text: string) => {
    const clean = text.trim()
    if (!clean || blocked) return
    setQuestion(clean)
    setAsked({ text: clean, at: Date.now() })
    ask.mutate(clean)
  }

  const answer = ask.data
  return (
    <div className="max-w-3xl px-4 py-4">
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          submit(question)
        }}
      >
        <Field label={`Ask about ${profile.team.name ?? 'this opponent'}`} className="min-w-0 flex-1 basis-80">
          <TextInput value={question} onChange={setQuestion} maxLength={MAX_QUESTION} autoComplete="off" />
        </Field>
        <Button variant="primary" type="submit" disabled={blocked || !question.trim()}>
          Ask
        </Button>
      </form>
      <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
        <ModelStatus status={status.data} failed={status.isError} />
        <span className="num ml-auto text-xs text-ink-3">
          {question.length}/{MAX_QUESTION}
        </span>
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        {EXAMPLE_QUESTIONS.map((example) => (
          <Button key={example} size="sm" disabled={blocked} onClick={() => submit(example)}>
            {example}
          </Button>
        ))}
      </div>

      <section aria-label="Answer" aria-live="polite" className="mt-6">
        {ask.isPending && asked && <Pending since={asked.at} />}
        {ask.error && !ask.isPending && (
          <ErrorState message={ask.error.message} onRetry={asked ? () => submit(asked.text) : undefined} />
        )}
        {answer && !ask.isPending && !ask.error && (
          <>
            <h2 className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line pb-1">
              <span className="display text-xl">{asked?.text}</span>
              {answer.source === 'rule_based' && answer.facts.length > 0 && (
                <span className="inline-flex items-center gap-2 text-sm font-normal text-ink-3">
                  <Tag>Rule-based wording</Tag>
                  The model&apos;s wording did not pass the number and name checks.
                </span>
              )}
            </h2>
            <ul className="flex flex-col gap-1.5">
              {answer.lines.map((line, i) => (
                <li key={i} className="text-base">
                  {line.text}
                  {line.fact_ids.length > 0 && <span className="num ml-2 text-xs text-ink-3">{line.fact_ids.join(' ')}</span>}
                </li>
              ))}
            </ul>
            {answer.facts.length > 0 && (
              <>
                <h3 className="mt-4 mb-1 text-sm font-semibold text-ink-2">Built from:</h3>
                <ul className="flex flex-col gap-1">
                  {answer.facts.map((fact) => (
                    <li key={fact.id} className="grid grid-cols-[2.25rem_minmax(0,1fr)] text-sm text-ink-2">
                      <span className="num text-xs leading-5 text-ink-3">{fact.id}</span>
                      <span>{fact.text}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </>
        )}
      </section>
    </div>
  )
}

function Pending({ since }: { since: number }) {
  const [now, setNow] = useState(since)
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [since])
  return (
    <div role="status">
      <Skeleton className="h-4 w-4/5" />
      <Skeleton className="mt-2 h-4 w-3/5" />
      <p className="mt-2 text-sm text-ink-3">
        Working on it, <span className="num">{elapsedSeconds(since, now)} s</span>.
      </p>
    </div>
  )
}
