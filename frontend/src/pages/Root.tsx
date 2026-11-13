import { Broadcast, Palette, UsersThree } from '@phosphor-icons/react'
import { Outlet, useMatches } from 'react-router'
import { AppShell } from '../components/shell/AppShell'
import { type NavItem, NavRail } from '../components/shell/NavRail'
import { Breadcrumb, TopBar } from '../components/shell/TopBar'

/** A route names itself in the top bar through `handle: { crumb }`. */
export type CrumbHandle = { crumb: string }

const NAV: NavItem[] = [
  { to: '/', label: 'Opponents', icon: UsersThree },
  { to: '/live', label: 'Live', icon: Broadcast },
  // The kit is a development tool: neither the link nor the page ships in a production build.
  ...(import.meta.env.DEV ? [{ to: '/kit', label: 'Kit', icon: Palette }] : []),
]

/** The layout route: the shell around whichever page matches. */
export default function Root() {
  const crumbs = useMatches()
    .filter((match) => (match.handle as CrumbHandle | undefined)?.crumb)
    .map((match) => ({ label: (match.handle as CrumbHandle).crumb, to: match.pathname }))
  return (
    <AppShell rail={<NavRail items={NAV} />} topBar={<TopBar left={<Breadcrumb items={crumbs} />} />}>
      <Outlet />
    </AppShell>
  )
}
