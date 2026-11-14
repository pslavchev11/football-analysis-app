import type { Competition } from '../api/types'

/** "UEFA Euro 2024": the name and season as the API gives them. */
export function competitionTitle(c: Pick<Competition, 'competition_name' | 'season_name'>): string {
  return `${c.competition_name} ${c.season_name}`
}

/** The most recent full-coverage competition (one with a real average), else the first listed. */
export function defaultCompetition(list: Competition[]): Competition | undefined {
  const full = list.filter((c) => c.coverage === 'full')
  const newest = [...full].sort((a, b) => b.season_name.localeCompare(a.season_name))[0]
  return newest ?? list[0]
}
