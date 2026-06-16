// Access to the backend API. Paths are relative (/api): in production Nginx
// forwards them to the backend container, in development Vite proxies them.

async function request(path, options) {
  const res = await fetch(path, options)
  let data = null
  try { data = await res.json() } catch { /* empty body */ }
  if (!res.ok) {
    const detail = (data && data.detail) || `Error ${res.status}`
    throw new Error(detail)
  }
  return data
}

export function getHealth() {
  return request('/api/health')
}

export function getTables() {
  return request('/api/tables')
}

export function analyzeQuery(query) {
  return request('/api/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query })
  })
}

export function seedData() {
  return request('/api/seed', { method: 'POST' })
}

export function getTableDetail(name) {
  return request(`/api/table/${encodeURIComponent(name)}`)
}

export function getRules() {
  return request('/api/rules')
}

// Star Schema Benchmark: load a larger, realistic star-schema dataset on demand.
export function loadSSB(scale) {
  const q = scale != null ? `?scale=${scale}` : ''
  return request(`/api/ssb/load${q}`, { method: 'POST' })
}

export function getSSBStatus() {
  return request('/api/ssb/status')
}

export function getSSBQueries() {
  return request('/api/ssb/queries')
}
