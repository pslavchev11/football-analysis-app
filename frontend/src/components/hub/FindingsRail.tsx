import type { Finding } from '../../api/types'
import { FindingRow } from '../ui/FindingRow'

type FindingsRailProps = {
  findings: Finding[]
  /** The page already lists some findings above: these are the others. */
  others?: boolean
  /** Matches in the sample (the profile's `sample.matches`). */
  matches: number
  selectedId: string | null
  onSelect: (finding: Finding) => void
}

export const NO_FINDINGS = 'Nothing stands out from the competition average in this sample.'

/**
 * The sample's findings in the API's order, less any the page already shows. Selecting one opens
 * its evidence.
 */
export function FindingsRail({ findings, others, matches, selectedId, onSelect }: FindingsRailProps) {
  return (
    <section aria-labelledby="findings-heading" className="min-w-0">
      <div className="border-b border-line px-3 py-2.5">
        <h2 id="findings-heading" className="text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">
          {others ? 'Other findings' : 'Findings'}
        </h2>
        <p className="text-sm text-ink-2">
          <span className="num">{findings.length}</span> {others ? 'more ' : ''}{findings.length === 1 ? 'finding' : 'findings'} from{' '}
          <span className="num">{matches}</span> {matches === 1 ? 'match' : 'matches'}
        </p>
      </div>
      {findings.length === 0 ? (
        <p className="px-3 py-4 text-sm text-ink-2">{others ? 'Every finding for this sample is listed on this page.' : NO_FINDINGS}</p>
      ) : (
        findings.map((finding) => (
          <FindingRow
            key={finding.id}
            finding={finding}
            matches={matches}
            onSelect={onSelect}
            selected={finding.id === selectedId}
            compact
          />
        ))
      )}
    </section>
  )
}
