import React from 'react'

// Query editor: monospace input area + actions.
export default function QueryEditor({ value, onChange, onRun, onSeed, running, hiveReady }) {
  function handleKeyDown(e) {
    // Tab inserts two spaces instead of moving focus.
    if (e.key === 'Tab') {
      e.preventDefault()
      const el = e.target
      const start = el.selectionStart
      const end = el.selectionEnd
      const next = value.slice(0, start) + '  ' + value.slice(end)
      onChange(next)
      requestAnimationFrame(() => { el.selectionStart = el.selectionEnd = start + 2 })
    }
    // Ctrl/Cmd + Enter runs the analysis.
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault()
      onRun()
    }
  }

  return (
    <div className="card">
      <div className="editor-head">
        <p className="section-label">HiveQL Query</p>
        <span className="hint">Ctrl/⌘ + Enter</span>
      </div>
      <div className="editor-wrap">
        <textarea
          className="editor"
          value={value}
          spellCheck={false}
          placeholder="SELECT region, SUM(amount) FROM sales GROUP BY region"
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
        />
      </div>
      <div className="editor-actions">
        <button
          className="btn btn-primary"
          onClick={onRun}
          disabled={running || !hiveReady || !value.trim()}
        >
          {running ? <><span className="spinner" /> Analyzing…</> : 'Analyze Query'}
        </button>
        <button className="btn btn-ghost" onClick={() => onChange('')} disabled={running}>
          Clear
        </button>
        <button className="linklike" onClick={onSeed} disabled={running || !hiveReady}>
          Reload Demo Data
        </button>
      </div>
    </div>
  )
}
