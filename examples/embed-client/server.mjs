/**
 * Authorized external client website demo.
 * Env: BTCCODE_API_BASE, BTCCODE_API_KEY, EMBED_PUBLIC_ID, CLIENT_ORIGIN, STUDIO_ORIGIN
 */
import http from 'node:http'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const __dirname = dirname(fileURLToPath(import.meta.url))
const API_BASE = (process.env.BTCCODE_API_BASE || 'http://127.0.0.1:8080/api/v1').replace(/\/$/, '')
const API_KEY = process.env.BTCCODE_API_KEY || ''
const PUBLIC_ID = process.env.EMBED_PUBLIC_ID || ''
const CLIENT_ORIGIN = process.env.CLIENT_ORIGIN || 'http://127.0.0.1:5102'
const STUDIO_ORIGIN = process.env.STUDIO_ORIGIN || 'http://127.0.0.1:8080'
const PORT = Number(process.env.PORT || 5102)

const html = readFileSync(join(__dirname, 'static', 'index.html'), 'utf8')

const server = http.createServer(async (req, res) => {
  if (req.method === 'GET' && req.url === '/') {
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' })
    res.end(html)
    return
  }
  if (req.method === 'POST' && req.url === '/api/embed-session') {
    if (!API_KEY || !PUBLIC_ID) {
      res.writeHead(500, { 'Content-Type': 'application/json' })
      res.end(JSON.stringify({ error: 'Set BTCCODE_API_KEY and EMBED_PUBLIC_ID' }))
      return
    }
    const upstream = await fetch(`${API_BASE}/embed/sessions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        'X-API-Key': API_KEY,
      },
      body: JSON.stringify({
        public_id: PUBLIC_ID,
        origin: CLIENT_ORIGIN,
        external_user_id: 'client-user-demo',
      }),
    })
    const text = await upstream.text()
    res.writeHead(upstream.status, { 'Content-Type': 'application/json' })
    if (!upstream.ok) {
      res.end(text)
      return
    }
    const body = JSON.parse(text)
    res.end(
      JSON.stringify({
        session_token: body.session_token,
        expires_at: body.expires_at,
        iframe_url: `${STUDIO_ORIGIN}/embed/${PUBLIC_ID}`,
        studio_origin: STUDIO_ORIGIN,
        public_id: PUBLIC_ID,
      }),
    )
    return
  }
  res.writeHead(404)
  res.end('Not found')
})

server.listen(PORT, '127.0.0.1', () => {
  console.log(`Authorized client demo on ${CLIENT_ORIGIN}`)
})
