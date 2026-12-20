/**
 * Server-side fetch example (Node 18+). API key never goes to a browser.
 *
 *   set BTCCODE_API_KEY=btc_live_...
 *   set BTCCODE_API_BASE=http://127.0.0.1:8080
 *   node examples/javascript/server-fetch.mjs
 */
const BASE = (process.env.BTCCODE_API_BASE || 'http://127.0.0.1:8080').replace(/\/$/, '')
const KEY = process.env.BTCCODE_API_KEY
if (!KEY) {
  console.error('Set BTCCODE_API_KEY')
  process.exit(1)
}

async function api(path, { method = 'GET', body } = {}) {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-API-Key': KEY,
    },
    body: body ? JSON.stringify(body) : undefined,
  })
  const text = await res.text()
  let data
  try {
    data = JSON.parse(text)
  } catch {
    data = text
  }
  if (res.status === 429) {
    console.error('Rate limited (429). Back off and retry.')
  }
  if (!res.ok) {
    const err = new Error(`HTTP ${res.status}`)
    err.status = res.status
    err.data = data
    throw err
  }
  return data
}

const langs = await api('/api/v1/developer/languages')
console.log('languages', langs.length)
const runtimes = await api('/api/v1/developer/runtimes')
console.log(
  'runtimes',
  (runtimes.items || []).map((r) => r.id),
)

const sync = await api('/api/v1/developer/execute', {
  method: 'POST',
  body: {
    language_id: 71,
    source_code: "print('js-fetch-ok')\nprint(2+2)\n",
    stdin: '',
    runtime_id: 'python-standard',
  },
})
console.log('sync', sync.status, sync.output)

const submitted = await api('/api/v1/developer/submissions', {
  method: 'POST',
  body: { language_id: 71, source_code: "print('async')\n" },
})
for (let i = 0; i < 20; i++) {
  const result = await api(`/api/v1/developer/submissions/${submitted.id}`)
  if ([3, 4, 5, 6, 7, 8, 11, 12].includes(result.status_id)) {
    console.log('async', result.status, result.output)
    break
  }
  await new Promise((r) => setTimeout(r, 1000))
}

console.log('usage', await api('/api/v1/developer/usage'))
