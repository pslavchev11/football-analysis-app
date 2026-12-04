import { MetricGroup } from '../../components/hub/MetricGroup'
import { useHub } from './context'
import { METRIC_GROUPS } from './metricGroups'
import { ShotMaps } from './ShotMaps'
import { TabFindings } from './shared'

export default function ChancesTab() {
  const { profile } = useHub()
  return (
    <>
      <TabFindings tab="chances" />
      <ShotMaps />
      <MetricGroup title="Chances" metrics={profile.metrics} keys={METRIC_GROUPS.chances} />
    </>
  )
}
