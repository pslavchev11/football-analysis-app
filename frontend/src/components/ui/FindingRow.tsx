import { Compass, Crosshair, type Icon, Lightning } from '@phosphor-icons/react'
import { cx } from '../../lib/cx'
import type { Confidence, Finding, FindingSection } from '../../lib/types'
import { Tag } from './Tag'

/**
 * The report section decides the reading: what they do well, where they can be hurt, or how they
 * play. Volt marks the scouted team's advantage, so only a strength wears it.
 */
const KINDS: Record<FindingSection, { icon: Icon; name: string; tone: string }> = {
  where_they_hurt_you: { icon: Lightning, name: 'Strength', tone: 'text-accent' },
  where_to_hurt_them: { icon: Crosshair, name: 'Weakness', tone: 'text-bad' },
  how_they_play: { icon: Compass, name: 'Tendency', tone: 'text-ink-3' },
}

const CONFIDENCE: Record<Confidence, string> = { low: 'Low', medium: 'Medium', high: 'High' }

type FindingRowProps = {
  finding: Finding
  /** Matches in the sample the finding was computed on (the profile's `sample.matches`). */
  matches?: number
  /** When given, the whole row is a button that opens the finding's evidence. */
  onSelect?: (finding: Finding) => void
  /** Stacked layout for a narrow column such as the findings rail. */
  compact?: boolean
  /** Marks the finding whose evidence is on screen. */
  selected?: boolean
}

/**
 * One rule-based finding, in briefing order: what kind it is and the claim, what to do about it,
 * then the numbers behind it. How clear the signal is, how sure the sample makes it, and the
 * stable ID sit on the right.
 */
export function FindingRow({ finding, matches, onSelect, compact, selected }: FindingRowProps) {
  const kind = KINDS[finding.section]
  const KindIcon = kind.icon
  const clear = finding.severity === 'strong'
  const sample = `${CONFIDENCE[finding.confidence]} confidence${matches != null ? `, ${matches} ${matches === 1 ? 'match' : 'matches'}` : ''}`
  const layout = cx(
    'w-full border-b border-line px-3 py-2.5 text-left',
    compact
      ? 'block'
      : 'grid grid-cols-[1.25rem_minmax(0,11rem)_minmax(0,1fr)_auto_2.25rem] items-start gap-x-3',
    selected && 'bg-raised',
  )

  const content = compact ? (
    <>
      <span className="flex items-start gap-2">
        <KindIcon size={18} aria-hidden className={cx('mt-px shrink-0', kind.tone)} />
        <span className="min-w-0 flex-1">
          <span className="block text-base font-semibold text-ink">{finding.title}</span>
          <span className={cx('block text-xs', kind.tone)}>{kind.name}</span>
        </span>
        <span className="num pt-0.5 text-xs text-ink-3">{finding.id}</span>
      </span>
      <span className="mt-1 block pl-7">
        {finding.implication && <span className="block text-base text-ink">{finding.implication}</span>}
        <span className="block text-sm text-ink-2">{finding.detail}</span>
        <span className="mt-1.5 flex flex-wrap items-center gap-1.5">
          <Tag tone={clear ? 'strong' : 'neutral'}>{clear ? 'Clear' : 'Notable'}</Tag>
          <Tag tone={finding.confidence === 'low' ? 'warn' : 'neutral'}>{sample}</Tag>
        </span>
      </span>
    </>
  ) : (
    <>
      <KindIcon size={18} aria-hidden className={cx('mt-px', kind.tone)} />
      <span>
        <span className="block text-base font-semibold text-ink">{finding.title}</span>
        <span className={cx('block text-xs', kind.tone)}>{kind.name}</span>
      </span>
      <span>
        {finding.implication && <span className="block text-base text-ink">{finding.implication}</span>}
        <span className="block text-sm text-ink-2">{finding.detail}</span>
      </span>
      <span className="flex items-center gap-1.5">
        {/* "Clear", not "Strong": on a weakness, "Strong" reads as a strength. */}
        <Tag tone={clear ? 'strong' : 'neutral'}>{clear ? 'Clear' : 'Notable'}</Tag>
        <Tag tone={finding.confidence === 'low' ? 'warn' : 'neutral'}>{sample}</Tag>
      </span>
      <span className="num pt-0.5 text-right text-xs text-ink-3">{finding.id}</span>
    </>
  )

  return onSelect ? (
    <button
      type="button"
      onClick={() => onSelect(finding)}
      aria-pressed={selected}
      className={cx(layout, '-outline-offset-2 transition-colors duration-150 ease-out hover:bg-raised')}
    >
      {content}
    </button>
  ) : (
    <div className={layout}>{content}</div>
  )
}
