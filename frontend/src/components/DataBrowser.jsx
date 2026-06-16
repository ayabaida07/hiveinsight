import React, { useState } from 'react'
import { getTableDetail } from '../api'

export default function DataBrowser({ tables }) {
  const [active, setActive] = useState(null)
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  async function open(name) {
    setActive(name)
    setLoading(true)
    setError(null)
    setDetail(null)
    try {
      setDetail(await getTableDetail(name))
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const fmt = (n) => (n == null ? '—' : Number(n).toLocaleString('en-US'))

  return (
    <div className="module">
      <div className="module-head">
        <h2>Data Explorer</h2>
        <p>Row preview and per-column statistics, without writing a query.</p>
      </div>

      <div className="db-tablerow">
        {tables.map((t) => (
          <button key={t.name}
                  className={active === t.name ? 'db-chip active' : 'db-chip'}
                  onClick={() => open(t.name)}>
            {t.name}<span>{t.columns.length} col.</span>
          </button>
        ))}
      </div>

      {!active && (
        <div className="card placeholder"><div className="big">Choose a table</div>
          Click a table above to explore its contents.</div>
      )}

      {loading && <div className="card placeholder">Loading table…</div>}
      {error && <div className="errbox"><b>Error.</b><br /><code>{error}</code></div>}

      {detail && !loading && (
        <>
          <div className="metrics reveal d1" style={{ marginBottom: 22 }}>
            <div className="metric"><div className="k">Rows</div><div className="v">{fmt(detail.row_count)}</div></div>
            <div className="metric"><div className="k">Columns</div><div className="v">{detail.columns.length}</div></div>
            <div className="metric"><div className="k">Preview</div><div className="v">{detail.preview.length}<small>rows</small></div></div>
            <div className="metric"><div className="k">Table</div><div className="v" style={{ fontSize: 20 }}>{detail.name}</div></div>
          </div>

          {Object.keys(detail.stats).length > 0 && (
            <div className="card card-pad reveal d2" style={{ marginBottom: 22 }}>
              <p className="section-label">Per-column statistics</p>
              <p className="section-note">Distinct values, null values, min / max</p>
              <div className="stat-grid">
                {detail.columns.map((c) => {
                  const s = detail.stats[c.name] || {}
                  return (
                    <div className="stat-card" key={c.name}>
                      <div className="stat-name">{c.name}<span>{c.type}</span></div>
                      <div className="stat-rows">
                        <div><span>Distinct</span><b>{fmt(s.distinct)}</b></div>
                        <div><span>Nulls</span><b>{fmt(s.nulls)}</b></div>
                        <div><span>Min</span><b title={s.min}>{s.min ?? '—'}</b></div>
                        <div><span>Max</span><b title={s.max}>{s.max ?? '—'}</b></div>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}

          <div className="card card-pad reveal d3">
            <p className="section-label">Row preview</p>
            <p className="section-note">First {detail.preview.length} rows</p>
            <div className="tablewrap">
              <table className="res">
                <thead><tr>{detail.preview_columns.map((c, i) => <th key={i}>{c}</th>)}</tr></thead>
                <tbody>
                  {detail.preview.map((r, i) => (
                    <tr key={i}>{r.map((cell, j) => <td key={j}>{cell === null ? '∅' : String(cell)}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
