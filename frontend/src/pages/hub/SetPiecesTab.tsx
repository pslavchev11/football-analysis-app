import { MetricGroup } from '../../components/hub/MetricGroup'
import { useHub } from './context'
import { METRIC_GROUPS } from './metricGroups'
import { ShotMaps } from './ShotMaps'
import { TabFindings } from './shared'

export default function SetPiecesTab() {
  const { profile } = useHub()
  return (
    <>
      <TabFindings categories={['set_pieces']} />
      <p className="border-b border-line px-3 py-2 text-sm text-ink-2">
        A set-piece shot is a direct free kick, or a shot within 15 seconds of a corner or free-kick pass in the same
        possession.
      </p>
      <ShotMaps setPieces />
      <MetricGroup title="Set pieces" metrics={profile.metrics} keys={METRIC_GROUPS.setPieces} />
    </>
  )
}
