import { type RouteObject, createBrowserRouter } from 'react-router'
import CompetitionTable from './pages/CompetitionTable'
import { CompetitionCrumb, LiveMatchCrumb, MatchCrumb, TeamCrumb } from './pages/crumbs'
import Home from './pages/Home'
import Hub from './pages/hub/Hub'
import LiveIndex from './pages/live/LiveIndex'
import LiveMatch from './pages/live/LiveMatch'
import Match from './pages/match/Match'
import NotFound from './pages/NotFound'
import Root, { type CrumbHandle } from './pages/Root'

const crumb = (label: CrumbHandle['crumb']): CrumbHandle => ({ crumb: label })

const kitRoute: RouteObject = {
  path: 'kit',
  handle: crumb('Kit'),
  lazy: async () => ({ Component: (await import('./pages/Kit')).default }),
}

export const router = createBrowserRouter([
  {
    element: <Root />,
    children: [
      {
        // Pathless: names the Opponents section in the breadcrumb, linking to "/".
        handle: crumb('Opponents'),
        children: [
          { index: true, element: <Home /> },
          {
            path: 'c/:cid/:sid',
            handle: crumb(CompetitionCrumb),
            children: [
              { index: true, element: <CompetitionTable /> },
              { path: 'team/:teamId/:tab?', handle: crumb(TeamCrumb), element: <Hub /> },
            ],
          },
          { path: 'match/:matchId/:tab?', handle: crumb(MatchCrumb), element: <Match /> },
        ],
      },
      {
        path: 'live',
        handle: crumb('Live'),
        children: [
          { index: true, element: <LiveIndex /> },
          { path: ':provider/:matchId', handle: crumb(LiveMatchCrumb), element: <LiveMatch /> },
        ],
      },
      ...(import.meta.env.DEV ? [kitRoute] : []),
      { path: '*', handle: crumb('Not found'), element: <NotFound /> },
    ],
  },
])
