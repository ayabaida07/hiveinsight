import React from 'react'

// Sidebar: lists available tables and their columns, and lets the user load
// the Star Schema Benchmark (SSB) dataset on demand for realistic testing.
export default function TableBrowser({ tables, ssb, onLoadSSB }) {
  const s = ssb || { building: false, ready: false, error: null }
  return (
    <div className="card card-pad">
      <p className="section-label">Tables</p>
      <p className="section-note">Schema loaded from the Hive metastore</p>
      {tables.length === 0 && (
        <p style={{ fontSize: 13, color: 'var(--muted)' }}>
          No tables yet. The demonstration data loads at startup.
        </p>
      )}
      {tables.map((t) => (
        <details className="tbl" key={t.name}>
          <summary>
            <span className="chev">▶</span>
            {t.name}
            <span className="count">{t.columns.length} col.</span>
          </summary>
          <div className="cols">
            {t.columns.map((c) => (
              <div className="col-row" key={c.name}>
                <span className="cname">{c.name}</span>
                <span className="ctype">{c.type}</span>
              </div>
            ))}
          </div>
        </details>
      ))}

      {onLoadSSB && (
        <div style={{ marginTop: 14, paddingTop: 12, borderTop: '1px solid var(--border)' }}>
          <p className="section-label" style={{ marginBottom: 2 }}>Benchmark dataset</p>
          <p className="section-note">
            Star Schema Benchmark — a real star schema (~300k fact rows) for
            meaningful performance testing.
          </p>
          <button
            className="btn btn-secondary"
            style={{ width: '100%', marginTop: 8 }}
            onClick={() => onLoadSSB()}
            disabled={s.building}
          >
            {s.building
              ? <><span className="spinner" /> Building SSB…</>
              : s.ready ? 'Reload SSB dataset' : 'Load SSB dataset'}
          </button>
          {s.building && (
            <p className="section-note" style={{ marginTop: 6 }}>
              Generating tables inside Hive (this can take 1–2 minutes).
            </p>
          )}
          {s.ready && !s.building && (
            <p className="section-note" style={{ marginTop: 6, color: 'var(--ok)' }}>
              SSB loaded: lineorder, customer, supplier, part, dwdate.
            </p>
          )}
          {s.error && (
            <p className="section-note" style={{ marginTop: 6, color: 'var(--crit)' }}>
              {s.error}
            </p>
          )}
        </div>
      )}
    </div>
  )
}
