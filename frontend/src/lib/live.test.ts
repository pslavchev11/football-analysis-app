import { describe, expect, it } from 'vitest'
import type { LiveMatch } from '../api/live'
import { groupFixtures, isPulsing, providerStateLabel, replayMatchLabel, scoreText, statusLabel } from './live'

const match = (over: Partial<LiveMatch> = {}): LiveMatch => ({
  provider: 'openligadb',
  match_id: '1',
  competition: 'League',
  kickoff_utc: '2026-11-21T14:30:00Z',
  status: 'SCHEDULED',
  minute_label: null,
  home: { name: 'Home', short_name: null, score: null },
  away: { name: 'Away', short_name: null, score: null },
  shootout: null,
  incidents: [],
  has_incidents: true,
  delayed: false,
  stale: false,
  fetched_at: '2026-11-21T14:00:00Z',
  statsbomb_match_id: null,
  ...over,
})

const scored = (home: number, away: number, shootout: [number, number] | null = null) =>
  match({ home: { name: 'Home', short_name: null, score: home }, away: { name: 'Away', short_name: null, score: away }, shootout })

describe('scoreText', () => {
  it('shows "v" before kick-off and the score after', () => {
    expect(scoreText(match())).toBe('v')
    expect(scoreText(scored(2, 1))).toBe('2–1')
  })

  it('keeps shootout kicks out of the score', () => {
    // Portugal 0-0 Slovenia, 3-0 on penalties: never "3-0".
    expect(scoreText(scored(0, 0, [3, 0]))).toBe('0–0 (3–0 pens)')
  })
})

describe('statusLabel and isPulsing', () => {
  it('words every state', () => {
    expect(statusLabel(match({ status: 'LIVE', minute_label: "67'" }))).toBe("Live 67'")
    expect(statusLabel(match({ status: 'LIVE' }))).toBe('Live')
    expect(statusLabel(match({ status: 'LIVE', minute_label: "67'", provider: 'replay' }))).toBe("Replay 67'")
    expect(statusLabel(match({ status: 'FT', provider: 'replay' }))).toBe('FT')
    expect(statusLabel(match({ status: 'HT' }))).toBe('HT')
    expect(statusLabel(match({ status: 'UNKNOWN' }))).toBe('Status unknown')
  })

  it('pulses only for a match in play on a source that is really live', () => {
    expect(isPulsing(match({ status: 'LIVE' }))).toBe(true)
    expect(isPulsing(match({ status: 'LIVE', delayed: true }))).toBe(false)
    expect(isPulsing(match({ status: 'LIVE', stale: true }))).toBe(false)
    expect(isPulsing(match({ status: 'LIVE', provider: 'replay' }))).toBe(false)
    expect(isPulsing(match({ status: 'HT' }))).toBe(false)
    expect(isPulsing(match({ status: 'FT' }))).toBe(false)
  })
})

describe('groupFixtures', () => {
  it('puts replays first, then competitions by first kick-off, unconfirmed times last', () => {
    const groups = groupFixtures([
      match({ match_id: 'late', competition: 'B', kickoff_utc: '2026-11-21T19:30:00Z' }),
      match({ match_id: 'tbc', competition: 'B', kickoff_utc: null }),
      match({ match_id: 'early', competition: 'A', kickoff_utc: '2026-11-21T12:00:00Z' }),
      match({ match_id: 'r', provider: 'replay', competition: 'UEFA Euro 2024', kickoff_utc: null }),
      match({ match_id: 'mid', competition: 'B', kickoff_utc: '2026-11-21T14:30:00Z' }),
    ])
    expect(groups.map((g) => g.title)).toEqual(['Replays: UEFA Euro 2024', 'A', 'B'])
    expect(groups[2].matches.map((m) => m.match_id)).toEqual(['mid', 'late', 'tbc'])
  })
})

describe('providerStateLabel', () => {
  it('reserves "Live" for sources of real live scores', () => {
    const live = ['fixtures', 'live_scores']
    expect(providerStateLabel({ name: 'openligadb', state: 'live', capabilities: live })).toBe('Live')
    expect(providerStateLabel({ name: 'replay', state: 'live', capabilities: live })).toBe('Ready')
    expect(providerStateLabel({ name: 'api_football', state: 'live', capabilities: ['incidents'] })).toBe('On demand')
    expect(providerStateLabel({ name: 'football_data', state: 'delayed', capabilities: live })).toBe('Delayed')
    expect(providerStateLabel({ name: 'football_data', state: 'key_needed', capabilities: live })).toBe('Key needed')
    expect(providerStateLabel({ name: 'espn', state: 'off', capabilities: live })).toBe('Off')
  })
})

describe('replayMatchLabel', () => {
  it('names the fixture without its result', () => {
    const final = { date: '2024-07-14', stage: 'Final', home: { id: 772, name: 'Spain', score: 2 }, away: { id: 768, name: 'England', score: 1 } }
    expect(replayMatchLabel(final)).toBe('14 Jul 2024 · Spain v England · Final')
    expect(replayMatchLabel({ ...final, stage: null })).toBe('14 Jul 2024 · Spain v England')
  })
})
