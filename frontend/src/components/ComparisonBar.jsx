import React from 'react'

// Compares the baseline analysis (before) to the current analysis (after).
// For the score, higher = better; for time and stages, lower = better.
function Delta({ before, after, higherIsBetter, unit = '', decimals = 0 }) {
  if (before == null || after == null) {
    return <span className="cmp-na">—</span>
  }
  const diff = after - before
  const improved = higherIsBetter ? diff > 0 : diff < 0
  const worse = higherIsBetter ? diff < 0 : diff > 0
  const cls = improved ? 'up' : worse ? 'down' : 'flat'
  const sign = diff > 0 ? '+' : ''
  return (
    <div className="cmp-cell">
      <div className="cmp-values">
        <span className="cmp-before">{before.toFixed(decimals)}{unit}</span>
        <span className="cmp-arrow">→</span>
        <span className="cmp-after">{after.toFixed(decimals)}{unit}</span>
      </div>
      <span className={`cmp-delta ${cls}`}>
        {improved ? '▲' : worse ? '▼' : '='} {sign}{diff.toFixed(decimals)}{unit}
      </span>
    </div>
  )
}

export default function ComparisonBar({ before, after, onClear }) {
  return (
    <div className="card cmp reveal">
      <div className="cmp-head">
        <p className="section-label" style={{ margin: 0 }}>Before / after comparison</p>
        <button className="linklike" onClick={onClear}>Remove baseline</button>
      </div>
      <div className="cmp-grid">
        <div className="cmp-metric">
          <div className="cmp-k">Optimization score</div>
          <Delta before={before.score} after={after.score} higherIsBetter />
        </div>
        <div className="cmp-metric">
          <div className="cmp-k">Execution time</div>
          <Delta before={before.time} after={after.time} higherIsBetter={false} unit=" s" decimals={2} />
        </div>
        <div className="cmp-metric">
          <div className="cmp-k">Plan stages</div>
          <Delta before={before.stages} after={after.stages} higherIsBetter={false} />
        </div>
      </div>
      <div className="cmp-queries">
        <div><span className="cmp-tag before">Baseline</span><code>{before.query}</code></div>
        <div><span className="cmp-tag after">Current</span><code>{after.query}</code></div>
      </div>
    </div>
  )
}
