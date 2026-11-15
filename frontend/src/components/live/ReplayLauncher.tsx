import { Play } from '@phosphor-icons/react'
import { useState } from 'react'
import type { Competition, MatchRow } from '../../api/types'
import { competitionTitle } from '../../lib/competition'
import { replayMatchLabel } from '../../lib/live'
import { Button } from '../ui/Button'
import { Field, Select, TextInput } from '../ui/Field'
import { Segmented } from '../ui/Segmented'

const REPLAY_SPEEDS = [
  { value: '1', label: '1x' },
  { value: '10', label: '10x' },
  { value: '60', label: '60x' },
] as const
type ReplaySpeed = (typeof REPLAY_SPEEDS)[number]['value']

const seasonKey = (c: Pick<Competition, 'competition_id' | 'season_id'>) => `${c.competition_id}/${c.season_id}`

type ReplayLauncherProps = {
  competitions: Competition[]
  /** The chosen competition-season as "cid/sid". */
  season: string
  onSeasonChange: (season: string) => void
  /** Matches of the chosen season; undefined while they load. */
  matches: MatchRow[] | undefined
  onStart: (request: { match_id: number; speed: number; start_minute: number }) => void
  starting: boolean
  error?: string | null
}

/** Pick an ingested match and play it as if it were live. The primary action of the match centre. */
export function ReplayLauncher({ competitions, season, onSeasonChange, matches, onStart, starting, error }: ReplayLauncherProps) {
  const [matchId, setMatchId] = useState('')
  const [speed, setSpeed] = useState<ReplaySpeed>('60')
  const [startMinute, setStartMinute] = useState('0')

  const ordered = [...(matches ?? [])].sort((a, b) => b.date.localeCompare(a.date) || b.match_id - a.match_id)
  // A match of another season is no longer in the list: fall back to "nothing chosen".
  const chosen = ordered.some((m) => String(m.match_id) === matchId) ? matchId : ''
  const minute = Number(startMinute)
  const minuteValid = startMinute.trim() !== '' && Number.isInteger(minute) && minute >= 0 && minute <= 120

  return (
    <form
      aria-label="Replay a match"
      className="border-b border-line px-4 py-3"
      onSubmit={(event) => {
        event.preventDefault()
        if (chosen && minuteValid) onStart({ match_id: Number(chosen), speed: Number(speed), start_minute: minute })
      }}
    >
      <div className="flex flex-wrap items-end gap-x-4 gap-y-3">
        <Field label="Competition" className="w-56">
          <Select
            value={season}
            onChange={(value) => {
              onSeasonChange(value)
              setMatchId('')
            }}
            options={competitions.map((c) => ({ value: seasonKey(c), label: competitionTitle(c) }))}
          />
        </Field>
        <Field label="Match" className="min-w-64 flex-1 basis-80">
          <Select
            value={chosen}
            onChange={setMatchId}
            disabled={!matches}
            placeholder={matches ? 'Choose a match' : 'Loading matches'}
            options={ordered.map((m) => ({ value: String(m.match_id), label: replayMatchLabel(m) }))}
          />
        </Field>
        <div className="flex flex-col gap-1 text-sm text-ink-2">
          <span aria-hidden>Speed</span>
          <Segmented label="Speed" value={speed} onChange={setSpeed} options={[...REPLAY_SPEEDS]} />
        </div>
        <Field label="Start at minute" className="w-28">
          <TextInput
            type="number"
            inputMode="numeric"
            min={0}
            max={120}
            step={1}
            value={startMinute}
            onChange={setStartMinute}
            aria-invalid={!minuteValid}
            aria-describedby={minuteValid ? undefined : 'replay-minute-error'}
          />
        </Field>
        <Button type="submit" variant="primary" disabled={!chosen || !minuteValid || starting}>
          <Play size={14} weight="fill" aria-hidden />
          {starting ? 'Starting' : 'Start replay'}
        </Button>
      </div>
      {!minuteValid && (
        <p id="replay-minute-error" className="mt-2 text-sm text-bad">
          The start minute must be a whole number from 0 to 120.
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-sm text-bad">
          {error}
        </p>
      )}
    </form>
  )
}
