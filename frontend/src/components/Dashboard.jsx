import React from 'react'

const SEV_COLOR = { critical: 'var(--crit)', warning: 'var(--warn)', info: 'var(--info)' }

export default function Dashboard({ history }) {
  if (history.length === 0) {
    return (
      <div className="module">
        <div className="module-head">
          <h2>Dashboard</h2>
          <p>Summary of your analyses.</p>
        </div>
        <div className="card placeholder">
          <div className="big">No data yet</div>
          Analyze a few queries: their statistics will appear here.
        </div>
      </div>
    )
  }

  const n = history.length
  const avg = Math.round(history.reduce((a, h) => a + h.score, 0) / n)
  const clean = history.filter((h) => h.score >= 85).length
  const cleanPct = Math.round((clean / n) * 100)

  // Anti-pattern frequency.
  const freq = {}
  history.forEach((h) => {
    (h.findings || []).forEach((f) => {
      if (!freq[f.title]) freq[f.title] = { count: 0, severity: f.severity }
      freq[f.title].count++
    })
  })
  const top = Object.entries(freq).map(([title, v]) => ({ title, ...v }))
    .sort((a, b) => b.count - a.count).slice(0, 6)
  const maxFreq = Math.max(1, ...top.map((t) => t.count))
  const topName = top.length ? top[0].title : '—'

  // Score evolution (chronological).
  const series = [...history].reverse().slice(-24)
  const barW = 100 / series.length

  return (
    <div className="module">
      <div className="module-head">
        <h2>Dashboard</h2>
        <p>Summary of your {n} analysis(es), stored in this browser.</p>
      </div>

      <div className="metrics reveal d1" style={{ marginBottom: 22 }}>
        <div className="metric"><div className="k">Analyses</div><div className="v">{n}</div></div>
        <div className="metric"><div className="k">Average score</div><div className="v">{avg}<small>/100</small></div></div>
        <div className="metric"><div className="k">Clean queries</div><div className="v">{cleanPct}<small>%</small></div></div>
        <div className="metric"><div className="k">Top anti-pattern</div><div className="v" style={{ fontSize: 15, lineHeight: 1.3 }}>{topName}</div></div>
      </div>

      <div className="card card-pad reveal d2" style={{ marginBottom: 22 }}>
        <p className="section-label">Score evolution</p>
        <p className="section-note">The last {series.length} analyses (chronological)</p>
        <div className="spark">
          {series.map((h, i) => (
            <div className="spark-bar" key={i}
                 style={{ width: `${barW}%`, height: `${Math.max(4, h.score)}%`,
                   background: h.score >= 85 ? 'var(--ok)' : h.score >= 65 ? 'var(--primary)' : h.score >= 40 ? 'var(--warn)' : 'var(--crit)' }}
                 title={`${h.score}/100`} />
          ))}
        </div>
      </div>

      <div className="card card-pad reveal d3">
        <p className="section-label">Most frequent anti-patterns</p>
        <p className="section-note">Across all your analyses</p>
        {top.length === 0 ? (
          <div className="allgood"><span style={{ fontSize: 18 }}>✓</span>No anti-pattern detected so far.</div>
        ) : (
          <div className="freq">
            {top.map((t) => (
              <div className="freq-row" key={t.title}>
                <span className="freq-label">{t.title}</span>
                <span className="freq-track">
                  <span className="freq-fill" style={{ width: `${(t.count / maxFreq) * 100}%`, background: SEV_COLOR[t.severity] }} />
                </span>
                <span className="freq-count">{t.count}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
