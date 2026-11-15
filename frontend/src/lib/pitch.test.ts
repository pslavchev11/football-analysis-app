import { describe, expect, it } from 'vitest'
import { LANES, binIndex, rectToSvg, toDefensiveFrame, toSvg } from './pitch'

describe('toDefensiveFrame', () => {
  it('rotates a conceded shot onto the half the scouted team defends', () => {
    expect(toDefensiveFrame(110, 10)).toEqual([10, 70])
  })

  it("puts the shooter's left on the scouted team's right", () => {
    const [, y] = toDefensiveFrame(100, 5)
    expect(y).toBeGreaterThan(40)
  })
})

describe('toSvg', () => {
  it('is the identity in horizontal orientation', () => {
    expect(toSvg(0, 0, 'horizontal')).toEqual([0, 0])
    expect(toSvg(120, 80, 'horizontal')).toEqual([120, 80])
  })

  it('puts the attacking left corner top-left in vertical orientation', () => {
    expect(toSvg(120, 0, 'vertical')).toEqual([0, 0])
    expect(toSvg(0, 80, 'vertical')).toEqual([80, 120])
  })

  // With symmetric sample data a flipped y-axis looks right, so pin the asymmetry: the attacking
  // team's left lane (small y) is at the top when horizontal and on the left when vertical.
  it('keeps the left lane at the top (horizontal) and on the left (vertical)', () => {
    const leftLane = (LANES[0] + LANES[1]) / 2
    const rightLane = (LANES[2] + LANES[3]) / 2
    expect(toSvg(100, leftLane, 'horizontal')[1]).toBeLessThan(toSvg(100, rightLane, 'horizontal')[1])
    expect(toSvg(100, leftLane, 'vertical')[0]).toBeLessThan(toSvg(100, rightLane, 'vertical')[0])
  })

  it('draws the attacked goal on the right (horizontal) and at the top (vertical)', () => {
    expect(toSvg(120, 40, 'horizontal')[0]).toBeGreaterThan(toSvg(0, 40, 'horizontal')[0])
    expect(toSvg(120, 40, 'vertical')[1]).toBeLessThan(toSvg(0, 40, 'vertical')[1])
  })
})

describe('rectToSvg', () => {
  it('maps the final third', () => {
    expect(rectToSvg(80, 0, 120, 80, 'horizontal')).toEqual({ x: 80, y: 0, width: 40, height: 80 })
    expect(rectToSvg(80, 0, 120, 80, 'vertical')).toEqual({ x: 0, y: 0, width: 80, height: 40 })
  })
})

describe('binIndex', () => {
  it('indexes row-major from the attacking left', () => {
    expect(binIndex(0, 0, 12, 8)).toBe(0)
    expect(binIndex(119.9, 79.9, 12, 8)).toBe(95)
    expect(binIndex(15, 25, 12, 8)).toBe(2 * 12 + 1)
  })

  it('clamps the far lines into the last cell', () => {
    expect(binIndex(120, 80, 12, 8)).toBe(95)
    expect(binIndex(-1, -1, 12, 8)).toBe(0)
  })
})
