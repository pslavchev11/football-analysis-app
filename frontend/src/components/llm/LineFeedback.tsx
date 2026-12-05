import { ThumbsDown, ThumbsUp } from '@phosphor-icons/react'
import { useId, useState } from 'react'
import { cx } from '../../lib/cx'
import { Button } from '../ui/Button'
import { TextInput } from '../ui/Field'

const THUMB =
  'inline-flex h-6 w-6 items-center justify-center rounded-sm text-ink-3 transition-colors duration-150 ease-out hover:bg-raised hover:text-ink'

type LineFeedbackProps = {
  /** The rating this line has now. */
  rating: 1 | -1 | null
  onRate: (rating: 1 | -1) => void
  /** Called with what was wrong, after a thumbs-down. */
  onComment: (comment: string) => void
}

/**
 * Two quiet buttons per model-written line. A thumbs-down opens one optional field for what was
 * wrong; the rating is already sent by then, so the comment can be skipped.
 */
export function LineFeedback({ rating, onRate, onComment }: LineFeedbackProps) {
  const [draft, setDraft] = useState('')
  const [sent, setSent] = useState(false)
  const field = useId()
  return (
    <span className="ml-1 inline-flex flex-wrap items-center gap-0.5 align-middle print:hidden">
      <button
        type="button"
        aria-pressed={rating === 1}
        aria-label="This line is right"
        onClick={() => onRate(1)}
        className={cx(THUMB, rating === 1 && 'bg-raised text-ink')}
      >
        <ThumbsUp size={14} weight={rating === 1 ? 'fill' : 'regular'} aria-hidden />
      </button>
      <button
        type="button"
        aria-pressed={rating === -1}
        aria-label="This line is wrong"
        onClick={() => {
          setSent(false)
          onRate(-1)
        }}
        className={cx(THUMB, rating === -1 && 'bg-raised text-ink')}
      >
        <ThumbsDown size={14} weight={rating === -1 ? 'fill' : 'regular'} aria-hidden />
      </button>
      {rating === -1 &&
        (sent ? (
          <span role="status" className="ml-2 text-xs text-ink-3">
            Noted.
          </span>
        ) : (
          <form
            className="ml-2 inline-flex items-center gap-1.5"
            onSubmit={(event) => {
              event.preventDefault()
              if (!draft.trim()) return
              onComment(draft.trim())
              setSent(true)
            }}
          >
            <label htmlFor={field} className="text-xs text-ink-3">
              What is wrong?
            </label>
            <TextInput id={field} value={draft} onChange={setDraft} maxLength={500} className="h-7 w-56 text-sm" />
            <Button size="sm" type="submit" disabled={!draft.trim()}>
              Send
            </Button>
          </form>
        ))}
    </span>
  )
}
