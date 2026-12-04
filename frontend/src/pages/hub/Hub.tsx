import { useCallback, useEffect, useMemo } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router'
import { useCompetitions, useCompetitionTable, useFindings, useProfile } from '../../api/queries'
import type { Finding } from '../../api/types'
import { BaselineNotice } from '../../components/hub/BaselineNotice'
import { FindingsRail } from '../../components/hub/FindingsRail'
import { HubHeader } from '../../components/hub/HubHeader'
import { QueryError } from '../../components/hub/QueryError'
import { SampleControl } from '../../components/hub/SampleControl'
import { TopBarActions } from '../../components/shell/TopBar'
import { Skeleton, SkeletonRows } from '../../components/ui/Skeleton'
import { Tabs } from '../../components/ui/Tabs'
import { type Sample, readSample, writeSample } from '../../lib/sample'
import { HubContext, type HubState } from './context'
import { HUB_TABS, type HubTabId, railFindings, resolveTab, tabFindings } from './tabs'
import AskTab from './AskTab'
import BuildUpTab from './BuildUpTab'
import ChancesTab from './ChancesTab'
import MatchesTab from './MatchesTab'
import OverviewTab from './OverviewTab'
import PlayersTab from './PlayersTab'
import PressingTab from './PressingTab'
import ReportTab from './ReportTab'
import SetPiecesTab from './SetPiecesTab'

const PANELS: Record<HubTabId, () => React.JSX.Element> = {
  overview: OverviewTab,
  pressing: PressingTab,
  'build-up': BuildUpTab,
  chances: ChancesTab,
  'set-pieces': SetPiecesTab,
  players: PlayersTab,
  matches: MatchesTab,
  report: ReportTab,
  ask: AskTab,
}

/** `/c/:cid/:sid/team/:teamId/:tab?`: the Opponent Hub. Everything it shows is in the URL. */
export default function Hub() {
  const params = useParams()
  const cid = Number(params.cid)
  const sid = Number(params.sid)
  const teamId = Number(params.teamId)
  const tab = resolveTab(params.tab)
  const navigate = useNavigate()
  const [search, setSearch] = useSearchParams()
  const sample = useMemo(() => readSample(search), [search])
  const findingId = search.get('f')

  const competitions = useCompetitions()
  const table = useCompetitionTable(cid, sid)
  const profile = useProfile(teamId, cid, sid, sample)
  const findings = useFindings(teamId, cid, sid, sample)
  const competition = competitions.data?.find((c) => c.competition_id === cid && c.season_id === sid)
  const totalMatches = table.data?.teams.find((t) => t.team_id === teamId)?.matches

  const base = `/c/${cid}/${sid}/team/${teamId}`

  // Functional updates: two controls changing different keys in one tick must not overwrite each other.
  const setSample = useCallback(
    (next: Sample) => setSearch((current) => writeSample(current, next)),
    [setSearch],
  )
  const selectFinding = useCallback(
    (finding: Finding) => {
      const next = new URLSearchParams(search)
      next.set('f', finding.id)
      navigate(`${base}/${resolveTab(finding.evidence.tab)}?${next.toString()}`)
    },
    [base, navigate, search],
  )

  // A finding that is no longer in the list (the sample changed) is dropped from the URL silently.
  const list = findings.data
  const selected = (findingId && list?.find((f) => f.id === findingId)) || null
  useEffect(() => {
    if (findingId && list && !list.some((f) => f.id === findingId)) {
      setSearch(
        (current) => {
          const next = new URLSearchParams(current)
          next.delete('f')
          return next
        },
        { replace: true },
      )
    }
  }, [findingId, list, setSearch])

  const changeTab = (id: HubTabId) => {
    const query = search.toString()
    navigate(`${base}${id === 'overview' ? '' : `/${id}`}${query ? `?${query}` : ''}`)
  }

  const controls = (
    <TopBarActions>
      <SampleControl
        sample={sample}
        totalMatches={totalMatches}
        international={competition?.international === true}
        onChange={setSample}
      />
    </TopBarActions>
  )

  const error = profile.error ?? findings.error
  if (error) {
    return (
      <>
        <QueryError
          error={error}
          onRetry={() => {
            void profile.refetch()
            void findings.refetch()
          }}
          back={{ to: `/c/${cid}/${sid}`, label: 'Back to the competition table' }}
        />
      </>
    )
  }

  if (!profile.data || !list) {
    return (
      <>
        {controls}
        <div role="status" aria-label="Loading" className="border-b border-line px-4 py-3">
          <Skeleton className="h-8 w-48" />
          <Skeleton className="mt-2 h-4 w-72" />
        </div>
        <div className="h-9 border-b border-line" />
        <SkeletonRows count={10} />
      </>
    )
  }

  const state: HubState = {
    cid,
    sid,
    teamId,
    sample,
    competition,
    profile: profile.data,
    findings: list,
    selected,
    selectFinding,
  }
  const Panel = PANELS[tab]
  // Overview lists every finding itself and Report is a page to print: neither needs the rail.
  const showRail = tab !== 'overview' && tab !== 'report'
  const rail = railFindings(tab, list)
  const ownCount = tabFindings(tab, list).length

  return (
    <HubContext.Provider value={state}>
      {controls}
      <HubHeader profile={profile.data} />
      {!profile.data.baseline.valid && <BaselineNotice reason={profile.data.baseline.reason} />}
      <div className="print:hidden">
        <Tabs items={HUB_TABS.map(({ id, label }) => ({ id, label }))} value={tab} onChange={changeTab} label="Opponent sections" />
      </div>
      <div className={showRail ? 'desk:grid desk:grid-cols-[minmax(0,1fr)_22rem]' : undefined}>
        <div role="tabpanel" aria-label={HUB_TABS.find((t) => t.id === tab)?.label} className="min-w-0">
          <Panel />
        </div>
        {showRail && (
          <aside className="border-t border-line desk:sticky desk:top-0 desk:max-h-[calc(100dvh-3rem)] desk:self-start desk:overflow-y-auto desk:border-t-0 desk:border-l print:hidden">
            <FindingsRail
              findings={rail}
              others={ownCount > 0}
              matches={profile.data.sample.matches}
              selectedId={selected?.id ?? null}
              onSelect={selectFinding}
            />
          </aside>
        )}
      </div>
    </HubContext.Provider>
  )
}
