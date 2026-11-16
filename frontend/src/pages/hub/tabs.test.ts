import { describe, expect, it } from 'vitest'
import { resolveTab } from './tabs'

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
