import React from 'react'

// Renders the proposed optimized query + the applied changes + a button
// that loads this query into the editor (and sets it as the "after" version).
export default function OptimizedQuery({ optimization, onApply }) {
  if (!optimization) return null
  return (
    <div className="card optim reveal">
      <div className="optim-head">
        <div>
          <p className="section-label" style={{ margin: 0 }}>Proposed optimized query</p>
          <p className="section-note" style={{ margin: '2px 0 0' }}>
            Safe transformations, review before running
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => onApply(optimization.query)}>
          ↑ Load into editor
        </button>
      </div>

      <ul className="optim-changes">
        {optimization.changes.map((c, i) => (
          <li key={i}><span className="chk">✓</span>{c}</li>
        ))}
      </ul>

      <pre className="optim-sql">{optimization.query}</pre>
    </div>
  )
}
