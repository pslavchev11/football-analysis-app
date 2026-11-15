import { describe, expect, it } from 'vitest'
import { readSample, sampleToApi, writeSample } from './sample'

describe('readSample', () => {
  it('reads n and venue', () => {
    expect(readSample('?n=3&venue=home')).toEqual({ n: 3, venue: 'home' })
  })

  it('drops invalid values instead of throwing', () => {
    expect(readSample('?n=abc&venue=x')).toEqual({})
    expect(readSample('?n=0')).toEqual({})
    expect(readSample('?n=-2')).toEqual({})
    expect(readSample('?n=2.5')).toEqual({})
  })
})

describe('sampleToApi', () => {
  it('omits unset keys', () => {
    expect(sampleToApi({})).toEqual({})
    expect('last_n' in sampleToApi({})).toBe(false)
    expect(sampleToApi({ n: 5, venue: 'away' })).toEqual({ last_n: 5, venue: 'away' })
  })
})

describe('writeSample', () => {
  it('keeps other params and removes cleared keys', () => {
    const next = writeSample(new URLSearchParams('n=3&venue=home&f=F07'), { venue: 'home' })
    expect(next.toString()).toBe('venue=home&f=F07')
  })
})
