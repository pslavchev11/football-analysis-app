import type { ProviderInfo, ProviderState } from '../../api/live'
import { providerStateLabel } from '../../lib/live'
import { Tag, type TagTone } from '../ui/Tag'

const TONE: Record<ProviderState, TagTone> = { live: 'strong', delayed: 'warn', key_needed: 'neutral', off: 'neutral' }

/** One item per source: what it is, whether it is on, and how much of its request budget is used. */
export function ProviderStrip({ providers }: { providers: ProviderInfo[] }) {
  return (
    <ul aria-label="Data sources" className="grid grid-cols-2 border-b border-line desk:grid-cols-5">
      {providers.map((p) => (
        <li key={p.name} className="min-w-0 border-line px-4 py-3 not-last:border-r max-desk:border-b">
          <p className="flex flex-wrap items-center gap-2">
            <span className="font-semibold">{p.label}</span>
            <Tag tone={TONE[p.state]}>{providerStateLabel(p)}</Tag>
          </p>
          {p.budget && p.enabled && (
            <p className="mt-1 text-xs text-ink-2">
              <span className="num">
                {p.budget.used}/{p.budget.limit}
              </span>{' '}
              requests this {p.budget.window}
            </p>
          )}
          {p.note && <p className="mt-1 text-xs text-pretty text-ink-3">{p.note}</p>}
        </li>
      ))}
    </ul>
  )
}
