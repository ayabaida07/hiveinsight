import React, { useState, useEffect, useCallback } from 'react'
import { getHealth, getTables, analyzeQuery, seedData, loadSSB, getSSBStatus } from './api'
import Icon from './components/Icon'
import TableBrowser from './components/TableBrowser'
import Examples, { EXAMPLES } from './components/Examples'
import QueryEditor from './components/QueryEditor'
import MetricsPanel from './components/MetricsPanel'
import PlanView from './components/PlanView'
import Recommendations from './components/Recommendations'
import ResultsTable from './components/ResultsTable'
import ComparisonBar from './components/ComparisonBar'
import OptimizedQuery from './components/OptimizedQuery'
import DataBrowser from './components/DataBrowser'
import SchemaMap from './components/SchemaMap'
import Dashboard from './components/Dashboard'
import History from './components/History'
import RulesReference from './components/RulesReference'

const HISTORY_KEY = 'hiveinsight_history'
const loadHistory = () => { try { return JSON.parse(localStorage.getItem(HISTORY_KEY)) || [] } catch { return [] } }
const saveHistory = (l) => { try { localStorage.setItem(HISTORY_KEY, JSON.stringify(l)) } catch { /* quota */ } }

const snapshot = (r) => ({
  query: r.query,
  score: r.recommendations.score,
  time: r.profile.execution_time_seconds,
  stages: r.profile.plan ? r.profile.plan.stage_count : null,
})

const NAV = [
  { id: 'studio', label: 'Studio', icon: 'studio' },
  { id: 'data', label: 'Data', icon: 'data' },
  { id: 'schema', label: 'Schema', icon: 'schema' },
  { id: 'dashboard', label: 'Dashboard', icon: 'dashboard' },
  { id: 'history', label: 'History', icon: 'history' },
  { id: 'rules', label: 'Rules', icon: 'rules' },
]

function Logo() {
  return (
    <svg className="mark" viewBox="0 0 34 38" fill="none">
      <path d="M17 1.5 32 10v18L17 36.5 2 28V10L17 1.5Z" stroke="#4F46E5" strokeWidth="2" />
      <path d="M17 9 25 13.5v9L17 27l-8-4.5v-9L17 9Z" fill="#EEF0FE" stroke="#4338CA" strokeWidth="1.5" />
    </svg>
  )
}

export default function App() {
  const [hiveReady, setHiveReady] = useState(false)
  const [tables, setTables] = useState([])
  const [query, setQuery] = useState(EXAMPLES[1].sql)
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  const [module, setModule] = useState('studio')
  const [history, setHistory] = useState(loadHistory)
  const [baseline, setBaseline] = useState(null)
  const [ssb, setSsb] = useState({ building: false, ready: false, error: null })

  const refreshTables = useCallback(async () => {
    try { setTables((await getTables()).tables || []) } catch { /* not ready */ }
  }, [])

  useEffect(() => {
    let active = true
    async function poll() {
      try {
        const h = await getHealth()
        if (!active) return
        if (h.hive_connected) {
          setHiveReady(true)
          refreshTables()
          // Hive responds, but seeding (table creation) finishes in the
          // background right after: keep polling until the data is ready,
          // otherwise the table list would stay empty.
          if (h.seeded) return
        }
      } catch { /* backend unreachable */ }
      if (active) setTimeout(poll, 4000)
    }
    poll()
    return () => { active = false }
  }, [refreshTables])

  // SSB is the main dataset and is generated automatically at startup; poll its
  // status so the UI reflects the build and refreshes the table list when ready.
  useEffect(() => {
    let active = true
    async function pollSSB() {
      try {
        const s = await getSSBStatus()
        if (!active) return
        setSsb({ building: s.building, ready: s.ready, error: s.error })
        if (s.ready) { refreshTables(); return }
      } catch { /* backend unreachable */ }
      if (active) setTimeout(pollSSB, 4000)
    }
    pollSSB()
    return () => { active = false }
  }, [refreshTables])

  // Star Schema Benchmark: trigger generation, then poll until the engine
  // finishes building the tables, and refresh the table list when ready.
  async function handleLoadSSB(scale) {
    setSsb({ building: true, ready: false, error: null })
    try {
      await loadSSB(scale)
      const poll = async () => {
        const s = await getSSBStatus()
        if (s.error) { setSsb({ building: false, ready: false, error: s.error }); return }
        if (s.ready) { setSsb({ building: false, ready: true, error: null }); refreshTables(); return }
        setTimeout(poll, 3000)
      }
      poll()
    } catch (e) {
      setSsb({ building: false, ready: false, error: e.message })
    }
  }

  function pushHistory(data) {
    const entry = {
      id: Date.now(),
      query: data.query,
      score: data.recommendations.score,
      time: data.profile.execution_time_seconds,
      stages: data.profile.plan ? data.profile.plan.stage_count : null,
      findings: data.recommendations.findings.map((f) => ({ title: f.title, severity: f.severity })),
      ts: new Date().toISOString(),
      fav: false,
    }
    setHistory((prev) => { const next = [entry, ...prev].slice(0, 60); saveHistory(next); return next })
  }

  async function runAnalysis() {
    if (!query.trim()) return
    setRunning(true); setError(null); setResult(null)
    try {
      const data = await analyzeQuery(query)
      setResult(data); pushHistory(data)
    } catch (e) { setError(e.message) } finally { setRunning(false) }
  }

  async function handleSeed() {
    try { await seedData(); await refreshTables() } catch (e) { setError(e.message) }
  }

  function loadQuery(q) { setQuery(q); setModule('studio') }
  function applyOptimized(sql) {
    if (result) setBaseline(snapshot(result))
    setQuery(sql); setModule('studio'); window.scrollTo({ top: 0, behavior: 'smooth' })
  }
  function setBaselineFromHistory(h) {
    setBaseline({ query: h.query, score: h.score, time: h.time, stages: h.stages }); setModule('studio')
  }
  function clearHistory() { setHistory([]); saveHistory([]) }
  function toggleFav(id) {
    setHistory((prev) => { const next = prev.map((h) => h.id === id ? { ...h, fav: !h.fav } : h); saveHistory(next); return next })
  }

  const after = result ? snapshot(result) : null
  const showComparison = baseline && after && baseline.query !== after.query

  return (
    <div className="app">
      <aside className="rail">
        <div className="rail-brand">
          <Logo />
          <div>
            <div className="rail-title">Hive<span>Insight</span></div>
            <div className="rail-sub">Query Studio</div>
          </div>
        </div>
        <nav className="rail-nav">
          {NAV.map((n) => (
            <button key={n.id} className={module === n.id ? 'nav-item active' : 'nav-item'}
                    onClick={() => setModule(n.id)}>
              <Icon name={n.icon} />
              <span>{n.label}</span>
              {n.id === 'history' && history.length > 0 && <em className="nav-badge">{history.length}</em>}
            </button>
          ))}
        </nav>
        <div className="rail-foot">
          <span className={`status ${hiveReady ? 'ok' : 'wait'}`}>
            <span className="dot" />{hiveReady ? 'Hive Connected' : 'Starting…'}
          </span>
        </div>
      </aside>

      <main className="content">
        {module === 'studio' && (
          <div className="module">
            <div className="module-head">
              <h2>Analysis Studio</h2>
              <p>Profile a HiveQL query: plan, DAG, metrics, recommendations, and optimized query.</p>
            </div>
            <div className="layout">
              <div className="side">
                <TableBrowser tables={tables} ssb={ssb} onLoadSSB={handleLoadSSB} />
                <Examples onPick={setQuery} />
              </div>
              <div>
                <QueryEditor value={query} onChange={setQuery} onRun={runAnalysis}
                             onSeed={handleSeed} running={running} hiveReady={hiveReady} />

                {baseline && !showComparison && (
                  <div className="baseline-hint">
                    Baseline saved. Analyze a corrected version to see the comparison.
                    <button className="linklike" onClick={() => setBaseline(null)}>remove</button>
                  </div>
                )}
                {error && <div className="errbox"><b>The query could not be analyzed.</b><br /><code>{error}</code></div>}
                {!result && !error && (
                  <div className="card placeholder" style={{ marginTop: 22 }}>
                    <div className="big">Ready to analyze</div>
                    {hiveReady ? 'Enter a query or pick an example, then run the analysis.'
                      : 'The Hive engine is starting (1 to 3 minutes on first launch)…'}
                  </div>
                )}
                {result && (
                  <div className="results">
                    {showComparison && <ComparisonBar before={baseline} after={after} onClear={() => setBaseline(null)} />}
                    <MetricsPanel profile={result.profile} recommendations={result.recommendations}
                                  query={result.query} onSetBaseline={() => setBaseline(snapshot(result))}
                                  baselineActive={baseline && baseline.query === result.query} />
                    <PlanView plan={result.profile.plan} />
                    <Recommendations findings={result.recommendations.findings} />
                    <OptimizedQuery optimization={result.optimization} onApply={applyOptimized} />
                    <ResultsTable profile={result.profile} />
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {module === 'data' && <DataBrowser tables={tables} />}
        {module === 'schema' && <SchemaMap tables={tables} ssb={ssb} />}
        {module === 'dashboard' && <Dashboard history={history} />}
        {module === 'history' && (
          <History history={history} onLoad={loadQuery} onCompare={setBaselineFromHistory}
                   onClear={clearHistory} onToggleFav={toggleFav} />
        )}
        {module === 'rules' && <RulesReference />}
      </main>
    </div>
  )
}
