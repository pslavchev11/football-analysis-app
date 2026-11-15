import { Navigate } from 'react-router'
import { useCompetitions, useHealth, useRefresh } from '../api/queries'
import { QueryError } from '../components/hub/QueryError'
import { PageHeader } from '../components/shell/PageHeader'
import { Button } from '../components/ui/Button'
import { SkeletonRows } from '../components/ui/Skeleton'
import { defaultCompetition } from '../lib/competition'

/** `/`: sends the user to a competition table, or explains how to load data when there is none. */
export default function Home() {
  const health = useHealth()
  const competitions = useCompetitions()
  const refresh = useRefresh()

  const error = health.error ?? competitions.error
  if (error) {
    return (
      <QueryError
        error={error}
        onRetry={() => {
          void health.refetch()
          void competitions.refetch()
        }}
      />
    )
  }
  if (!health.data || !competitions.data) {
    return (
      <>
        <PageHeader title="Opponents" />
        <SkeletonRows count={8} />
      </>
    )
  }

  const target = health.data.data_ready ? defaultCompetition(competitions.data) : undefined
  if (target) return <Navigate replace to={`/c/${target.competition_id}/${target.season_id}`} />

  return (
    <>
      <PageHeader title="No match data yet" />
      <div className="flex flex-col items-start gap-3 px-4 py-6">
        <p className="text-ink-2">Download and convert a competition, then refresh:</p>
        <code className="num rounded-sm bg-panel px-3 py-2 text-ink">make ingest SET=euro2024</code>
        <Button variant="primary" onClick={() => refresh.mutate()} disabled={refresh.isPending}>
          {refresh.isPending ? 'Refreshing' : 'Refresh'}
        </Button>
        {refresh.isError && <p className="text-sm text-bad">{refresh.error.message}</p>}
      </div>
    </>
  )
}
