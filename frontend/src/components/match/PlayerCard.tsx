import type { MatchPlayer } from '../../api/types'
import { cx } from '../../lib/cx'
import { EN_DASH, formatMetric, positionAbbr } from '../../lib/format'
import { minutesText, tacklesInterceptions } from '../../lib/matchTabs'
import type { Shot } from '../../lib/types'
import { Pitch } from '../pitch/Pitch'
import { ShotLayer } from '../pitch/ShotLayer'
import { ShotLegend } from '../pitch/ShotLegend'

type Line = { label: string; value: string }
type Group = { title: string; lines: Line[] }

const n = (v: number) => String(v)

function groups(p: MatchPlayer): Group[] {
  return [
    {
      title: 'Shooting',
      lines: [
        { label: 'Goals', value: n(p.goals) },
        { label: 'Shots', value: n(p.shots) },
        { label: 'On target', value: n(p.shots_on_target) },
        { label: 'xG', value: formatMetric(p.xg, 2) },
        ...(p.npxg !== p.xg ? [{ label: 'Non-penalty xG', value: formatMetric(p.npxg, 2) }] : []),
      ],
    },
    {
      title: 'Creating',
      lines: [
        { label: 'Assists', value: n(p.assists) },
        { label: 'Key passes', value: n(p.key_passes) },
        { label: 'xA', value: formatMetric(p.xa, 2) },
        { label: 'Progressive passes', value: n(p.progressive_passes) },
      ],
    },
    {
      title: 'On the ball',
      lines: [
        { label: 'Passes', value: `${p.passes_completed}/${p.passes}` },
        { label: 'Pass accuracy', value: p.pass_accuracy == null ? EN_DASH : `${formatMetric(p.pass_accuracy, 1)}%` },
        { label: 'Progressive carries', value: n(p.progressive_carries) },
        { label: 'Dribbles completed', value: n(p.dribbles_completed) },
      ],
    },
    {
      title: 'Defending',
      lines: [
        { label: 'Pressures', value: n(p.pressures) },
        { label: 'Tackles', value: n(p.tackles) },
        { label: 'Interceptions', value: n(p.interceptions) },
        { label: 'Tackles + interceptions', value: n(tacklesInterceptions(p)) },
        { label: 'Regains', value: n(p.regains) },
      ],
    },
  ]
}

type PlayerCardProps = {
  player: MatchPlayer
  /** The player's shots in the match, in their team's frame. The map is left out when there are none. */
  shots: Shot[]
}

/** One player's match on `panel`, with no border: the numbers by phase of play and their shots. */
export function PlayerCard({ player, shots }: PlayerCardProps) {
  const drawn = shots.filter((s) => s.sub_type !== 'Penalty')
  return (
    <div className="bg-panel px-3 py-3 whitespace-normal">
      <p className="mb-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="display text-xl text-ink">{player.display_name}</span>
        <span className="text-sm text-ink-2">
          {player.jersey_number != null && <span className="num">#{player.jersey_number} · </span>}
          {player.position ? positionAbbr(player.position) : EN_DASH} · <span className="num">{minutesText(player)}</span>
        </span>
      </p>
      <div className={cx('grid gap-x-6 gap-y-4', drawn.length > 0 && 'desk:grid-cols-[minmax(0,1fr)_14rem]')}>
        <div className={cx('grid grid-cols-2 gap-x-4 gap-y-3 desk:gap-x-6', drawn.length === 0 && 'desk:grid-cols-4')}>
          {groups(player).map((group) => (
            <section key={group.title} aria-label={group.title} className="min-w-0">
              <h3 className="border-b border-line pb-1 text-xs font-semibold text-ink-2">{group.title}</h3>
              <dl>
                {group.lines.map((line) => (
                  <div key={line.label} className="flex h-7 items-center justify-between gap-3 border-b border-line">
                    <dt className="truncate text-sm text-ink-2">{line.label}</dt>
                    <dd className="num text-ink">{line.value}</dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}
        </div>
        {drawn.length > 0 && (
          <figure className="m-0 max-w-56 min-w-0 desk:max-w-none">
            <figcaption className="mb-1 text-xs font-semibold text-ink-2">Shots</figcaption>
            <Pitch half="attacking" aria-label={`${player.display_name}'s shots: ${drawn.length}, worth ${drawn.reduce((s, x) => s + (x.xg ?? 0), 0).toFixed(2)} xG.`}>
              <ShotLayer shots={drawn} colorBy="outcome" />
            </Pitch>
            <div className="mt-1">
              <ShotLegend />
            </div>
          </figure>
        )}
      </div>
    </div>
  )
}
