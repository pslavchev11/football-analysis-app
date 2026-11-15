import type { Finding } from '../../api/types'
import { FindingRow } from '../ui/FindingRow'

type FindingsRailProps = {
  findings: Finding[]
  /** Matches in the sample (the profile's `sample.matches`). */
  matches: number
  selectedId: string | null
  onSelect: (finding: Finding) => void
}

export const NO_FINDINGS = 'Nothing stands out from the competition average in this sample.'

/** Every finding for the sample, in the API's order. Selecting one opens its evidence. */
export function FindingsRail({ findings, matches, selectedId, onSelect }: FindingsRailProps) {
  return (
    <section aria-labelledby="findings-heading" className="min-w-0">
      <div className="border-b border-line px-3 py-2.5">
        <h2 id="findings-heading" className="text-xs font-semibold tracking-[0.04em] text-ink-2 uppercase">
          Findings
        </h2>
        <p className="text-sm text-ink-2">
          <span className="num">{findings.length}</span> {findings.length === 1 ? 'finding' : 'findings'} from{' '}
          <span className="num">{matches}</span> {matches === 1 ? 'match' : 'matches'}
        </p>
      </div>
      {findings.length === 0 ? (
        <p className="px-3 py-4 text-sm text-ink-2">{NO_FINDINGS}</p>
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
