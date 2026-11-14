import { cx } from '../../lib/cx'

/** A placeholder block. Size it with `className` (e.g. "h-4 w-24") to match what will load. */
export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cx('rounded-sm bg-raised motion-safe:animate-pulse', className)} />
}

/** Placeholder table rows at the DataTable row height, so nothing jumps when data arrives. */
export function SkeletonRows({ count = 5 }: { count?: number }) {
  return (
    <div role="status" aria-label="Loading">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="flex h-9 items-center gap-4 border-b border-line px-3">
          <Skeleton className="h-3 w-40" />
          <Skeleton className="ml-auto h-3 w-12" />
          <Skeleton className="h-3 w-12" />
          <Skeleton className="h-3 w-12" />
        </div>
      ))}
    </div>
  )
}
