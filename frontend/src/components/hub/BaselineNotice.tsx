import { Info } from '@phosphor-icons/react'

/** Why there are no averages, ranks or attributes here. The text is the API's `baseline.reason`. */
export function BaselineNotice({ reason }: { reason: string | null }) {
  return (
    <p role="note" className="flex items-start gap-2 border-b border-line px-4 py-2.5 text-sm text-ink-2">
      <Info size={16} aria-hidden className="mt-px shrink-0 text-warn" />
      <span>
        {reason ?? 'There is no competition average for this dataset.'} Values are shown without ranks or comparison
        tracks.
      </span>
    </p>
  )
}
