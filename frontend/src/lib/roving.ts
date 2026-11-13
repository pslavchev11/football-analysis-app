import type { KeyboardEvent } from 'react'

/**
 * Arrow-key movement inside a tablist or radiogroup. Returns the index to move to, or null when
 * the key is not a movement key. Wraps at both ends; Home and End jump.
 */
export function rovingTarget(event: KeyboardEvent, index: number, count: number): number | null {
  switch (event.key) {
    case 'ArrowRight':
    case 'ArrowDown':
      return (index + 1) % count
    case 'ArrowLeft':
    case 'ArrowUp':
      return (index - 1 + count) % count
    case 'Home':
      return 0
    case 'End':
      return count - 1
    default:
      return null
  }
}

/** Moves focus to the `index`-th element with `role` inside `container`. */
export function focusByRole(container: HTMLElement | null, role: string, index: number): void {
  container?.querySelectorAll<HTMLElement>(`[role="${role}"]`)[index]?.focus()
}
