import { WarningCircle } from '@phosphor-icons/react'
import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { useLiveMatches, useProviders, useStartReplay } from '../../api/live'
import { useCompetitionMatches, useCompetitions } from '../../api/queries'
import { QueryError } from '../../components/hub/QueryError'
import { FixtureList } from '../../components/live/FixtureList'
import { ProviderStrip } from '../../components/live/ProviderStrip'
import { ReplayLauncher } from '../../components/live/ReplayLauncher'
import { PageHeader } from '../../components/shell/PageHeader'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/EmptyState'
import { Field, TextInput } from '../../components/ui/Field'
import { Segmented } from '../../components/ui/Segmented'
import { Skeleton, SkeletonRows } from '../../components/ui/Skeleton'
import { defaultCompetition } from '../../lib/competition'
import { formatDay, isDay, localDay, shiftDay } from '../../lib/time'

type Quick = 'yesterday' | 'today' | 'tomorrow' | 'other'

/** The API-Football entry point: that source has no fixture list, so a fixture is opened by ID. */
function OpenById() {
  const navigate = useNavigate()
  const [id, setId] = useState('')
  const valid = /^\d+$/.test(id)
  return (
    <form
      aria-label="Open an API-Football fixture"
      className="flex flex-wrap items-end gap-3 border-b border-line px-4 py-3"
      onSubmit={(event) => {
        event.preventDefault()
        if (valid) navigate(`/live/api_football/${id}`)
      }}
    >
      <Field label="API-Football fixture ID" className="w-48">
        <TextInput value={id} onChange={setId} inputMode="numeric" className="num" />
      </Field>
      <Button type="submit" disabled={!valid}>
        Load detail
      </Button>
      <p className="max-w-md pb-1.5 text-sm text-pretty text-ink-3">One request per fixture, kept for 15 minutes. This source is never polled.</p>
    </form>
  )
}

/** `/live`: the sources, the replay launcher and the day's fixtures. */
export default function LiveIndex() {
  const navigate = useNavigate()
  const [search, setSearch] = useSearchParams()
  const today = localDay()
  const requested = search.get('day')
  const day = isDay(requested) ? requested : today
  const setDay = (next: string) => setSearch(next === today ? {} : { day: next }, { replace: true })
  const quick: Quick = day === today ? 'today' : day === shiftDay(today, -1) ? 'yesterday' : day === shiftDay(today, 1) ? 'tomorrow' : 'other'

  const providers = useProviders()
  const fixtures = useLiveMatches(day)
  const competitions = useCompetitions()
  const startReplay = useStartReplay()

  const [season, setSeason] = useState<string | null>(null)
  const fallback = competitions.data ? defaultCompetition(competitions.data) : undefined
  const seasonKey = season ?? (fallback ? `${fallback.competition_id}/${fallback.season_id}` : '')
  const [cid, sid] = seasonKey ? seasonKey.split('/').map(Number) : [undefined, undefined]
  const seasonMatches = useCompetitionMatches(cid, sid)

  const apiFootball = providers.data?.find((p) => p.name === 'api_football')
  // A replay has no date of its own: it is listed with today's matches, not on other days.
  const listed = fixtures.data?.matches.filter((m) => m.provider !== 'replay' || day === today)

  return (
    <>
      <PageHeader title="Match centre" meta={<span className="num">{formatDay(day)}</span>} />

      {competitions.data && competitions.data.length > 0 ? (
        <ReplayLauncher
          competitions={competitions.data}
          season={seasonKey}
          onSeasonChange={setSeason}
          matches={seasonMatches.data}
          starting={startReplay.isPending}
          error={startReplay.error?.message ?? seasonMatches.error?.message ?? null}
          onStart={(request) =>
            startReplay.mutate(request, { onSuccess: ({ session_id }) => navigate(`/live/replay/${session_id}`) })
          }
        />
      ) : competitions.data ? (
        <div className="border-b border-line">
          <EmptyState message="No match data is ingested yet, so there is nothing to replay. Run make ingest SET=euro2024." />
        </div>
      ) : null}

      {apiFootball?.enabled && <OpenById />}

      <div className="flex flex-wrap items-end gap-x-4 gap-y-3 border-b border-line px-4 py-3">
        <Segmented
          label="Day"
          value={quick}
          onChange={(value) => {
            if (value !== 'other') setDay(shiftDay(today, value === 'yesterday' ? -1 : value === 'tomorrow' ? 1 : 0))
          }}
          options={[
            { value: 'yesterday', label: 'Yesterday' },
            { value: 'today', label: 'Today' },
            { value: 'tomorrow', label: 'Tomorrow' },
          ]}
        />
        <Field label="Another day" className="w-40">
          <TextInput type="date" value={day} onChange={(value) => isDay(value) && setDay(value)} />
        </Field>
        <p className="pb-1.5 text-sm text-ink-3">Kick-off times are on your clock.</p>
      </div>

      {fixtures.data?.errors.map((error) => (
        <p key={error.provider} role="alert" className="flex items-center gap-2 border-b border-line px-4 py-2 text-warn">
          <WarningCircle size={16} aria-hidden className="shrink-0" />
          <span>
            <span className="font-semibold">{error.label}:</span> {error.message}. Other sources are unaffected.
          </span>
        </p>
      ))}

      {fixtures.error ? (
        <QueryError error={fixtures.error} onRetry={() => void fixtures.refetch()} />
      ) : !listed ? (
        <SkeletonRows count={8} />
      ) : listed.length === 0 ? (
        <EmptyState
          message="No matches on this day."
          action={
            quick !== 'today' ? (
              <Button size="sm" onClick={() => setDay(today)}>
                Back to today
              </Button>
            ) : undefined
          }
        />
      ) : (
        <FixtureList matches={listed} />
      )}

      <section aria-label="Data sources" className="mt-6 border-t border-line">
        <h2 className="border-b border-line bg-panel px-4 py-1.5 text-sm font-semibold text-ink-2">Data sources</h2>
      {providers.error ? (
          <QueryError error={providers.error} onRetry={() => void providers.refetch()} />
        ) : providers.data ? (
          <ProviderStrip providers={providers.data} />
        ) : (
          <div role="status" aria-label="Loading sources" className="border-b border-line px-4 py-3">
            <Skeleton className="h-10 w-full" />
          </div>
        )}
      </section>
    </>
  )
}
