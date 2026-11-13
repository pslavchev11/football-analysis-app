export type SortDirection = 'asc' | 'desc'
export type SortValue = string | number | null | undefined

/**
 * A sorted copy of `rows`. Null and undefined always go last, in both directions: a player under
 * 180 minutes has no attributes and must not top a descending table. Ties keep their input order.
 */
export function sortRows<T>(rows: readonly T[], accessor: (row: T) => SortValue, direction: SortDirection): T[] {
  const sign = direction === 'asc' ? 1 : -1
  return [...rows].sort((a, b) => {
    const va = accessor(a)
    const vb = accessor(b)
    if (va == null || vb == null) return va == null ? (vb == null ? 0 : 1) : -1
    if (typeof va === 'number' && typeof vb === 'number') return sign * (va - vb)
    return sign * String(va).localeCompare(String(vb), undefined, { numeric: true, sensitivity: 'base' })
  })
}
