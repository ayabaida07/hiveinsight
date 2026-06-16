import React from 'react'

const W = 188
const HEAD = 30
const RH = 22

// Two known star schemas. The SSB dataset (fact = lineorder) is preferred;
// the small demo star (fact = sales) is the fallback before SSB is generated.
const SSB = {
  fact: 'lineorder',
  layout: {
    lineorder: { x: 356, y: 150 },
    customer: { x: 24, y: 20 },
    part: { x: 24, y: 250 },
    supplier: { x: 688, y: 20 },
    dwdate: { x: 688, y: 250 },
  },
  vbw: 900,
  relations: [
    { from: 'lineorder', fromCol: 'lo_custkey', to: 'customer', toCol: 'c_custkey' },
    { from: 'lineorder', fromCol: 'lo_partkey', to: 'part', toCol: 'p_partkey' },
    { from: 'lineorder', fromCol: 'lo_suppkey', to: 'supplier', toCol: 's_suppkey' },
    { from: 'lineorder', fromCol: 'lo_orderdate', to: 'dwdate', toCol: 'd_datekey' },
  ],
  note: (
    <>Star schema: the fact table <code>lineorder</code> references the four dimensions
      <code>customer</code>, <code>part</code>, <code>supplier</code> and <code>dwdate</code> by key.
      Every analytical query joins the dimensions <b>through</b> <code>lineorder</code>.</>
  ),
}

const DEMO = {
  fact: 'sales',
  layout: {
    sales: { x: 356, y: 40 },
    customers: { x: 24, y: 80 },
    products: { x: 688, y: 80 },
  },
  vbw: 900,
  relations: [
    { from: 'sales', fromCol: 'customer_id', to: 'customers', toCol: 'customer_id' },
    { from: 'sales', fromCol: 'product_id', to: 'products', toCol: 'product_id' },
  ],
  note: (
    <>Star schema: the fact table <code>sales</code> links the dimensions <code>customers</code> and
      <code>products</code>. Joining <code>customers</code> and <code>products</code> directly makes no
      sense (no common key) → it produces a <b>Cartesian product</b>.</>
  ),
}

const isKey = (name) => /(_id|key)$/i.test(name)

function rowY(b, colName) {
  const i = b.columns.findIndex((c) => c.name === colName)
  return i < 0 ? b.y + HEAD / 2 : b.y + HEAD + i * RH + RH / 2 + 4
}

export default function SchemaMap({ tables, ssb }) {
  const byName = Object.fromEntries(tables.map((t) => [t.name, t]))
  const building = ssb && ssb.building

  // Prefer the SSB star; fall back to the demo star.
  let spec = null
  if (byName.lineorder && byName.customer && byName.part && byName.supplier && byName.dwdate) {
    spec = SSB
  } else if (byName.sales && byName.customers && byName.products) {
    spec = DEMO
  }

  if (!spec) {
    return (
      <div className="module">
        <div className="module-head">
          <h2>Schema Map</h2>
          <p>Relationships between tables (star schema).</p>
        </div>
        <div className="card placeholder">
          <div className="big">{building ? 'Generating the SSB dataset…' : 'Schema unavailable'}</div>
          {building
            ? 'The Star Schema Benchmark tables are being created in Hive (1–2 minutes).'
            : 'The dataset is not loaded yet.'}
        </div>
      </div>
    )
  }

  const boxes = {}
  for (const [name, pos] of Object.entries(spec.layout)) {
    const t = byName[name]
    boxes[name] = { ...t, x: pos.x, y: pos.y, h: HEAD + t.columns.length * RH + 8 }
  }
  const vbH = Math.max(...Object.values(boxes).map((b) => b.y + b.h)) + 30
  const isSSB = spec.fact === 'lineorder'

  return (
    <div className="module">
      <div className="module-head">
        <h2>Schema Map</h2>
        <p>{isSSB
          ? <>Star Schema Benchmark — fact table <b>lineorder</b> with four dimensions.</>
          : <>Demo star schema — fact table <b>sales</b> with two dimensions.</>}</p>
      </div>

      <div className="card card-pad">
        <div className="erd-wrap">
          <svg viewBox={`0 0 ${spec.vbw} ${vbH}`} className="erd-svg" role="img"
               aria-label="Entity-relationship diagram of the star schema">
            {spec.relations.map((r, i) => {
              const a = boxes[r.from], b = boxes[r.to]
              if (!a || !b) return null
              const ay = rowY(a, r.fromCol)
              const by = rowY(b, r.toCol)
              const leftSide = b.x < a.x
              const ax = leftSide ? a.x : a.x + W
              const bx = leftSide ? b.x + W : b.x
              const mx = (ax + bx) / 2
              return (
                <g key={i}>
                  <path d={`M${ax},${ay} C${mx},${ay} ${mx},${by} ${bx},${by}`}
                        className="erd-edge" fill="none" />
                  <circle cx={ax} cy={ay} r="3.5" className="erd-key" />
                  <circle cx={bx} cy={by} r="3.5" className="erd-key" />
                </g>
              )
            })}

            {Object.values(boxes).map((b) => {
              const fact = b.name === spec.fact
              return (
                <g key={b.name}>
                  <rect x={b.x} y={b.y} width={W} height={b.h} rx="11"
                        className={fact ? 'erd-box fact' : 'erd-box'} />
                  <rect x={b.x} y={b.y} width={W} height={HEAD} rx="11"
                        className={fact ? 'erd-head fact' : 'erd-head'} />
                  <rect x={b.x} y={b.y + HEAD - 11} width={W} height={11}
                        className={fact ? 'erd-head fact' : 'erd-head'} />
                  <text x={b.x + 12} y={b.y + 20} className="erd-title">{b.name}</text>
                  <text x={b.x + W - 12} y={b.y + 20} textAnchor="end" className="erd-tag">
                    {fact ? 'FACTS' : 'DIMENSION'}
                  </text>
                  {b.columns.map((c, i) => (
                    <text key={c.name} x={b.x + 12} y={b.y + HEAD + i * RH + 15}
                          className={isKey(c.name) ? 'erd-col key' : 'erd-col'}>
                      {c.name}
                      <tspan className="erd-type" dx="6">{c.type}</tspan>
                    </text>
                  ))}
                </g>
              )
            })}
          </svg>
        </div>
        <p className="erd-note">{spec.note}</p>
      </div>
    </div>
  )
}
