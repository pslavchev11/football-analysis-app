import { ArrowRight, CaretDown, CaretUp } from '@phosphor-icons/react'
import { Fragment, type ReactNode, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { cx } from '../../lib/cx'
import { type SortDirection, type SortValue, sortRows } from '../../lib/sort'

export type Column<T> = {
  id: string
  header: string
  /** The full name when `header` is an abbreviation: the header's tooltip and its accessible name. */
  headerTitle?: string
  /** The sortable value, and the cell text when `cell` is not given. */
  accessor: (row: T) => SortValue
  align?: 'left' | 'right'
  /** Right-aligned, monospace, and sorts high-to-low on the first click. */
  numeric?: boolean
  sortable?: boolean
  /** Any CSS width, e.g. "4rem". Columns without one share the rest. */
  width?: string
  cell?: (row: T) => ReactNode
}

export type SortState = { id: string; direction: SortDirection }

type DataTableProps<T> = {
  columns: Column<T>[]
  rows: readonly T[]
  getRowId: (row: T) => string | number
  /** Read out as the table's name; not shown. */
  caption: string
  initialSort?: SortState
  onRowClick?: (row: T) => void
  stickyHeader?: boolean
  /** Keeps the first column in view while the rest scroll sideways. For tables wider than the window. */
  stickyFirstColumn?: boolean
  /** Spells out every abbreviated header in a line under the table, so nobody has to hover. */
  showKey?: boolean
  /** The row whose detail is open under it, by `getRowId`. Needs `renderExpanded` and `onRowClick`. */
  expandedRowId?: string | number | null
  /** The detail shown under the expanded row, full width and kept in view when the table scrolls sideways. */
  renderExpanded?: (row: T) => ReactNode
}

/** A dense, client-sorted table. Nulls sort last in both directions (see lib/sort). */
export function DataTable<T>({
  columns,
  rows,
  getRowId,
  caption,
  initialSort,
  onRowClick,
  stickyHeader,
  stickyFirstColumn,
  showKey,
  expandedRowId,
  renderExpanded,
}: DataTableProps<T>) {
  const [sort, setSort] = useState<SortState | null>(initialSort ?? null)

  // A table wider than its container scrolls sideways. That must never be silent: when columns are
  // out of view to the right, a line under the table says so, and the scroller takes keyboard focus.
  const scroller = useRef<HTMLDivElement>(null)
  const [overflow, setOverflow] = useState({ clipped: false, more: false })
  useLayoutEffect(() => {
    const el = scroller.current
    if (!el) return
    const measure = () => {
      const clipped = el.scrollWidth > el.clientWidth + 1
      const more = el.scrollLeft + el.clientWidth < el.scrollWidth - 1
      setOverflow((prev) => (prev.clipped === clipped && prev.more === more ? prev : { clipped, more }))
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    el.addEventListener('scroll', measure, { passive: true })
    return () => {
      observer.disconnect()
      el.removeEventListener('scroll', measure)
    }
  }, [columns.length, rows.length])

  const sorted = useMemo(() => {
    const column = sort && columns.find((c) => c.id === sort.id)
    return column && sort ? sortRows(rows, column.accessor, sort.direction) : rows
  }, [rows, columns, sort])

  const toggle = (column: Column<T>) =>
    setSort((current) =>
      current?.id === column.id
        ? { id: column.id, direction: current.direction === 'asc' ? 'desc' : 'asc' }
        : { id: column.id, direction: column.numeric ? 'desc' : 'asc' },
    )

  const alignRight = (column: Column<T>) => (column.align ?? (column.numeric ? 'right' : 'left')) === 'right'

  const pinned = (index: number) => stickyFirstColumn && index === 0

  return (
    <div>
      <div
        ref={scroller}
        role={overflow.clipped ? 'region' : undefined}
        aria-label={overflow.clipped ? caption : undefined}
        tabIndex={overflow.clipped ? 0 : undefined}
        className="@container relative overflow-x-auto -outline-offset-2"
      >
      <table className="w-full border-collapse">
        <caption className="sr-only">{caption}</caption>
        <colgroup>
          {columns.map((column) => (
            <col key={column.id} style={column.width ? { width: column.width } : undefined} />
          ))}
        </colgroup>
        <thead>
          <tr>
            {columns.map((column, index) => {
              const active = sort?.id === column.id
              const Caret = active && sort.direction === 'asc' ? CaretUp : CaretDown
              return (
                <th
                  key={column.id}
                  scope="col"
                  aria-sort={!column.sortable ? undefined : active ? (sort.direction === 'asc' ? 'ascending' : 'descending') : 'none'}
                  className={cx(
                    'h-8 border-b border-line bg-panel p-0 text-xs font-semibold tracking-[0.04em] whitespace-nowrap uppercase',
                    active ? 'text-ink' : 'text-ink-2',
                    stickyHeader && 'sticky top-0 z-1',
                    pinned(index) && 'sticky left-0 z-1',
                  )}
                >
                  {column.sortable ? (
                    <button
                      type="button"
                      onClick={() => toggle(column)}
                      title={column.headerTitle}
                      aria-label={column.headerTitle}
                      className={cx(
                        'flex h-8 w-full items-center gap-1 px-3 tracking-[inherit] uppercase hover:text-ink',
                        alignRight(column) && 'flex-row-reverse',
                      )}
                    >
                      {column.header}
                      <Caret size={12} weight="bold" aria-hidden className={cx(!active && 'invisible')} />
                    </button>
                  ) : (
                    <div title={column.headerTitle} className={cx('px-3', alignRight(column) ? 'text-right' : 'text-left')}>
                      {column.headerTitle ? <abbr title={column.headerTitle} className="no-underline">{column.header}</abbr> : column.header}
                    </div>
                  )}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {sorted.map((row) => {
            const id = getRowId(row)
            const expandable = Boolean(renderExpanded && onRowClick)
            const expanded = expandable && expandedRowId === id
            return (
              <Fragment key={id}>
                <tr
                  tabIndex={onRowClick ? 0 : undefined}
                  aria-expanded={expandable ? expanded : undefined}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  onKeyDown={
                    onRowClick
                      ? (event) => {
                          if (event.key === 'Enter' && event.target === event.currentTarget) onRowClick(row)
                        }
                      : undefined
                  }
                  className={cx(
                    'group h-9 border-b border-line transition-colors duration-150 ease-out hover:bg-raised',
                    onRowClick && 'cursor-pointer -outline-offset-2',
                    expanded && 'bg-raised',
                  )}
                >
                  {columns.map((column, index) => (
                    <td
                      key={column.id}
                      className={cx(
                        'px-3 whitespace-nowrap',
                        alignRight(column) ? 'text-right' : 'text-left',
                        column.numeric && 'num',
                        pinned(index) && 'sticky left-0 transition-colors duration-150 ease-out group-hover:bg-raised',
                        pinned(index) && (expanded ? 'bg-raised' : 'bg-ground'),
                      )}
                    >
                      {column.cell ? column.cell(row) : column.accessor(row)}
                    </td>
                  ))}
                </tr>
                {expanded && renderExpanded && (
                  <tr className="border-b border-line">
                    <td colSpan={columns.length} className="p-0">
                      {/* As wide as the scroller and pinned to its left edge, so it never scrolls out of view. */}
                      <div className="sticky left-0 w-[100cqw]">{renderExpanded(row)}</div>
                    </td>
                  </tr>
                )}
              </Fragment>
            )
          })}
        </tbody>
      </table>
      </div>
      {overflow.more && (
        <p className="mt-1 flex items-center justify-end gap-1 px-3 text-xs text-ink-2">
          More columns to the right
          <ArrowRight size={12} weight="bold" aria-hidden />
        </p>
      )}
      {showKey && <TableKey columns={columns} />}
    </div>
  )
}

/** "MP Matches played · GF Goals for": each abbreviated header with its full name. */
function TableKey<T>({ columns }: { columns: Column<T>[] }) {
  const abbreviated = columns.filter((c) => c.headerTitle && c.headerTitle !== c.header)
  if (abbreviated.length === 0) return null
  return (
    <dl aria-label="Column key" className="flex flex-wrap gap-x-4 gap-y-1 px-3 py-2 text-xs text-ink-3">
      {abbreviated.map((column) => (
        <div key={column.id} className="flex gap-1.5">
          <dt className="font-semibold text-ink-2">{column.header}</dt>
          <dd>{column.headerTitle}</dd>
        </div>
      ))}
    </dl>
  )
}
