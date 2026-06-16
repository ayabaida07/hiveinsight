import React from 'react'
import DagView from './DagView'

// Visualizes the plan: stage DAG + operator histogram + raw plan.
export default function PlanView({ plan }) {
  if (!plan) {
    return (
      <div className="card card-pad reveal d3">
        <p className="section-label">Execution Plan</p>
        <p className="section-note" style={{ marginBottom: 0 }}>
          No plan available for this type of query.
        </p>
      </div>
    )
  }

  const maxCount = Math.max(1, ...plan.operators.map((o) => o.count))
  const hasDag = plan.dag && plan.dag.nodes && plan.dag.nodes.length > 0

  return (
    <div className="card card-pad reveal d3">
      <p className="section-label">Execution Plan</p>
      <p className="section-note">Directed acyclic graph of stages (DAG) and operators</p>

      {hasDag ? (
        <>
          <DagView dag={plan.dag} />
          <div className="dag-legend">
            <span><i className="lg-root" /> root stage</span>
            <span><i className="lg-dep" /> dependent stage</span>
            <span>arrow = execution dependency</span>
          </div>
        </>
      ) : (
        plan.stages && plan.stages.length > 0 && (
          <div className="stages">
            {plan.stages.map((s) => <span className="stage-pill" key={s}>{s}</span>)}
          </div>
        )
      )}

      <p className="subsection">Operator distribution</p>
      <div className="ops">
        {plan.operators.map((o) => (
          <div className="op" key={o.key}>
            <span className="oplabel">{o.label}</span>
            <span className="track">
              <span className="fill" style={{ width: `${(o.count / maxCount) * 100}%` }} />
            </span>
            <span className="opcount">{o.count}</span>
          </div>
        ))}
      </div>

      <details className="planraw">
        <summary>Show raw plan (EXPLAIN)</summary>
        <pre>{plan.raw_plan}</pre>
      </details>
    </div>
  )
}
