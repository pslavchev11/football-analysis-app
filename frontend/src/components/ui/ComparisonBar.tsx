import { cx } from '../../lib/cx'

type ComparisonBarProps = {
  /** The first-listed side's value, drawn from the left in the scouted series colour. */
  left: number | null | undefined
  /** The other side's value, drawn from the right in `series-2`. */
  right: number | null | undefined
  className?: string
}

/**
 * Two values of one metric as shares of a single track, the way a match report compares sides.
 * It shows which number is larger, not which is better: the numbers stay beside it, and a side
 * with no value (or two zeros) leaves an empty track. Decorative to assistive tech.
 */
export function ComparisonBar({ left, right, className }: ComparisonBarProps) {
  const a = Math.max(left ?? 0, 0)
  const b = Math.max(right ?? 0, 0)
  const total = a + b
  return (
    <div aria-hidden className={cx('flex h-1 gap-px', className)}>
      {total > 0 && left != null && right != null ? (
        <>
          <div className="bg-accent" style={{ width: `${(a / total) * 100}%` }} />
          <div className="flex-1 bg-series-2" />
        </>
      ) : (
        <div className="flex-1 bg-line" />
      )}
    </div>
  )
}
