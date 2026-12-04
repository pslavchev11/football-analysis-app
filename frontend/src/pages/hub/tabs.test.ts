import { describe, expect, it } from 'vitest'
import { groupBySection, railFindings, resolveTab, tabFindings } from './tabs'

describe('resolveTab', () => {
  it('maps URL segments and evidence tabs to hub tabs', () => {
    expect(resolveTab('chances')).toBe('chances')
    expect(resolveTab('build-up')).toBe('build-up')
    expect(resolveTab('set pieces')).toBe('set-pieces')
    expect(resolveTab('set_pieces')).toBe('set-pieces')
    expect(resolveTab('ask')).toBe('ask')
  })

  it('renders Overview for anything unknown', () => {
    expect(resolveTab(undefined)).toBe('overview')
    expect(resolveTab('nope')).toBe('overview')
  })
})

const F = [
  { id: 'F01', category: 'pressing', section: 'how_they_play' },
  { id: 'F09', category: 'attack', section: 'where_they_hurt_you' },
  { id: 'F07', category: 'attack', section: 'where_they_hurt_you' },
  { id: 'F11', category: 'defence', section: 'where_to_hurt_them' },
] as const

const ids = (list: readonly { id: string }[]) => list.map((f) => f.id)

describe('tabFindings and railFindings', () => {
  it('never puts a finding on screen twice', () => {
    for (const tab of ['overview', 'pressing', 'chances', 'players', 'matches'] as const) {
      const top = ids(tabFindings(tab, F))
      const rail = ids(railFindings(tab, F))
      expect(top.filter((id) => rail.includes(id))).toEqual([])
      expect([...top, ...rail].sort()).toEqual(ids(F).sort())
    }
  })

  it('lists a tab’s own categories at its top and the rest in the rail, in API order', () => {
    expect(ids(tabFindings('chances', F))).toEqual(['F09', 'F07', 'F11'])
    expect(ids(railFindings('chances', F))).toEqual(['F01'])
    expect(ids(tabFindings('overview', F))).toEqual(['F01', 'F09', 'F07', 'F11'])
    expect(ids(railFindings('matches', F))).toEqual(['F01', 'F09', 'F07', 'F11'])
  })
})

describe('groupBySection', () => {
  it('groups in the report’s order and keeps empty groups', () => {
    const groups = groupBySection(F.filter((f) => f.section !== 'where_to_hurt_them'))
    expect(groups.map((g) => g.title)).toEqual(['How they play', 'Where they hurt you', 'Where to hurt them'])
    expect(groups.map((g) => ids(g.findings))).toEqual([['F01'], ['F09', 'F07'], []])
  })
})
