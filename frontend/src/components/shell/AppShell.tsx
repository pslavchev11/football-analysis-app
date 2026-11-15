import type { ReactNode } from 'react'

type AppShellProps = {
  rail: ReactNode
  topBar: ReactNode
  children: ReactNode
}

/**
 * The fixed frame: rail on the left, top bar above the content. Only the content scrolls.
 * Below the `desk` breakpoint the rail column narrows to icons; NavRail hides its labels to match.
 */
export function AppShell({ rail, topBar, children }: AppShellProps) {
  return (
    <div className="grid h-dvh grid-cols-[3.5rem_minmax(0,1fr)] grid-rows-[3rem_minmax(0,1fr)] desk:grid-cols-[13rem_minmax(0,1fr)] print:block print:h-auto">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-10 focus:rounded-sm focus:bg-accent focus:px-3 focus:py-1 focus:text-accent-ink"
      >
        Skip to content
      </a>
      <div className="row-span-2 min-h-0 border-r border-line bg-panel print:hidden">{rail}</div>
      {topBar}
      <main id="content" tabIndex={-1} className="min-h-0 overflow-y-auto outline-none print:overflow-visible">
        {children}
      </main>
    </div>
  )
}
