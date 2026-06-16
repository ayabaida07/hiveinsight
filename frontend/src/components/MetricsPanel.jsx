import React from 'react'

function grade(score) {
  if (score >= 85) return { label: 'Excellent', color: 'var(--ok)' }
  if (score >= 65) return { label: 'Good', color: 'var(--primary)' }
  if (score >= 40) return { label: 'Needs work', color: 'var(--warn)' }
  return { label: 'Problematic', color: 'var(--crit)' }
}

function Gauge({ score, color }) {
  const r = 56
  const c = 2 * Math.PI * r
  const dash = (score / 100) * c
  return (
    <div className="gauge">
      <svg width="130" height="130" viewBox="0 0 130 130">
        <circle cx="65" cy="65" r={r} fill="none" stroke="var(--line)" strokeWidth="11" />
        <circle
          cx="65" cy="65" r={r} fill="none" stroke={color} strokeWidth="11"
          strokeLinecap="round" strokeDasharray={`${dash} ${c}`}
          transform="rotate(-90 65 65)"
        />
      </svg>
      <div className="val">
        <span className="num">{score}</span>
        <span className="max">/ 100</span>
      </div>
    </div>
  )
}

// Transparent score breakdown: 100 − penalties = final score.
function ScoreBreakdown({ breakdown }) {
  if (!breakdown) return null
  return (
    <div className="breakdown">
      <span className="bd-base">100</span>
      {breakdown.items.map((it, i) => (
        <span className={`bd-item ${it.severity}`} key={i}>
          −{it.penalty}
          <small>{it.title}</small>
        </span>
      ))}
      {breakdown.items.length === 0 && <span className="bd-none">no penalty</span>}
      <span className="bd-eq">=</span>
      <span className="bd-final">{breakdown.final}</span>
    </div>
  )
}

export default function MetricsPanel({ profile, recommendations, query, onSetBaseline, baselineActive }) {
  const g = grade(recommendations.score)
  const plan = profile.plan
  const fmt = (n) => (n == null ? '—' : n.toLocaleString('en-US'))

  return (
    <>
      <div className="card scorebar reveal d1">
        <Gauge score={recommendations.score} color={g.color} />
        <div className="score-text">
          <div className="score-head">
            <div className="grade" style={{ color: g.color }}>
              {g.label} optimization
            </div>
            <button
              className="btn-baseline"
              onClick={onSetBaseline}
              title="Save this analysis to compare a corrected version"
            >
              {baselineActive ? '✓ Baseline set' : 'Set as baseline'}
            </button>
          </div>
          {(recommendations.correctness_issues != null) && (
            <div className="section-note" style={{ margin: '2px 0 4px' }}>
              {recommendations.correctness_issues} correctness defect(s) · {recommendations.efficiency_issues} efficiency opportunity(ies)
              {recommendations.estimated_rows != null
                ? ` · ~${Number(recommendations.estimated_rows).toLocaleString('en-US')} est. rows`
                : ''}
            </div>
          )}
          <div className="summary">{recommendations.summary}</div>
          <ScoreBreakdown breakdown={recommendations.score_breakdown} />
          <div className="q">{query}</div>
        </div>
      </div>

      <div className="metrics reveal d2">
        <div className="metric">
          <div className="k">Execution time</div>
          <div className="v">{profile.execution_time_seconds}<small>s</small></div>
        </div>
        <div className="metric">
          <div className="k">Plan stages</div>
          <div className="v">{plan ? plan.stage_count : '—'}</div>
        </div>
        <div className="metric">
          <div className="k">Operators</div>
          <div className="v">{plan ? plan.operator_total : '—'}</div>
        </div>
        <div className="metric">
          <div className="k">Rows returned</div>
          <div className="v">{fmt(profile.row_count)}</div>
        </div>
      </div>
    </>
  )
}
