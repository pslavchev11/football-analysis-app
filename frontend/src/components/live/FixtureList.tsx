import { Link } from 'react-router'
import type { LiveMatch } from '../../api/live'
import { groupFixtures, scoreText } from '../../lib/live'
import { formatLocalTime } from '../../lib/time'
import { Tag } from '../ui/Tag'
import { MatchStatus } from './MatchStatus'

const ROW = 'grid grid-cols-[3.5rem_minmax(0,1fr)_auto_minmax(0,1fr)_minmax(7rem,auto)] items-center gap-x-3 px-4'

function Fixture({ match }: { match: LiveMatch }) {
  const replay = match.provider === 'replay'
  return (
    <li>
      <Link
        to={`/live/${match.provider}/${encodeURIComponent(match.match_id)}`}
        className={`${ROW} min-h-9 border-b border-line py-1 transition-colors duration-150 ease-out hover:bg-raised`}
      >
        <span className="num text-ink-2">{replay ? 'Replay' : formatLocalTime(match.kickoff_utc)}</span>
        <span title={match.home.name} className="truncate text-right">
          {match.home.name}
        </span>
        <span className="num min-w-12 text-center font-semibold">{scoreText(match)}</span>
        <span title={match.away.name} className="truncate">
          {match.away.name}
        </span>
        <span className="flex flex-wrap items-center justify-end gap-2">
          {match.delayed && <Tag tone="warn">Delayed</Tag>}
          {match.stale && <Tag tone="warn">Not updating</Tag>}
          <MatchStatus match={match} />
        </span>
      </Link>
    </li>
  )
}

/** The day's fixtures grouped by competition. Kick-off times are on the user's own clock. */
export function FixtureList({ matches }: { matches: LiveMatch[] }) {
  return (
    <div>
      {groupFixtures(matches).map((group) => (
        <section key={group.title} aria-label={group.title}>
          <h2 className="border-b border-line bg-panel px-4 py-1.5 text-sm font-semibold text-ink-2">{group.title}</h2>
          <ul>
            {group.matches.map((match) => (
              <Fixture key={`${match.provider}:${match.match_id}`} match={match} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
