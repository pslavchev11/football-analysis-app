import { useChart } from '../../api/queries'
import { ChartFigure } from '../../components/hub/ChartFigure'
import { MetricGroup } from '../../components/hub/MetricGroup'
import { Pitch } from '../../components/pitch/Pitch'
import { ZoneLayer } from '../../components/pitch/ZoneLayer'
import { entriesSummary, formationsSummary } from '../../lib/summaries'
import { useHub } from './context'
import { METRIC_GROUPS } from './metricGroups'
import { ChartSlot, TabFindings } from './shared'

/** In-match shape changes listed by name; the rest are counted. */
const SHIFTS_SHOWN = 4

export default function OverviewTab() {
  const { teamId, cid, sid, sample, profile, selected } = useHub()
  const formations = useChart('formations', teamId, cid, sid, sample)
  const entries = useChart('entries', teamId, cid, sid, sample)
  const name = profile.team.name ?? 'The team'

  return (
    <>
      <TabFindings categories={null} limit={5} />
      <div className="grid border-b border-line desk:grid-cols-2">
        <ChartSlot query={formations} aspect="h-24">
          {(data) => (
            <ChartFigure title="Starting formations" summary={formationsSummary(data)} chartName="formations" selected={selected}>
              {data.formations.length > 0 && (
                <ul className="divide-y divide-line border-y border-line">
                  {data.formations.map((f) => (
                    <li key={f.formation ?? 'unknown'} className="flex h-9 items-center justify-between px-1">
                      <span className="num">{f.formation ?? 'Unknown'}</span>
                      <span className="num text-ink-2">
                        {f.starts} {f.starts === 1 ? 'start' : 'starts'}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
              {data.shifts.length > 0 && (
                <p className="mt-2 text-sm text-ink-2">
                  In-match changes:{' '}
                  {data.shifts.slice(0, SHIFTS_SHOWN).map((s, i) => (
                    <span key={`${s.match_id}-${s.minute}-${i}`} className="num">
                      {i > 0 && ', '}
                      {s.from ?? '?'} to {s.to ?? '?'} ({s.minute}')
                    </span>
                  ))}
                  {data.shifts.length > SHIFTS_SHOWN && `, and ${data.shifts.length - SHIFTS_SHOWN} more`}
                </p>
              )}
            </ChartFigure>
          )}
        </ChartSlot>
        <ChartSlot query={entries}>
          {(data) => (
            <ChartFigure title="Final-third entries by lane" summary={entriesSummary(data)} chartName="entries" selected={selected}>
              <div className="max-w-md">
                <Pitch half="attacking" aria-label={`${name} final-third entries by lane. ${entriesSummary(data)}`}>
                  <ZoneLayer left={data.left.pct} centre={data.centre.pct} right={data.right.pct} />
                </Pitch>
              </div>
            </ChartFigure>
          )}
        </ChartSlot>
      </div>
      <div className="grid gap-x-6 desk:grid-cols-2">
        <MetricGroup title="Attack" metrics={profile.metrics} keys={METRIC_GROUPS.attack} />
        <MetricGroup title="Defence" metrics={profile.metrics} keys={METRIC_GROUPS.defence} />
        <MetricGroup title="Pressing" metrics={profile.metrics} keys={METRIC_GROUPS.pressing} />
        <MetricGroup title="Build-up" metrics={profile.metrics} keys={METRIC_GROUPS.buildUp} />
      </div>
    </>
  )
}
