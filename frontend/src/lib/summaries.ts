/**
 * One-sentence text summaries of each chart, computed from the same payload the chart draws.
 * They are the figure captions and the charts' text equivalents.
 */
import type { EntryZones, Formations, HeatGrid, PassNetwork, ShotRow } from '../api/types'
import { formatMetric } from './format'
import { positionAbbr } from './positions'

const pct = (value: number | null) => (value == null ? formatMetric(null, 0) : `${value.toFixed(0)}%`)

export function entriesSummary(entries: EntryZones): string {
  const total = entries.left.count + entries.centre.count + entries.right.count
  if (total === 0) return 'No final-third entries in this sample.'
  return `${pct(entries.left.pct)} of final-third entries come down the left, ${pct(entries.centre.pct)} through the centre, ${pct(entries.right.pct)} down the right.`
}

/** Non-penalty shots only: penalties are not drawn on the maps. */
export function nonPenalty<T extends { sub_type: string | null }>(shots: T[]): T[] {
  return shots.filter((s) => s.sub_type !== 'Penalty')
}

export function shotsSummary(shots: Pick<ShotRow, 'xg' | 'outcome' | 'sub_type'>[], what: string): string {
  const open = nonPenalty(shots)
  const penalties = shots.length - open.length
  const tail = penalties > 0 ? ` Penalties not shown (${penalties}).` : ' Penalties not shown.'
  if (open.length === 0) return `No ${what} in this sample.${tail}`
  const xg = open.reduce((sum, s) => sum + (s.xg ?? 0), 0)
  const goals = open.filter((s) => s.outcome === 'Goal').length
  const label = what[0].toUpperCase() + what.slice(1)
  return `${label}: ${open.length}, worth ${xg.toFixed(2)} xG, ${goals} ${goals === 1 ? 'goal' : 'goals'}.${tail}`
}

/** Columns 8 and up are x >= 80: the final third, as in the pressures-in-final-third metric. */
export function pressureSummary(grid: HeatGrid): string {
  const total = grid.cells.reduce((sum, v) => sum + v, 0)
  if (total === 0) return 'No pressures in this sample.'
  const finalThirdFrom = Math.round((grid.cols * 80) / 120)
  const high = grid.cells.reduce((sum, v, i) => (i % grid.cols >= finalThirdFrom ? sum + v : sum), 0)
  return `${total.toFixed(0)} pressures per 90, ${((100 * high) / total).toFixed(0)}% of them in the final third.`
}

export function networkSummary(network: PassNetwork): string {
  if (network.nodes.length === 0) return 'No completed open-play passes in this sample.'
  const hub = network.nodes[0]
  const pairs = new Map<string, number>()
  for (const e of network.edges) {
    const key = [e.source, e.target].sort().join('|')
    pairs.set(key, (pairs.get(key) ?? 0) + e.count)
  }
  const [link, count] = [...pairs.entries()].sort((a, b) => b[1] - a[1])[0] ?? []
  const perMatch = (n: number) => (n / Math.max(network.matches, 1)).toFixed(0)
  const first = `Most passes come from ${positionAbbr(hub.position)} (${perMatch(hub.count)} per match)`
  if (!link || count == null) return `${first}.`
  const [a, b] = link.split('|')
  return `${first}; the busiest link is ${positionAbbr(a)} and ${positionAbbr(b)} (${perMatch(count)} per match).`
}

export function formationsSummary(data: Formations): string {
  if (data.formations.length === 0) return 'No starting formations recorded in this sample.'
  const starts = data.formations
    .map((f) => `${f.formation ?? 'unknown'} (${f.starts} ${f.starts === 1 ? 'start' : 'starts'})`)
    .join(', ')
  const shifts = data.shifts.length
  return `Starting formations: ${starts}. ${shifts === 0 ? 'No' : shifts} in-match ${shifts === 1 ? 'change' : 'changes'} of shape.`
}
