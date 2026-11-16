import type { PlaybookNote as Note } from '../../lib/llm'
import { Skeleton } from '../ui/Skeleton'
import { Tag } from '../ui/Tag'

/** Every note ends with this sentence; it is set apart so advice never reads as data. */
const DISCLAIMER = "General coaching guidance, not derived from this opponent's data."

type PlaybookNoteProps = {
  /** Undefined while the note is being fetched. */
  note: Note | undefined
  /** Shown instead of the note when it could not be loaded. */
  error?: string | null
}

/** A playbook note opened under the report line that cites it. Advice, not a finding. */
export function PlaybookNote({ note, error }: PlaybookNoteProps) {
  if (error) return <p className="mt-1.5 bg-panel px-3 py-2 text-sm text-bad print:hidden">{error}</p>
  if (!note) {
    return (
      <div role="status" aria-label="Loading the note" className="mt-1.5 bg-panel px-3 py-2 print:hidden">
        <Skeleton className="h-4 w-56" />
        <Skeleton className="mt-2 h-3 w-full" />
        <Skeleton className="mt-1.5 h-3 w-4/5" />
      </div>
    )
  }
  const advice = note.body.replace(DISCLAIMER, '').trim()
  return (
    <aside aria-label={`Playbook note ${note.id}`} className="mt-1.5 bg-panel px-3 py-2 print:hidden">
      <p className="flex flex-wrap items-center gap-2">
        <Tag>Playbook</Tag>
        <span className="text-base font-semibold text-ink">{note.title}</span>
        <span className="num text-xs text-ink-3">{note.id}</span>
      </p>
      <p className="mt-1.5 max-w-[58ch] text-sm text-ink-2">{advice}</p>
      <p className="mt-1.5 text-xs text-ink-3">{DISCLAIMER}</p>
    </aside>
  )
}
