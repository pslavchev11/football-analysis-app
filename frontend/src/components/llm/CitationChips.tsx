import { BookOpenText } from '@phosphor-icons/react'
import { cx } from '../../lib/cx'

const CHIP =
  'num inline-flex h-5 items-center gap-1 rounded-sm border border-line-strong px-1.5 text-xs text-ink-2 transition-colors duration-150 ease-out hover:bg-raised hover:text-ink'

type CitationChipsProps = {
  findingIds: string[]
  noteIds?: string[]
  /** Finding titles by ID, for the chip's tooltip and accessible name. */
  titles?: Record<string, string>
  /** Opens a finding's evidence, exactly as the findings rail does. Omit for IDs that lead nowhere. */
  onFinding?: (id: string) => void
  /** The playbook note that is open under this line, if any. */
  openNote?: string | null
  onNote?: (id: string) => void
}

/**
 * What a report line rests on. Finding IDs are data and lead to the evidence; playbook IDs are
 * general advice and open the note. The book icon and the two behaviours keep the two apart.
 */
export function CitationChips({ findingIds, noteIds = [], titles = {}, onFinding, openNote, onNote }: CitationChipsProps) {
  if (findingIds.length === 0 && noteIds.length === 0) return null
  return (
    <span className="ml-2 inline-flex flex-wrap items-center gap-1 align-middle">
      {findingIds.map((id) =>
        onFinding ? (
          <button
            key={id}
            type="button"
            onClick={() => onFinding(id)}
            title={titles[id] ? `${titles[id]}: open the evidence` : 'Open the evidence'}
            aria-label={`Finding ${id}${titles[id] ? `, ${titles[id]}` : ''}: open the evidence`}
            className={CHIP}
          >
            {id}
          </button>
        ) : (
          <span key={id} className="num text-xs text-ink-3">
            {id}
          </span>
        ),
      )}
      {noteIds.map((id) => (
        <button
          key={id}
          type="button"
          onClick={() => onNote?.(id)}
          aria-expanded={openNote === id}
          aria-label={`Playbook note ${id}: ${openNote === id ? 'hide' : 'show'} the advice`}
          title="Playbook note: general coaching advice"
          className={cx(CHIP, openNote === id && 'bg-raised text-ink')}
        >
          <BookOpenText size={12} aria-hidden />
          {id}
        </button>
      ))}
    </span>
  )
}
