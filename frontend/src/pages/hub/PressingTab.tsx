import { useChart } from '../../api/queries'
import { ChartFigure } from '../../components/hub/ChartFigure'
import { MetricGroup } from '../../components/hub/MetricGroup'
import { HeatGridLayer } from '../../components/pitch/HeatGridLayer'
import { Pitch } from '../../components/pitch/Pitch'
import { pressureSummary } from '../../lib/summaries'
import { useHub } from './context'
import { METRIC_GROUPS } from './metricGroups'
import { ChartSlot, TabFindings } from './shared'

export default function PressingTab() {
  const { teamId, cid, sid, sample, profile, selected } = useHub()
  const grid = useChart('pressure_grid', teamId, cid, sid, sample)
  const name = profile.team.name ?? 'The team'
  return (
    <>
      <TabFindings categories={['pressing']} />
      <div className="border-b border-line">
        <ChartSlot query={grid}>
          {(data) => (
            <ChartFigure title="Where they press" summary={pressureSummary(data)} chartName="pressure_grid" selected={selected}>
              <div className="max-w-3xl">
                <Pitch aria-label={`${name} pressures per 90 by 10-yard cell. ${pressureSummary(data)}`}>
                  <HeatGridLayer {...data} format={(v) => `${v.toFixed(1)} pressures per 90`} />
                </Pitch>
              </div>
            </ChartFigure>
          )}
        </ChartSlot>
      </div>
      <MetricGroup title="Pressing" metrics={profile.metrics} keys={METRIC_GROUPS.pressing} />
    </>
  )
}
