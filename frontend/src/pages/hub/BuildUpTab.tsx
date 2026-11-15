import { useChart } from '../../api/queries'
import { ChartFigure } from '../../components/hub/ChartFigure'
import { MetricGroup } from '../../components/hub/MetricGroup'
import { NetworkLayer } from '../../components/pitch/NetworkLayer'
import { Pitch } from '../../components/pitch/Pitch'
import { ZoneLayer } from '../../components/pitch/ZoneLayer'
import { entriesSummary, networkSummary } from '../../lib/summaries'
import { useHub } from './context'
import { METRIC_GROUPS } from './metricGroups'
import { ChartSlot, TabFindings } from './shared'

export default function BuildUpTab() {
  const { teamId, cid, sid, sample, profile, selected } = useHub()
  const network = useChart('pass_network', teamId, cid, sid, sample)
  const entries = useChart('entries', teamId, cid, sid, sample)
  const name = profile.team.name ?? 'The team'
  return (
    <>
      <TabFindings categories={['build_up', 'territory']} />
      <div className="grid border-b border-line desk:grid-cols-2">
        <ChartSlot query={network} aspect="aspect-[84/124]">
          {(data) => (
            <ChartFigure title="Pass network by position" summary={networkSummary(data)} chartName="pass_network" selected={selected}>
              <div className="mx-auto max-w-sm">
                <Pitch orientation="vertical" aria-label={`${name} pass network. ${networkSummary(data)}`}>
                  <NetworkLayer nodes={data.nodes} edges={data.edges} />
                </Pitch>
              </div>
            </ChartFigure>
          )}
        </ChartSlot>
        <ChartSlot query={entries} aspect="aspect-[84/64]">
          {(data) => (
            <ChartFigure title="Final-third entries by lane" summary={entriesSummary(data)} chartName="entries" selected={selected}>
              <div className="mx-auto max-w-sm">
                <Pitch orientation="vertical" half="attacking" aria-label={`${name} final-third entries by lane. ${entriesSummary(data)}`}>
                  <ZoneLayer left={data.left.pct} centre={data.centre.pct} right={data.right.pct} />
                </Pitch>
              </div>
            </ChartFigure>
          )}
        </ChartSlot>
      </div>
      <MetricGroup title="Build-up" metrics={profile.metrics} keys={METRIC_GROUPS.buildUp} />
    </>
  )
}
