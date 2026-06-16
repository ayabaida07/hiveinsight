import React, { useState, useEffect } from 'react'
import { getRules } from '../api'

const SEV_LABEL = { critical: 'Critical', warning: 'Warning', info: 'Info' }
const SEV_ORDER = { critical: 0, warning: 1, info: 2 }

export default function RulesReference() {
  const [rules, setRules] = useState([])
  const [error, setError] = useState(null)

  useEffect(() => {
    getRules().then((d) => setRules(d.rules || [])).catch((e) => setError(e.message))
  }, [])

  const sorted = [...rules].sort((a, b) => SEV_ORDER[a.severity] - SEV_ORDER[b.severity])

  return (
    <div className="module">
      <div className="module-head">
        <h2>Rule Reference</h2>
        <p>The {rules.length || 13} optimization rules applied by the recommendation engine.</p>
      </div>

      {error && <div className="errbox"><b>Error.</b><br /><code>{error}</code></div>}

      <div className="rules-list">
        {sorted.map((r) => (
          <div className="rule-card" key={r.id}>
            <div className={`rule-spine ${r.severity}`} />
            <div className="rule-body">
              <div className="rule-top">
                <h4>{r.title}</h4>
                <span className={`sev ${r.severity}`}>{SEV_LABEL[r.severity]}</span>
              </div>
              <p className="rule-problem">{r.problem}</p>
              <p className="rule-reco"><b>Remedy —</b> {r.recommendation}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
