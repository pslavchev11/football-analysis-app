import { positionAbbr } from '../../lib/format'
import { toSvg } from '../../lib/pitch'
import type { PassNetwork } from '../../lib/types'
import { LABEL_PX, usePitch } from './context'

type NetworkLayerProps = Pick<PassNetwork, 'nodes' | 'edges'>

/**
 * A pass network keyed by position. Node size is the passes made from that position, line width
 * the passes between two positions (both directions added together).
 */
export function NetworkLayer({ nodes, edges }: NetworkLayerProps) {
  const { orientation, unitsPerPx } = usePitch()
  const at = new Map(nodes.map((node) => [node.position, toSvg(node.x, node.y, orientation)]))

  const pairs = new Map<string, { a: string; b: string; count: number }>()
  for (const edge of edges) {
    const [a, b] = [edge.source, edge.target].sort()
    const key = `${a}|${b}`
    const pair = pairs.get(key)
    if (pair) pair.count += edge.count
    else pairs.set(key, { a, b, count: edge.count })
  }
  const links = [...pairs.values()].filter((link) => at.has(link.a) && at.has(link.b))
  const maxLink = Math.max(...links.map((link) => link.count), 1)
  const maxNode = Math.max(...nodes.map((node) => node.count), 1)
  const radius = (count: number) => 1 + 1.6 * Math.sqrt(count / maxNode)

  return (
    <g>
      <g className="stroke-ink-2">
        {links.map((link) => {
          const [x1, y1] = at.get(link.a)!
          const [x2, y2] = at.get(link.b)!
          return (
            <line
              key={`${link.a}|${link.b}`}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              strokeWidth={1 + 4 * (link.count / maxLink)}
              strokeOpacity={0.25 + 0.55 * (link.count / maxLink)}
              strokeLinecap="round"
              vectorEffect="non-scaling-stroke"
            >
              <title>{`${positionAbbr(link.a)} and ${positionAbbr(link.b)}: ${link.count} passes`}</title>
            </line>
          )
        })}
      </g>
      {nodes.map((node) => {
        const [x, y] = at.get(node.position)!
        const r = radius(node.count)
        return (
          <g key={node.position}>
            <circle cx={x} cy={y} r={r} strokeWidth={1} vectorEffect="non-scaling-stroke" className="fill-accent stroke-pitch">
              <title>{`${node.position}: ${node.count} passes`}</title>
            </circle>
            <text
              x={x}
              y={y + r + LABEL_PX.small * unitsPerPx}
              textAnchor="middle"
              fontSize={LABEL_PX.small * unitsPerPx}
              strokeWidth={3}
              paintOrder="stroke"
              vectorEffect="non-scaling-stroke"
              className="pointer-events-none fill-ink stroke-pitch font-semibold"
            >
              {positionAbbr(node.position)}
            </text>
          </g>
        )
      })}
    </g>
  )
}
