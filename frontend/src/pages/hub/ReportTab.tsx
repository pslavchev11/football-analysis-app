import { ArrowsClockwise, Printer } from '@phosphor-icons/react'
import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { type FeedbackBody, sendFeedback, useGroundedReport, useLlmStatus, usePlaybookNote } from '../../api/llm'
import { useReport } from '../../api/queries'
import { QueryError } from '../../components/hub/QueryError'
import { CitationChips } from '../../components/llm/CitationChips'
import { LineFeedback } from '../../components/llm/LineFeedback'
import { ModelStatus } from '../../components/llm/ModelStatus'
import { PlaybookNote } from '../../components/llm/PlaybookNote'
import { Button } from '../../components/ui/Button'
import { ErrorState } from '../../components/ui/ErrorState'
import { Segmented } from '../../components/ui/Segmented'
import { Skeleton, SkeletonRows } from '../../components/ui/Skeleton'
import { Tag } from '../../components/ui/Tag'
import {
  type GroundedLine,
  type GroundedSection,
  type Wording,
  elapsedSeconds,
  fellBack,
  readWording,
  unavailableReason,
  wordingCredit,
  writeWording,
} from '../../lib/llm'
import { useHub } from './context'

/**
 * The report in one of two wordings. "Rule-based" is the deterministic text and always works.
 * "Model wording" has a local language model rephrase the three analytical sections; each arrives
 * when it is written, cites its findings, and falls back to the rule-based text on its own.
 */
export default function ReportTab() {
  const { teamId, cid, sid, sample, findings, selectFinding } = useHub()
  const [search, setSearch] = useSearchParams()
  const wording = readWording(search)
  const status = useLlmStatus()
  const report = useReport(teamId, cid, sid, sample)

  // A retry or a regeneration belongs to one sample; a changed sample starts from the cache again.
  const sampleKey = `${teamId}/${cid}/${sid}/${sample.n ?? 'all'}/${sample.venue ?? 'both'}`
  const [attempt, setAttempt] = useState({ for: sampleKey, n: 0, refresh: false })
  const current = attempt.for === sampleKey ? attempt : { for: sampleKey, n: 0, refresh: false }
  const stream = useGroundedReport(teamId, cid, sid, sample, wording === 'model', current)

  const titles = useMemo(() => Object.fromEntries(findings.map((f) => [f.id, f.title])), [findings])
  const openFinding = (id: string) => {
    const finding = findings.find((f) => f.id === id)
    if (finding) selectFinding(finding)
  }

  if (report.error) return <QueryError error={report.error} onRetry={() => void report.refetch()} />
  if (!report.data) return <SkeletonRows count={12} />

  const reason = unavailableReason(status.data, status.isError)
  const setWording = (next: Wording) => setSearch((params) => writeWording(params, next))
  const again = (refresh: boolean) => setAttempt({ for: sampleKey, n: current.n + 1, refresh })
  const arrived = new Map(stream?.sections.map((s) => [s.section, s]))
  const writing = report.data.sections.find((s) => !arrived.has(s.key))?.key
  const usedModel = stream?.sections.some((s) => s.source === 'model') ?? false

  return (
    <article className="report max-w-3xl px-4 py-4">
      <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-2 print:hidden">
        <Segmented
          label="Wording"
          value={wording}
          onChange={setWording}
          options={[
            { value: 'rules', label: 'Rule-based' },
            { value: 'model', label: 'Model wording', disabled: reason !== null && wording !== 'model' },
          ]}
        />
        <ModelStatus status={status.data} failed={status.isError} />
        <span className="ml-auto flex items-center gap-2">
          {wording === 'model' && stream?.phase === 'done' && (
            <Button size="sm" onClick={() => again(true)}>
              <ArrowsClockwise size={16} aria-hidden />
              Write again
            </Button>
          )}
          <Button size="sm" onClick={() => window.print()}>
            <Printer size={16} aria-hidden />
            Print
          </Button>
        </span>
      </div>

      {wording === 'model' && (stream?.phase === 'busy' || stream?.phase === 'failed') && (
        <ErrorState message={stream.message ?? ''} onRetry={() => again(false)} />
      )}

      {report.data.sections.map((section) => {
        const written = wording === 'model' ? arrived.get(section.key) : undefined
        return (
          <section key={section.key} className="mb-6 break-inside-avoid">
            <h2 className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line pb-1">
              <span className="display text-xl">{section.title}</span>
              {written && fellBack(written) && (
                <span title={written.reason ?? undefined} className="inline-flex items-center gap-2 text-sm font-normal text-ink-3">
                  <Tag>Rule-based wording</Tag>
                  {written.reason}
                </span>
              )}
            </h2>
            {wording === 'rules' ? (
              <ul className="flex flex-col gap-1.5">
                {section.lines.map((line, i) => (
                  <li key={i} className="text-base">
                    {line.text}
                    <CitationChips findingIds={line.finding_ids} titles={titles} onFinding={openFinding} />
                  </li>
                ))}
              </ul>
            ) : written ? (
              <ul className="flex flex-col gap-1.5">
                {written.lines.map((line, i) => (
                  <ModelLine
                    key={i}
                    line={line}
                    section={written}
                    index={i}
                    titles={titles}
                    onFinding={openFinding}
                    cacheKey={stream?.done?.cache_key ?? null}
                  />
                ))}
              </ul>
            ) : stream === null || stream.phase === 'streaming' ? (
              <SectionPending writing={section.key === writing} since={stream?.waitingSince ?? null} />
            ) : null}
          </section>
        )
      })}

      {wording === 'model' && usedModel && (
        <p className="text-xs text-ink-3">{wordingCredit(stream?.done?.model ?? status.data?.model ?? null, status.data?.local ?? true)}</p>
      )}
    </article>
  )
}

/** A section the model has not delivered yet. Only the one being written counts the seconds. */
function SectionPending({ writing, since }: { writing: boolean; since: number | null }) {
  return (
    <div role="status" aria-label={writing ? 'Writing this section' : 'Waiting'}>
      <Skeleton className="h-4 w-4/5" />
      <Skeleton className="mt-2 h-4 w-3/5" />
      <p className="mt-2 text-sm text-ink-3">
        {!writing ? 'Waiting for the section above.' : since === null ? 'Starting.' : <Elapsed since={since} />}
      </p>
    </div>
  )
}

function Elapsed({ since }: { since: number }) {
  const [now, setNow] = useState(since)
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [since])
  return (
    <>
      Writing this section, <span className="num">{elapsedSeconds(since, now)} s</span>. A section can take a minute on a laptop.
    </>
  )
}

type ModelLineProps = {
  line: GroundedLine
  section: GroundedSection
  index: number
  titles: Record<string, string>
  onFinding: (id: string) => void
  /** Known once the report is complete; feedback is stored against it. */
  cacheKey: string | null
}

/** One line of the model-worded report: the text, what it rests on, and a thumb each way. */
function ModelLine({ line, section, index, titles, onFinding, cacheKey }: ModelLineProps) {
  const [openNote, setOpenNote] = useState<string | null>(null)
  const [rating, setRating] = useState<1 | -1 | null>(null)
  const note = usePlaybookNote(openNote ?? '', openNote !== null)
  const feedback = (body: Pick<FeedbackBody, 'rating' | 'comment'>) => {
    if (cacheKey) void sendFeedback({ cache_key: cacheKey, section: section.section, line_index: index, ...body }).catch(() => {})
  }
  return (
    <li className="text-base">
      {line.text}
      <CitationChips
        findingIds={line.finding_ids}
        noteIds={line.note_ids}
        titles={titles}
        onFinding={onFinding}
        openNote={openNote}
        onNote={(id) => setOpenNote((open) => (open === id ? null : id))}
      />
      {section.source === 'model' && cacheKey && (
        <LineFeedback
          rating={rating}
          onRate={(value) => {
            setRating(value)
            feedback({ rating: value })
          }}
          onComment={(comment) => feedback({ rating: -1, comment })}
        />
      )}
      {openNote && <PlaybookNote note={note.data} error={note.error ? 'The note could not be loaded.' : null} />}
    </li>
  )
}
