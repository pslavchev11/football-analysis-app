import { createContext, useContext } from 'react'
import type { Competition, Finding, Profile } from '../../api/types'
import type { Sample } from '../../lib/sample'

/** What every hub tab needs: where it is, which sample, and the profile and findings already loaded. */
export type HubState = {
  cid: number
  sid: number
  teamId: number
  sample: Sample
  competition: Competition | undefined
  profile: Profile
  findings: Finding[]
  /** The finding named by `?f=`, when it is in the current list. */
  selected: Finding | null
  selectFinding: (finding: Finding) => void
}

export const HubContext = createContext<HubState | null>(null)

export function useHub(): HubState {
  const state = useContext(HubContext)
  if (!state) throw new Error('useHub must be used inside the Opponent Hub')
  return state
}
