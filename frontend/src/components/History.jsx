import React from 'react'

function scoreClass(score) {
  if (score >= 85) return 'ok'
  if (score >= 65) return 'mid'
  if (score >= 40) return 'low'
  return 'bad'
}

function formatDate(iso) {
  try {
    return new Date(iso).toLocaleString('en-US', {
      day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'
    })
  } catch { return '' }
}

// Analysis history + favorites (query library).
export default function History({ history, onLoad, onCompare, onClear, onToggleFav }) {
  if (history.length === 0) {
    return (
      <div className="module">
        <div className="module-head">
          <h2>History &amp; favorites</h2>
          <p>Your past analyses, stored in this browser.</p>
        </div>
        <div className="card placeholder">
          <div className="big">No analysis yet</div>
          The queries you analyze will appear here, even after a reload.
        </div>
      </div>
    )
  }

  // Favorites first, then by date (already sorted recent → old).
  const ordered = [...history].sort((a, b) => (b.fav ? 1 : 0) - (a.fav ? 1 : 0))

  return (
    <div className="module">
      <div className="module-head">
        <h2>History &amp; favorites</h2>
        <p>{history.length} analysis(es) — pin your useful queries with the star.</p>
      </div>

      <div className="card card-pad">
        <div className="hist-head">
          <p className="section-note" style={{ margin: 0 }}>Click “Load” to reuse a query, “Baseline” to compare it.</p>
          <button className="linklike" onClick={onClear}>Clear history</button>
        </div>

        <div className="hist-list">
          {ordered.map((h) => (
            <div className="hist-row" key={h.id}>
              <div className={`hist-score ${scoreClass(h.score)}`}>{h.score}</div>
              <div className="hist-main">
                <code className="hist-query">{h.query}</code>
                <div className="hist-meta">
                  {formatDate(h.ts)} · {h.time}s · {h.stages != null ? `${h.stages} stages` : '—'} · {(h.findings || []).length} rec.
                </div>
              </div>
              <div className="hist-actions">
                <button className={`star ${h.fav ? 'on' : ''}`} onClick={() => onToggleFav(h.id)}
                        title="Pin as favorite" aria-label="Favorite">{h.fav ? '★' : '☆'}</button>
                <button className="btn-mini" onClick={() => onLoad(h.query)}>Load</button>
                <button className="btn-mini ghost" onClick={() => onCompare(h)}>Baseline</button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
