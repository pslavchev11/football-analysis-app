import { createContext } from 'react'

/** The element pages render their top-bar controls into (see `TopBarActions`). */
export const TopBarSlotContext = createContext<HTMLElement | null>(null)
