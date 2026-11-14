import type { Sample, Venue } from '../../lib/sample'

type SampleControlProps = {
  sample: Sample
  /** The team's matches in the competition-season; options above it are disabled. */
  totalMatches: number | undefined
  /** International tournaments have no real home side: label the venues by listing order. */
  international: boolean
  onChange: (sample: Sample) => void
}

const SIZES = [
  { value: 'all', label: 'All', n: undefined },
  { value: '5', label: 'Last 5', n: 5 },
  { value: '3', label: 'Last 3', n: 3 },
] as const

/**
 * Which matches the hub describes. Disabled options are part of a radio group, so this renders its
 * own pair of groups rather than `Segmented`, which has no disabled state.
 */
export function SampleControl({ sample, totalMatches, international, onChange }: SampleControlProps) {
  const venues: { value: Venue | 'both'; label: string }[] = [
    { value: 'both', label: 'Both' },
    { value: 'home', label: international ? 'Listed first' : 'Home' },
    { value: 'away', label: international ? 'Listed second' : 'Away' },
  ]
  const size = sample.n == null ? 'all' : String(sample.n)
  const venue = sample.venue ?? 'both'

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Group
        label="Matches in sample"
        value={size}
        options={SIZES.map((o) => ({
          value: o.value,
          label: o.label,
          disabled: o.n != null && totalMatches != null && o.n > totalMatches,
        }))}
        onChange={(value) => onChange({ ...sample, n: value === 'all' ? undefined : Number(value) })}
      />
      <Group
        label="Venue"
        value={venue}
        options={venues.map((o) => ({ ...o, disabled: false }))}
        onChange={(value) => onChange({ ...sample, venue: value === 'both' ? undefined : (value as Venue) })}
      />
    </div>
  )
}

type GroupProps = {
  label: string
  value: string
  options: { value: string; label: string; disabled: boolean }[]
  onChange: (value: string) => void
}

function Group({ label, value, options, onChange }: GroupProps) {
  const enabled = options.filter((o) => !o.disabled)
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex divide-x divide-line-strong rounded-sm border border-line-strong">
      {options.map((option) => {
        const checked = option.value === value
        return (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={checked}
            disabled={option.disabled}
            title={option.disabled ? 'More matches than this team has played' : undefined}
            tabIndex={checked ? 0 : -1}
            onClick={() => onChange(option.value)}
            onKeyDown={(event) => {
              const step = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1 : event.key === 'ArrowLeft' || event.key === 'ArrowUp' ? -1 : 0
              if (!step) return
              event.preventDefault()
              const at = enabled.findIndex((o) => o.value === value)
              const next = enabled[(at + step + enabled.length) % enabled.length]
              onChange(next.value)
              const group = event.currentTarget.parentElement
              requestAnimationFrame(() => group?.querySelector<HTMLButtonElement>('[aria-checked="true"]')?.focus())
            }}
            className={
              checked
                ? 'h-7 bg-ink-2 px-3 text-sm font-semibold whitespace-nowrap text-ground'
                : 'h-7 px-3 text-sm whitespace-nowrap text-ink-2 transition-colors duration-150 ease-out hover:text-ink disabled:pointer-events-none disabled:text-ink-3 disabled:line-through'
            }
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}
