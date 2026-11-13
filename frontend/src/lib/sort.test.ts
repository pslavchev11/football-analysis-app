import { describe, expect, it } from 'vitest'
import { sortRows } from './sort'

const rows = [
  { name: 'Yamal', threat: 17 },
  { name: 'Torres', threat: null },
  { name: 'Gakpo', threat: 10 },
  { name: 'Conceição', threat: 19 },
]
const names = (sorted: typeof rows) => sorted.map((r) => r.name)

describe('sortRows (the DataTable sort)', () => {
  it('places nulls last on a descending numeric sort', () => {
    expect(names(sortRows(rows, (r) => r.threat, 'desc'))).toEqual(['Conceição', 'Yamal', 'Gakpo', 'Torres'])
  })

  it('places nulls last on an ascending numeric sort too', () => {
    expect(names(sortRows(rows, (r) => r.threat, 'asc'))).toEqual(['Gakpo', 'Yamal', 'Conceição', 'Torres'])
  })

  it('sorts text without regard to case', () => {
    expect(names(sortRows(rows, (r) => r.name, 'asc'))).toEqual(['Conceição', 'Gakpo', 'Torres', 'Yamal'])
  })

  it('does not mutate its input', () => {
    sortRows(rows, (r) => r.threat, 'desc')
    expect(rows[0].name).toBe('Yamal')
  })
})
