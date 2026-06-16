import React from 'react'

const SEV_LABEL = { critical: 'Critical', warning: 'Warning', info: 'Info' }
const CAT_LABEL = { correctness: 'Correctness', efficiency: 'Efficiency' }
const IMPACT_LABEL = { high: 'high impact', medium: 'medium impact', low: 'low impact' }

// Renders the rule engine recommendations, with the offending fragment.
export default function Recommendations({ findings }) {
  return (
    <div className="reveal d4">
      <p className="section-label" style={{ marginBottom: 2 }}>Recommendations</p>
      <p className="section-note">Correctness defects and context-weighted efficiency opportunities</p>

      {findings.length === 0 ? (
        <div className="allgood">
          <span style={{ fontSize: 18 }}>✓</span>
          No defect or opportunity detected: the query is well formed.
        </div>
      ) : (
        <div className="recos">
          {findings.map((f) => (
            <div className="reco" key={f.id}>
              <div className={`spine ${f.severity}`} />
              <div className="reco-body">
                <div className="reco-top">
                  <h4>{f.title}</h4>
                  {f.category && (
                    <span className={`sev ${f.category === 'correctness' ? 'critical' : 'info'}`}>
                      {CAT_LABEL[f.category] || f.category}
                      {f.impact ? ` · ${IMPACT_LABEL[f.impact] || f.impact}` : ''}
                    </span>
                  )}
                  <span className="penalty">−{f.penalty} pts</span>
                </div>
                {f.fragment && (
                  <div className="fragment">
                    <span className="frag-label">Offending fragment</span>
                    <code>{f.fragment}</code>
                  </div>
                )}
                <p>{f.problem}</p>
                <p className="fix"><b>Recommendation —</b> {f.recommendation}</p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
