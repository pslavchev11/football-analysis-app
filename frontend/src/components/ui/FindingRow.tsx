import { type Icon, Info, TrendDown, TrendUp } from '@phosphor-icons/react'
import { cx } from '../../lib/cx'
import type { Finding, FindingSection } from '../../lib/types'
import { Tag } from './Tag'

/** The report section decides the reading: what they do well, where they can be hurt, or how they play. */
const GROUPS: Record<FindingSection, { icon: Icon; name: string; tone: string }> = {
  where_they_hurt_you: { icon: TrendUp, name: 'Strength', tone: 'text-ink' },
  where_to_hurt_them: { icon: TrendDown, name: 'Weakness', tone: 'text-bad' },
  how_they_play: { icon: Info, name: 'Tendency', tone: 'text-ink-3' },
}

type FindingRowProps = {
  finding: Finding
  /** When given, the whole row is a button that opens the finding's evidence. */
  onSelect?: (finding: Finding) => void
}

/** One rule-based finding: what kind, the claim, its numbers, how strong, how sure, and its stable ID. */
export function FindingRow({ finding, onSelect }: FindingRowProps) {
  const group = GROUPS[finding.section]
  const GroupIcon = group.icon
  const layout =
    'grid w-full grid-cols-[1.25rem_minmax(0,14rem)_minmax(0,1fr)_auto_2.25rem] items-center gap-x-3 border-b border-line px-3 py-2 text-left'

  const content = (
    <>
      <GroupIcon size={18} aria-hidden className={group.tone} />
      <span className="text-base font-semibold text-ink">
        <span className="sr-only">{group.name}: </span>
        {finding.title}
      </span>
      <span className="text-sm text-ink-2">{finding.detail}</span>
      <span className="flex items-center gap-1.5">
        <Tag tone={finding.severity === 'strong' ? 'accent' : 'neutral'}>
          {finding.severity === 'strong' ? 'Strong' : 'Notable'}
        </Tag>
        {finding.confidence === 'low' && <Tag tone="warn">Low confidence</Tag>}
      </span>
      <span className="num text-right text-xs text-ink-3">{finding.id}</span>
    </>
  )

  return onSelect ? (
    <button
      type="button"
      onClick={() => onSelect(finding)}
      className={cx(layout, '-outline-offset-2 transition-colors duration-150 ease-out hover:bg-raised')}
    >
      {content}
    </button>
  ) : (
    <div className={layout}>{content}</div>
  )
}
