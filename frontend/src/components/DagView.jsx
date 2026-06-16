import React from 'react'

// Node dimensions and spacing.
const NODE_W = 190
const NODE_H = 66
const GAP_X = 28
const GAP_Y = 58
const PAD = 12

function truncate(str, max) {
  return str.length > max ? str.slice(0, max - 1) + '…' : str
}

// Layered placement (longest-path layering on a DAG).
function computeLayout(nodes, edges) {
  const ids = nodes.map((n) => n.id)
  const indeg = {}
  const adj = {}
  ids.forEach((id) => { indeg[id] = 0; adj[id] = [] })
  edges.forEach((e) => {
    if (adj[e.from] && indeg[e.to] !== undefined) {
      adj[e.from].push(e.to)
      indeg[e.to]++
    }
  })

  const layer = {}
  ids.forEach((id) => { layer[id] = 0 })
  const indegCopy = { ...indeg }
  const queue = ids.filter((id) => indegCopy[id] === 0)
  while (queue.length) {
    const u = queue.shift()
    adj[u].forEach((v) => {
      layer[v] = Math.max(layer[v], layer[u] + 1)
      if (--indegCopy[v] === 0) queue.push(v)
    })
  }

  const layers = {}
  ids.forEach((id) => {
    if (!layers[layer[id]]) layers[layer[id]] = []
    layers[layer[id]].push(id)
  })

  const layerKeys = Object.keys(layers).map(Number).sort((a, b) => a - b)
  const maxPerLayer = Math.max(...layerKeys.map((k) => layers[k].length))
  const svgW = maxPerLayer * NODE_W + (maxPerLayer - 1) * GAP_X + PAD * 2
  const svgH = layerKeys.length * NODE_H + (layerKeys.length - 1) * GAP_Y + PAD * 2

  const pos = {}
  layerKeys.forEach((k, li) => {
    const row = layers[k]
    const total = row.length * NODE_W + (row.length - 1) * GAP_X
    const startX = (svgW - total) / 2
    row.forEach((id, i) => {
      pos[id] = {
        x: startX + i * (NODE_W + GAP_X),
        y: PAD + li * (NODE_H + GAP_Y),
      }
    })
  })

  return { pos, svgW, svgH }
}

export default function DagView({ dag }) {
  if (!dag || !dag.nodes || dag.nodes.length === 0) return null

  const { pos, svgW, svgH } = computeLayout(dag.nodes, dag.edges)
  const nodeById = Object.fromEntries(dag.nodes.map((n) => [n.id, n]))

  return (
    <div className="dag-wrap">
      <svg viewBox={`0 0 ${svgW} ${svgH}`} className="dag-svg" role="img"
           aria-label="Directed acyclic graph of execution stages">
        <defs>
          <marker id="dag-arrow" viewBox="0 0 10 10" refX="8" refY="5"
                  markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M2 1L8 5L2 9" fill="none" stroke="var(--primary-deep)"
                  strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
          </marker>
        </defs>

        {/* Edges (dependencies) */}
        {dag.edges.map((e, i) => {
          const a = pos[e.from]
          const b = pos[e.to]
          if (!a || !b) return null
          const sx = a.x + NODE_W / 2
          const sy = a.y + NODE_H
          const tx = b.x + NODE_W / 2
          const ty = b.y
          const my = (sy + ty) / 2
          return (
            <path key={i} d={`M${sx},${sy} C${sx},${my} ${tx},${my} ${tx},${ty - 6}`}
                  className="dag-edge" markerEnd="url(#dag-arrow)" fill="none" />
          )
        })}

        {/* Nodes (stages) */}
        {dag.nodes.map((n) => {
          const p = pos[n.id]
          if (!p) return null
          const opsLine = n.operators.length
            ? truncate(n.operators.join(' › '), 26)
            : '—'
          return (
            <g key={n.id} transform={`translate(${p.x},${p.y})`}
               className={`dag-node ${n.root ? 'root' : ''}`}>
              <rect width={NODE_W} height={NODE_H} rx="10" />
              <text className="dag-id" x="14" y="25">{n.id}</text>
              <text className="dag-type" x={NODE_W - 14} y="25" textAnchor="end">
                {n.type || ''}
              </text>
              <text className="dag-ops" x="14" y="47">{opsLine}</text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}
