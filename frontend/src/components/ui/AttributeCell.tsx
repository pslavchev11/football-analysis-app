import { cx } from '../../lib/cx'
import { EN_DASH } from '../../lib/format'

/** Bands for a derived 1 to 20 attribute. The number is always printed; colour only ranks it. */
function band(value: number): string {
  if (value >= 16) return 'font-semibold text-accent'
  if (value >= 11) return 'text-ink'
  if (value >= 6) return 'text-ink-2'
  return 'text-ink-3'
}

/** `null` means the player has under 180 minutes, so no attribute is derived. */
export function AttributeCell({ value }: { value: number | null | undefined }) {
  if (value == null) {
    return (
      <span className="num text-ink-3" title="Under 180 minutes">
        <span aria-hidden>{EN_DASH}</span>
        <span className="sr-only">Under 180 minutes</span>
      </span>
    )
  }
  return <span className={cx('num', band(value))}>{value}</span>
}
