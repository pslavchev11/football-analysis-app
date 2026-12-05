import { ArrowsClockwise, Export } from '@phosphor-icons/react'
import { type ReactNode, useState } from 'react'
import { CitationChips } from '../components/llm/CitationChips'
import { LineFeedback } from '../components/llm/LineFeedback'
import { ModelStatus } from '../components/llm/ModelStatus'
import { PlaybookNote } from '../components/llm/PlaybookNote'
import { FixtureList } from '../components/live/FixtureList'
import { HalftimeInsight } from '../components/live/HalftimeInsight'
import { IncidentTimeline } from '../components/live/IncidentTimeline'
import { MatchStatus } from '../components/live/MatchStatus'
import { ProviderStrip } from '../components/live/ProviderStrip'
import { HeatGridLayer } from '../components/pitch/HeatGridLayer'
import { NetworkLayer } from '../components/pitch/NetworkLayer'
import { Pitch } from '../components/pitch/Pitch'
import { ShotLayer } from '../components/pitch/ShotLayer'
import { ShotLegend } from '../components/pitch/ShotLegend'
import { ThirdsLayer } from '../components/pitch/ThirdsLayer'
import { PlayerCard } from '../components/match/PlayerCard'
import { ZoneLayer } from '../components/pitch/ZoneLayer'
import { PageHeader } from '../components/shell/PageHeader'
import { AttributeCell } from '../components/ui/AttributeCell'
import { Button } from '../components/ui/Button'
import { ComparisonTable } from '../components/ui/ComparisonTable'
import { type Column, DataTable } from '../components/ui/DataTable'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { Field, Select, TextInput } from '../components/ui/Field'
import { FindingRow } from '../components/ui/FindingRow'
import { LiveDot } from '../components/ui/LiveDot'
import { MetricRow } from '../components/ui/MetricRow'
import { SectionHeading } from '../components/ui/SectionHeading'
import { Segmented } from '../components/ui/Segmented'
import { SkeletonRows } from '../components/ui/Skeleton'
import { Stat, StatRow } from '../components/ui/Stat'
import { Tabs } from '../components/ui/Tabs'
import { Tag } from '../components/ui/Tag'
import { TeamBadge } from '../components/ui/TeamBadge'
import {
  ENGLAND,
  ENGLAND_INSIGHT,
  ENTRIES,
  FINAL,
  FINAL_BOX_SCORE,
  FINAL_COMPARISON,
  FINAL_PLAYERS,
  FINAL_THIRDS,
  FINDINGS,
  GEORGIA,
  GEORGIA_LAST_2_FINDING,
  GEORGIA_METRICS,
  INSIGHT_TOO_EARLY,
  LIVE_FINAL,
  LLM_DOWN,
  LLM_LOADING,
  LLM_READY,
  PLAYBOOK_P08,
  LIVE_FIXTURES,
  LIVE_PROVIDERS,
  NETWORK,
  PLAYERS,
  PRESSURE_GRID,
  SHOTS,
  SPAIN,
  SPAIN_METRICS,
  SPAIN_METRICS_NO_BASELINE,
  SPAIN_SAMPLE,
  TEAM_ROWS,
  type TeamRow,
} from '../fixtures/kit'
import { formatFormation, formatMetric, positionAbbr } from '../lib/format'
import { tacklesInterceptions, thirdsSummary } from '../lib/matchTabs'
import { rankPhrase } from '../lib/metric'
import type { MatchPlayer } from '../api/types'
import { ATTRIBUTE_KEYS, ATTRIBUTE_LABELS, ATTRIBUTE_SHORT, type Finding } from '../lib/types'

type KitPlayer = (typeof PLAYERS)[number]

const MATCH_PLAYER_COLUMNS: Column<MatchPlayer>[] = [
  { id: 'name', header: 'Player', accessor: (p) => p.display_name, width: '12rem' },
  { id: 'mins', header: 'Min', headerTitle: 'Minutes played', accessor: (p) => Math.floor(p.mins), numeric: true, width: '4rem' },
  { id: 'xa', header: 'xA', headerTitle: 'Expected assists', accessor: (p) => p.xa, cell: (p) => formatMetric(p.xa, 2), numeric: true, width: '4.5rem' },
  { id: 'prgp', header: 'PrgP', headerTitle: 'Progressive passes', accessor: (p) => p.progressive_passes, numeric: true, width: '4.5rem' },
  { id: 'prs', header: 'Prs', headerTitle: 'Pressures', accessor: (p) => p.pressures, numeric: true, width: '4rem' },
  { id: 'tklint', header: 'Tkl+Int', headerTitle: 'Tackles plus interceptions', accessor: tacklesInterceptions, numeric: true },
]

const TEAM_COLUMNS: Column<TeamRow>[] = [
  {
    id: 'team',
    header: 'Team',
    accessor: (r) => r.name,
    sortable: true,
    cell: (r) => (
      <span className="flex items-center gap-2">
        <TeamBadge teamId={r.team_id} name={r.name} size={20} />
        {r.name}
      </span>
    ),
  },
  { id: 'matches', header: 'Matches', accessor: (r) => r.matches, numeric: true, sortable: true, width: '6.5rem' },
  { id: 'ppda', header: 'PPDA', accessor: (r) => r.ppda, numeric: true, sortable: true, width: '6rem', cell: (r) => formatMetric(r.ppda, 2) },
  { id: 'npxg', header: 'npxG / 90', accessor: (r) => r.npxg_p90, numeric: true, sortable: true, width: '7.5rem', cell: (r) => formatMetric(r.npxg_p90, 2) },
  { id: 'npxga', header: 'npxGA / 90', accessor: (r) => r.npxga_p90, numeric: true, sortable: true, width: '8rem', cell: (r) => formatMetric(r.npxga_p90, 2) },
  { id: 'tilt', header: 'Field tilt %', accessor: (r) => r.field_tilt, numeric: true, sortable: true, width: '8rem', cell: (r) => formatMetric(r.field_tilt, 1) },
  { id: 'goals', header: 'Goals', accessor: (r) => r.goals, numeric: true, sortable: true, width: '5.5rem' },
  { id: 'conceded', header: 'Conceded', accessor: (r) => r.goals_against, numeric: true, sortable: true, width: '7rem' },
]

const PLAYER_COLUMNS: Column<KitPlayer>[] = [
  { id: 'player', header: 'Player', accessor: (p) => p.display_name, sortable: true },
  { id: 'team', header: 'Team', accessor: (p) => p.team, sortable: true, width: '8rem' },
  { id: 'pos', header: 'Pos', accessor: (p) => positionAbbr(p.position), sortable: true, width: '4.5rem' },
  { id: 'mins', header: 'Mins', accessor: (p) => p.mins, numeric: true, sortable: true, width: '5rem' },
  { id: 'xa', header: 'xA', accessor: (p) => p.totals.xa, numeric: true, sortable: true, width: '5rem', cell: (p) => formatMetric(p.totals.xa, 2) },
  ...ATTRIBUTE_KEYS.map(
    (key): Column<KitPlayer> => ({
      id: key,
      header: ATTRIBUTE_SHORT[key],
      headerTitle: ATTRIBUTE_LABELS[key],
      accessor: (p) => p.attributes?.[key] ?? null,
      numeric: true,
      sortable: true,
      width: '4.5rem',
      cell: (p) => <AttributeCell value={p.attributes?.[key]} />,
    }),
  ),
]

type TabId = 'overview' | 'pressing' | 'chances' | 'players'
type Sample = 'all' | 'last5' | 'last3'

function Section({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <section className="border-b border-line px-4 py-5">
      <div className="mb-3 flex flex-wrap items-baseline gap-x-3">
        <h2 className="text-lg font-semibold">{title}</h2>
        {note && <p className="max-w-sm text-sm text-pretty text-ink-3">{note}</p>}
      </div>
      {children}
    </section>
  )
}

function Example({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      {children}
      <p className="mt-2 max-w-sm text-sm text-pretty">
        <span className="font-semibold">{title}</span>
        {note && <span className="text-ink-3"> {note}</span>}
      </p>
    </div>
  )
}

export default function Kit() {
  const [tab, setTab] = useState<TabId>('overview')
  const [sample, setSample] = useState<Sample>('all')
  const [selected, setSelected] = useState<Finding | null>(null)
  const [openedTeam, setOpenedTeam] = useState<string | null>(null)
  const [openedPlayer, setOpenedPlayer] = useState<number | null>(6655)
  const [retries, setRetries] = useState(0)
  const [noteOpen, setNoteOpen] = useState(true)
  const [rating, setRating] = useState<1 | -1 | null>(null)
  const [stage, setStage] = useState('final')
  const [minute, setMinute] = useState('60')

  const metric = (key: string) => SPAIN_METRICS.find((m) => m.key === key)!
  const npxg = metric('npxg_p90')
  const ppda = metric('ppda')
  const scoreline = `${FINAL.home.name} ${FINAL.home.score}-${FINAL.away.score} ${FINAL.away.name}`

  return (
    <>
      <PageHeader
        title="Kit"
        meta="Every primitive, on real Euro 2024 values. Screens are assembled from these and nothing else."
        actions={
          <>
            <Button size="sm">
              <Export size={14} aria-hidden />
              Export
            </Button>
            <Button size="sm" variant="primary">
              Build report
            </Button>
          </>
        }
      />

      <Section title="Stat" note="Headline numbers in a row, split by rules. Spain, 7 matches.">
        <StatRow>
          <Stat value={SPAIN_SAMPLE.matches} label="Matches" sub={`${SPAIN_SAMPLE.minutes} minutes`} />
          <Stat value={SPAIN_SAMPLE.goals} label="Goals" />
          <Stat value={SPAIN_SAMPLE.goals_against} label="Conceded" />
          <Stat value={formatMetric(npxg.value, npxg.decimals)} label="Non-penalty xG per 90" sub={rankPhrase(npxg) ?? undefined} />
          <Stat value={formatMetric(ppda.value, ppda.decimals)} label="PPDA" sub={rankPhrase(ppda) ?? undefined} />
          <Stat value={formatFormation(4231)} label="Usual shape" sub="5 of 7 starts" />
        </StatRow>
      </Section>

      <Section title="Comparison table" note="Two sides of one metric as shares of a track: which number is larger, not which is better. Spain v England, the final: per-90 rates, then the box score.">
        <div className="grid max-w-5xl gap-x-8 gap-y-6 desk:grid-cols-2">
          <ComparisonTable
            title="Rates and style"
            leftName={SPAIN.name}
            rightName={ENGLAND.name}
            rows={FINAL_COMPARISON.map((m) => ({ key: m.key, label: m.label, unit: m.unit, decimals: m.decimals, left: m.home, right: m.away }))}
          />
          <ComparisonTable title="Match stats" leftName={SPAIN.name} rightName={ENGLAND.name} rows={FINAL_BOX_SCORE} />
        </div>
      </Section>

      <Section title="Controls" note="Tabs and the segmented control move with the arrow keys. With showLabel the segmented control writes its name beside it. A section heading is the small uppercase line over a panel.">
        <div className="flex flex-col gap-5">
          <div className="max-w-sm">
            <SectionHeading>Match stats</SectionHeading>
          </div>
          <div>
            <Tabs
              label="Opponent sections"
              value={tab}
              onChange={setTab}
              items={[
                { id: 'overview', label: 'Overview' },
                { id: 'pressing', label: 'Pressing' },
                { id: 'chances', label: 'Chances' },
                { id: 'players', label: 'Players' },
              ]}
            />
            <p role="tabpanel" aria-label={tab} className="px-3 pt-3 text-sm text-ink-2">
              Panel for the {tab} tab.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-x-8 gap-y-4">
            <Segmented
              showLabel
              label="Sample"
              value={sample}
              onChange={setSample}
              options={[
                { value: 'all', label: 'All' },
                { value: 'last5', label: 'Last 5' },
                { value: 'last3', label: 'Last 3' },
              ]}
            />
            <div className="flex items-center gap-2">
              <Button variant="primary">Build report</Button>
              <Button>
                <ArrowsClockwise size={16} aria-hidden />
                Refresh data
              </Button>
              <Button variant="primary" size="sm">
                Compare
              </Button>
              <Button size="sm">Cancel</Button>
              <Button disabled>Unavailable</Button>
            </div>
            <div className="flex items-center gap-2">
              <Tag>Notable</Tag>
              <Tag tone="strong">Clear</Tag>
              <Tag tone="accent">Strength</Tag>
              <Tag tone="warn">Low confidence</Tag>
              <Tag tone="bad">Red card</Tag>
            </div>
            <div className="flex items-end gap-3">
              <Field label="Stage" className="w-40">
                <Select
                  value={stage}
                  onChange={setStage}
                  options={[
                    { value: 'group', label: 'Group Stage' },
                    { value: 'semi', label: 'Semi-finals' },
                    { value: 'final', label: 'Final' },
                  ]}
                />
              </Field>
              <Field label="Start at minute" className="w-28">
                <TextInput type="number" min={0} max={120} value={minute} onChange={setMinute} />
              </Field>
            </div>
            <div className="flex items-center gap-5">
              <LiveDot live label="Live" />
              <LiveDot live={false} label="HT" />
              <LiveDot live={false} label="FT" />
            </div>
          </div>
        </div>
      </Section>

      <Section title="Team badge" note="A monogram on a hue from the team id. The data has no crests.">
        <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
          <span className="flex items-center gap-3">
            <TeamBadge teamId={SPAIN.id} name={SPAIN.name} size={40} />
            <span className="display text-2xl">{SPAIN.name}</span>
          </span>
          <span className="flex items-center gap-2">
            <TeamBadge teamId={ENGLAND.id} name={ENGLAND.name} size={28} />
            {ENGLAND.name}
          </span>
          {TEAM_ROWS.filter((t) => t.team_id !== SPAIN.id && t.team_id !== ENGLAND.id).map((t) => (
            <span key={t.team_id} className="flex items-center gap-2">
              <TeamBadge teamId={t.team_id} name={t.name} size={20} />
              {t.name}
            </span>
          ))}
        </div>
      </Section>

      <Section
        title="Metric row"
        note="Value, place in the competition (tick is the mean), rank in words. From one standard deviation out: volt is unusually good, red unusually bad, bold has no good side."
      >
        <div className="grid gap-x-8 gap-y-6 desk:grid-cols-2">
          <Example title="With a baseline." note="Spain against the 24 teams.">
            <div className="border-t border-line">
              {SPAIN_METRICS.map((metric) => (
                <MetricRow key={metric.key} metric={metric} />
              ))}
            </div>
          </Example>
          <div className="flex min-w-0 flex-col gap-6">
            <Example title="Unusually bad." note={`${GEORGIA.name}, all four matches. A caret means the value is past the end of the track.`}>
              <div className="border-t border-line">
                {GEORGIA_METRICS.map((metric) => (
                  <MetricRow key={metric.key} metric={metric} />
                ))}
              </div>
            </Example>
            <Example title="Without a baseline." note="Single-club data has no league average, so the row is the value alone.">
              <div className="border-t border-line">
                {SPAIN_METRICS_NO_BASELINE.map((metric) => (
                  <MetricRow key={metric.key} metric={metric} />
                ))}
              </div>
            </Example>
          </div>
        </div>
      </Section>

      <Section title="Data table" note="Click a header to sort. Rows open on click or Enter. With showKey, every abbreviated header is spelled out under the table.">
        <DataTable
          caption="Six Euro 2024 teams by pressing"
          columns={TEAM_COLUMNS}
          rows={TEAM_ROWS}
          getRowId={(r) => r.team_id}
          initialSort={{ id: 'ppda', direction: 'asc' }}
          onRowClick={(r) => setOpenedTeam(r.name)}
          showKey
        />
        <p aria-live="polite" className="mt-2 text-sm text-ink-3">
          {openedTeam ? `Opened ${openedTeam}.` : 'No team opened yet.'}
        </p>
      </Section>

      <Section
        title="Attributes"
        note="Derived 1 to 20 percentiles by position, not scouting grades: Threat, Creativity, Progression, Pressing, Ball winning, Retention. 16 and over volt, then white, grey, dim. Under 180 minutes there is no rating, and it sorts last."
      >
        <DataTable
          caption="Top four players by expected assists, and one under 180 minutes"
          columns={PLAYER_COLUMNS}
          rows={PLAYERS}
          getRowId={(p) => p.player_id}
          initialSort={{ id: 'xa', direction: 'desc' }}
          stickyFirstColumn
        />
      </Section>

      <Section title="Expanding rows" note="A row with renderExpanded opens its detail under it on click or Enter, pinned to the left while the table scrolls. Two players in the final; Fabián Ruiz is open.">
        <DataTable
          caption="Two players in the final"
          columns={MATCH_PLAYER_COLUMNS}
          rows={FINAL_PLAYERS}
          getRowId={(p) => p.player_id}
          onRowClick={(p) => setOpenedPlayer((current) => (current === p.player_id ? null : p.player_id))}
          expandedRowId={openedPlayer}
          renderExpanded={(p) => <PlayerCard player={p} shots={SHOTS.filter((s) => s.player === p.display_name)} />}
          stickyFirstColumn
        />
      </Section>

      <Section title="Finding row" note="Kind and claim, what to do about it, the numbers behind it, how clear, how sure, stable ID. A row is a button when it leads to evidence.">
        <div className="border-t border-line">
          {FINDINGS.map((finding) => (
            <FindingRow key={finding.id} finding={finding} matches={SPAIN_SAMPLE.matches} onSelect={setSelected} />
          ))}
          <FindingRow finding={GEORGIA_LAST_2_FINDING} matches={2} onSelect={setSelected} />
        </div>
        <p className="mt-4 mb-1 text-sm text-ink-2">Compact, for the 22rem findings rail. The selected row is raised.</p>
        <div className="w-88 border-t border-line">
          {FINDINGS.slice(0, 2).map((finding) => (
            <FindingRow
              key={finding.id}
              finding={finding}
              matches={SPAIN_SAMPLE.matches}
              onSelect={setSelected}
              selected={selected?.id === finding.id}
              compact
            />
          ))}
        </div>
        <p aria-live="polite" className="mt-2 text-sm text-ink-3">
          {selected
            ? `${selected.id} is proved by the ${selected.evidence.chart.replace('_', ' ')} chart.`
            : `Rows are Spain's, except F04 (${ENGLAND.name}) and F11 (${GEORGIA.name}, last two matches only). Select one to see where its evidence lives.`}
        </p>
      </Section>

      <Section
        title="Model wording"
        note="Optional: a local language model rephrases the report. Finding chips are data and lead to the evidence; a playbook chip is general advice and opens the note. Nothing here glows or types itself out."
      >
        <div className="grid gap-x-8 gap-y-6 desk:grid-cols-2">
          <Example title="A report line." note="Spain's F07 as the report words it, with its finding and the playbook note tagged to it. The thumbs record whether the line is right.">
            <p className="text-base">
              {FINDINGS[1].implication}
              <CitationChips
                findingIds={[FINDINGS[1].id]}
                noteIds={[PLAYBOOK_P08.id]}
                titles={{ [FINDINGS[1].id]: FINDINGS[1].title }}
                onFinding={() => setSelected(FINDINGS[1])}
                openNote={noteOpen ? PLAYBOOK_P08.id : null}
                onNote={() => setNoteOpen((open) => !open)}
              />
              <LineFeedback rating={rating} onRate={setRating} onComment={() => {}} />
            </p>
            {noteOpen && <PlaybookNote note={PLAYBOOK_P08} />}
          </Example>
          <Example title="Model status." note="Loading is not off: the file is still being read and the model is about to be ready.">
            <div className="flex flex-col items-start gap-2">
              <ModelStatus status={LLM_READY} />
              <ModelStatus status={LLM_LOADING} />
              <ModelStatus status={LLM_DOWN} />
            </div>
          </Example>
        </div>
      </Section>

      <Section title="The pitch" note="One orientation rule everywhere: the team attacks toward the arrow, its left wing at the top (or on the left when upright).">
        <div className="grid gap-x-8 gap-y-8 desk:grid-cols-2">
          <Example title="Zones, horizontal." note="Spain's final-third entries by lane. The 46.5% left lane is at the top.">
            <Pitch aria-label="Spain final-third entries by lane: left 46.5%, centre 19.5%, right 34.0%">
              <ZoneLayer left={ENTRIES.left.pct} centre={ENTRIES.centre.pct} right={ENTRIES.right.pct} />
            </Pitch>
          </Example>
          <Example title="Zones, vertical." note="The same data upright. The left lane is on the left.">
            <div className="max-w-80">
              <Pitch orientation="vertical" aria-label="Spain final-third entries by lane, upright pitch">
                <ZoneLayer left={ENTRIES.left.pct} centre={ENTRIES.centre.pct} right={ENTRIES.right.pct} />
              </Pitch>
            </div>
          </Example>
          <Example title="Shots, attacking half." note={`${scoreline}, the final. Size is xG; the two filled marks are the goals.`}>
            <div className="max-w-80">
              <Pitch half="attacking" aria-label="Spain's 16 shots in the final against England">
                <ShotLayer shots={SHOTS} />
              </Pitch>
            </div>
          </Example>
          <Example title="Shots, comparison tone." note="The same shots as the other side's series, upright.">
            <div className="max-w-80">
              <Pitch half="attacking" orientation="vertical" aria-label="The same shots drawn in the comparison colour">
                <ShotLayer shots={SHOTS} tone="series-2" />
              </Pitch>
            </div>
          </Example>
          <Example title="Shots by outcome." note="The same shots, marked by what happened: volt goals, white saves, grey misses, dashed grey blocks.">
            <div className="max-w-80">
              <Pitch half="attacking" aria-label="Spain's shots in the final, marked by outcome">
                <ShotLayer shots={SHOTS} colorBy="outcome" />
              </Pitch>
              <div className="mt-2">
                <ShotLegend />
              </div>
            </div>
          </Example>
          <Example title="Thirds." note={`Spain's pressures in the final. ${thirdsSummary(FINAL_THIRDS.spain.pressures, 'pressures')} The busiest third is volt.`}>
            <div className="max-w-60">
              <Pitch orientation="vertical" aria-label="Spain pressures in the final by third">
                <ThirdsLayer thirds={FINAL_THIRDS.spain.pressures} />
              </Pitch>
            </div>
          </Example>
          <Example title="Heat grid." note="Spain's pressures per 90 on the 12 by 8 grid: most of the work is done in the opposition half.">
            <Pitch aria-label="Spain pressures per 90 by pitch zone">
              <HeatGridLayer {...PRESSURE_GRID} format={(v) => `${v.toFixed(2)} pressures per 90`} />
            </Pitch>
          </Example>
          <Example title="Pass network." note="Spain's 4-2-3-1 in the final, by position. Node size is passes made, line width passes between.">
            <Pitch aria-label="Spain pass network by position in the final">
              <NetworkLayer nodes={NETWORK.nodes} edges={NETWORK.edges} />
            </Pitch>
          </Example>
        </div>
      </Section>

      <Section title="Match centre" note="The final 77 minutes into a replay, and fixtures as OpenLigaDB served them. A replay, a delayed source and a stale one never pulse.">
        <div className="grid gap-x-8 gap-y-6 desk:grid-cols-2">
          <div className="min-w-0 border-t border-line">
            <ProviderStrip providers={LIVE_PROVIDERS} />
            <FixtureList matches={LIVE_FIXTURES} />
            <div className="flex flex-wrap items-center gap-5 px-4 py-3">
              <MatchStatus match={LIVE_FINAL} />
              <MatchStatus match={{ ...LIVE_FINAL, provider: 'openligadb' }} />
              <MatchStatus match={{ ...LIVE_FINAL, delayed: true }} />
              <MatchStatus match={{ ...LIVE_FINAL, status: 'HT', minute_label: null }} />
              <MatchStatus match={{ ...LIVE_FINAL, status: 'FT', minute_label: null }} />
            </div>
          </div>
          <div className="min-w-0 border-t border-line">
            <IncidentTimeline incidents={LIVE_FINAL.incidents} home={LIVE_FINAL.home.name} away={LIVE_FINAL.away.name} available />
            <div className="grid gap-x-6 desk:grid-cols-2">
              <HalftimeInsight team={ENGLAND.name} data={ENGLAND_INSIGHT} />
              <HalftimeInsight team={GEORGIA.name} data={INSIGHT_TOO_EARLY} />
            </div>
          </div>
        </div>
      </Section>

      <Section title="States" note="Loading keeps the row height; empty says why and offers one way out; errors can be retried.">
        <div className="grid gap-x-8 gap-y-6 desk:grid-cols-3">
          <Example title="Loading.">
            <div className="border-t border-line">
              <SkeletonRows count={3} />
            </div>
          </Example>
          <Example title="Empty.">
            <div className="border-y border-line">
              <EmptyState message="No matches in this sample." action={<Button size="sm">Show all matches</Button>} />
            </div>
          </Example>
          <Example title="Error." note={retries > 0 ? `Retried ${retries} time${retries === 1 ? '' : 's'}.` : undefined}>
            <div className="border-y border-line">
              <ErrorState message="Could not reach the API on port 8000." onRetry={() => setRetries((n) => n + 1)} />
            </div>
          </Example>
        </div>
      </Section>
    </>
  )
}
