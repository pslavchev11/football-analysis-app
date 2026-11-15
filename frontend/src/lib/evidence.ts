import type { Finding } from './types'

/** True when `finding` points at a figure: same chart, and its params agree with the figure's. */
export function figureMatches(
  finding: Finding | null | undefined,
  chartName: string,
  chartParams: Record<string, string | number | boolean> = {},
): boolean {
  if (!finding || finding.evidence.chart !== chartName) return false
  return Object.entries(finding.evidence.params).every(([key, value]) => (chartParams[key] ?? false) === value)
}
