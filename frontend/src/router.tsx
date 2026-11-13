import { type RouteObject, createBrowserRouter } from 'react-router'
import NotFound from './pages/NotFound'
import Placeholder from './pages/Placeholder'
import Root, { type CrumbHandle } from './pages/Root'

const crumb = (label: string): CrumbHandle => ({ crumb: label })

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
        index: true,
        handle: crumb('Opponents'),
        element: <Placeholder title="Opponents" message="The opponent hub is not built yet. It is the next plan." />,
      },
      {
        path: 'live',
        handle: crumb('Live'),
        element: <Placeholder title="Live" message="The live match centre is not built yet." />,
      },
      ...(import.meta.env.DEV ? [kitRoute] : []),
      { path: '*', handle: crumb('Not found'), element: <NotFound /> },
    ],
  },
])
