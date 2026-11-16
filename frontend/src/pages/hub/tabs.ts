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
