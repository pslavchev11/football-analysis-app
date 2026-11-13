import { CaretDown, CaretUp } from '@phosphor-icons/react'
import { type ReactNode, useMemo, useState } from 'react'
import { cx } from '../../lib/cx'
import { type SortDirection, type SortValue, sortRows } from '../../lib/sort'

export type Column<T> = {
  id: string
  header: string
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
}

/** A dense, client-sorted table. Nulls sort last in both directions (see lib/sort). */
export function DataTable<T>({ columns, rows, getRowId, caption, initialSort, onRowClick, stickyHeader }: DataTableProps<T>) {
  const [sort, setSort] = useState<SortState | null>(initialSort ?? null)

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

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse">
        <caption className="sr-only">{caption}</caption>
        <colgroup>
          {columns.map((column) => (
            <col key={column.id} style={column.width ? { width: column.width } : undefined} />
          ))}
        </colgroup>
        <thead>
          <tr>
            {columns.map((column) => {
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
                  )}
                >
                  {column.sortable ? (
                    <button
                      type="button"
                      onClick={() => toggle(column)}
                      className={cx(
                        'flex h-8 w-full items-center gap-1 px-3 tracking-[inherit] uppercase hover:text-ink',
                        alignRight(column) && 'flex-row-reverse',
                      )}
                    >
                      {column.header}
                      <Caret size={12} weight="bold" aria-hidden className={cx(!active && 'invisible')} />
                    </button>
                  ) : (
                    <div className={cx('px-3', alignRight(column) ? 'text-right' : 'text-left')}>{column.header}</div>
                  )}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {sorted.map((row) => (
            <tr
              key={getRowId(row)}
              tabIndex={onRowClick ? 0 : undefined}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              onKeyDown={
                onRowClick
                  ? (event) => {
                      if (event.key === 'Enter' && event.target === event.currentTarget) onRowClick(row)
                    }
                  : undefined
              }
              className={cx(
                'h-9 border-b border-line transition-colors duration-150 ease-out hover:bg-raised',
                onRowClick && 'cursor-pointer -outline-offset-2',
              )}
            >
              {columns.map((column) => (
                <td
                  key={column.id}
                  className={cx('px-3 whitespace-nowrap', alignRight(column) ? 'text-right' : 'text-left', column.numeric && 'num')}
                >
                  {column.cell ? column.cell(row) : column.accessor(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
