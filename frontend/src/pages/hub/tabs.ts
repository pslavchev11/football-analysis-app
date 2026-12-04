import type { FindingSection } from '../../lib/types'

/** The hub's tabs, their URL segment, and which finding categories each one shows at its top. */
export const HUB_TABS = [
  { id: 'overview', label: 'Overview', categories: null },
  { id: 'pressing', label: 'Pressing', categories: ['pressing'] },
  { id: 'build-up', label: 'Build-up', categories: ['build_up', 'territory'] },
  { id: 'chances', label: 'Chances', categories: ['attack', 'defence'] },
  { id: 'set-pieces', label: 'Set pieces', categories: ['set_pieces'] },
  { id: 'players', label: 'Players', categories: ['players'] },
  { id: 'matches', label: 'Matches', categories: [] },
  { id: 'report', label: 'Report', categories: [] },
  { id: 'ask', label: 'Ask', categories: [] },
] as const satisfies readonly { id: string; label: string; categories: readonly string[] | null }[]

export type HubTabId = (typeof HUB_TABS)[number]['id']

/**
 * An unknown or missing tab segment renders Overview. Also maps a finding's `evidence.tab`, which
 * the API writes as "set pieces" or "build-up", onto the URL segment.
 */
export function resolveTab(segment: string | undefined): HubTabId {
  const normalised = (segment ?? '').trim().toLowerCase().replace(/[\s_]+/g, '-')
  return HUB_TABS.find((tab) => tab.id === normalised)?.id ?? 'overview'
}

type Sectioned = { category: string; section: FindingSection }

/** The findings a tab lists at its top: every one on Overview, its own categories elsewhere. */
export function tabFindings<F extends Sectioned>(tab: HubTabId, findings: readonly F[]): F[] {
  const { categories } = HUB_TABS.find((t) => t.id === tab)!
  return categories === null ? [...findings] : findings.filter((f) => (categories as readonly string[]).includes(f.category))
}

/** The findings rail holds what the tab does not already show, so no finding is on screen twice. */
export function railFindings<F extends Sectioned>(tab: HubTabId, findings: readonly F[]): F[] {
  const shown = new Set(tabFindings(tab, findings))
  return findings.filter((f) => !shown.has(f))
}

/** The report's sections, in the report's order, so Overview and Report read the same way. */
export const FINDING_SECTIONS: readonly { section: FindingSection; title: string; empty: string }[] = [
  { section: 'how_they_play', title: 'How they play', empty: 'No clear tendency in this sample.' },
  { section: 'where_they_hurt_you', title: 'Where they hurt you', empty: 'No clear strength in this sample.' },
  { section: 'where_to_hurt_them', title: 'Where to hurt them', empty: 'No clear weakness in this sample.' },
]

/** Findings grouped by report section, keeping the API's order inside each group. */
export function groupBySection<F extends Sectioned>(findings: readonly F[]) {
  return FINDING_SECTIONS.map((s) => ({ ...s, findings: findings.filter((f) => f.section === s.section) }))
}
