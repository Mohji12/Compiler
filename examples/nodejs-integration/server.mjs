/**
 * Secure Node proxy for browser embeds.
 * Stores BTCCODE_API_KEY server-side and forwards approved /api/v1 routes.
 *
 *   set BTCCODE_API_KEY=...
 *   node examples/nodejs-integration/server.mjs
 */
import http from 'node:http'
import { pathToFileURL } from 'node:url'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const { BTCCode } = await import(
  pathToFileURL(path.resolve(__dirname, '../../sdks/javascript/dist/index.js')).href
)

const API_KEY = process.env.BTCCODE_API_KEY
const BASE = process.env.BTCCODE_BASE_URL || 'http://127.0.0.1:8000'
const PORT = Number(process.env.PORT || 8790)
const UPSTREAM = BASE.replace(/\/api\/v1$/, '')

if (!API_KEY) {
  console.error('BTCCODE_API_KEY required on the server')
  process.exit(1)
}

const client = new BTCCode({ apiKey: API_KEY, baseUrl: UPSTREAM })

const ALLOW_PREFIXES = [
  '/api/v1/developer/',
  '/api/v1/packages/',
  '/api/v1/projects',
  '/api/v1/package-jobs/',
  '/api/v1/intellisense/',
]

function allowed(pathname) {
  return ALLOW_PREFIXES.some((p) => pathname === p || pathname.startsWith(p))
}

function readBody(req) {
  return new Promise((resolve) => {
    const chunks = []
    req.on('data', (c) => chunks.push(c))
    req.on('end', () => resolve(Buffer.concat(chunks)))
  })
}

function send(res, status, body, contentType = 'application/json') {
  const payload = typeof body === 'string' ? body : JSON.stringify(body)
  res.writeHead(status, {
    'Content-Type': contentType,
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'Content-Type, Authorization, X-API-Key',
    'Access-Control-Allow-Methods': 'GET,POST,PATCH,DELETE,OPTIONS',
  })
  res.end(payload)
}

const server = http.createServer(async (req, res) => {
  if (req.method === 'OPTIONS') {
    send(res, 204, '')
    return
  }
  try {
    const url = new URL(req.url || '/', `http://127.0.0.1:${PORT}`)
    if (req.method === 'GET' && url.pathname === '/health') {
      send(res, 200, { ok: true })
      return
    }
    // Convenience SDK-backed helpers
    if (req.method === 'GET' && url.pathname === '/demo/languages') {
      send(res, 200, await client.languages())
      return
    }
    if (req.method === 'POST' && url.pathname === '/demo/execute') {
      const raw = await readBody(req)
      const body = raw.length ? JSON.parse(raw.toString('utf8')) : {}
      const result = await client.compiler.execute({
        language: body.language || body.language_id || 'python',
        sourceCode: body.sourceCode || body.source_code,
        stdin: body.stdin || '',
      })
      send(res, 200, result)
      return
    }

    if (!allowed(url.pathname)) {
      send(res, 404, { detail: 'Route not allowed by proxy policy' })
      return
    }

    const upstream = `${UPSTREAM}${url.pathname}${url.search}`
    const raw = await readBody(req)
    const upstreamRes = await fetch(upstream, {
      method: req.method,
      headers: {
        Accept: 'application/json',
        'Content-Type': req.headers['content-type'] || 'application/json',
        'X-API-Key': API_KEY,
      },
      body: ['GET', 'HEAD'].includes(req.method || 'GET') ? undefined : raw,
    })
    const text = await upstreamRes.text()
    send(res, upstreamRes.status, text, upstreamRes.headers.get('content-type') || 'application/json')
  } catch (err) {
    send(res, err.statusCode || 500, { detail: err.message || 'Proxy error' })
  }
})

server.listen(PORT, () => {
  console.log(`Node integration proxy on http://127.0.0.1:${PORT}`)
  console.log('Forwards allow-listed /api/v1/* with server-side X-API-Key')
})
