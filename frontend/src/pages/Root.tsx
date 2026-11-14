import { Broadcast, Palette, UsersThree } from '@phosphor-icons/react'
import { type ComponentType, useState } from 'react'
import { Outlet, type Params, useMatches } from 'react-router'
import { AppShell } from '../components/shell/AppShell'
import { type NavItem, NavRail } from '../components/shell/NavRail'
import { Breadcrumb, TopBar } from '../components/shell/TopBar'
import { TopBarSlotContext } from '../components/shell/topBarSlot'

/**
 * A route names itself in the top bar through `handle: { crumb }`: a fixed label, or a component
 * that reads the route params (and the query cache) to name a team or a match.
 */
export type CrumbHandle = { crumb: string | ComponentType<{ params: Params }> }

const NAV: NavItem[] = [
  { to: '/', label: 'Opponents', icon: UsersThree, sections: ['/c/', '/match/'] },
  { to: '/live', label: 'Live', icon: Broadcast },
  // The kit is a development tool: neither the link nor the page ships in a production build.
  ...(import.meta.env.DEV ? [{ to: '/kit', label: 'Kit', icon: Palette }] : []),
]

/** The layout route: the shell around whichever page matches. */
export default function Root() {
  const [slot, setSlot] = useState<HTMLElement | null>(null)
  const crumbs = useMatches()
    .filter((match) => (match.handle as CrumbHandle | undefined)?.crumb)
    .map((match) => {
      const Crumb = (match.handle as CrumbHandle).crumb
      return { label: typeof Crumb === 'string' ? Crumb : <Crumb params={match.params} />, to: match.pathname }
    })
  return (
    <TopBarSlotContext.Provider value={slot}>
      <AppShell
        rail={<NavRail items={NAV} />}
        topBar={
          <TopBar left={<Breadcrumb items={crumbs} />}>
            <div ref={setSlot} className="flex items-center gap-3 print:hidden" />
          </TopBar>
        }
      >
        <Outlet />
      </AppShell>
    </TopBarSlotContext.Provider>
  )
}
