/**
 * Example server-side proxy. Keep BTCCODE_API_KEY only on the server.
 * node --env-file=.env examples/react-embed/proxy.example.mjs
 */
import http from 'node:http'

const TARGET = process.env.BTCCODE_BASE_URL || 'http://127.0.0.1:8000'
const API_KEY = process.env.BTCCODE_API_KEY
const PORT = Number(process.env.PROXY_PORT || 8787)

if (!API_KEY) {
  console.error('BTCCODE_API_KEY required on the proxy (never in the browser).')
  process.exit(1)
}

const server = http.createServer(async (req, res) => {
  if (!req.url?.startsWith('/proxy')) {
    res.writeHead(404)
    res.end('Not found')
    return
  }
  const upstream = TARGET + req.url.replace(/^\/proxy/, '/api/v1')
  const chunks = []
  for await (const chunk of req) chunks.push(chunk)
  const body = Buffer.concat(chunks)

  const upstreamRes = await fetch(upstream, {
    method: req.method,
    headers: {
      'Content-Type': req.headers['content-type'] || 'application/json',
      'X-API-Key': API_KEY,
      Accept: 'application/json',
    },
    body: ['GET', 'HEAD'].includes(req.method || 'GET') ? undefined : body,
  })
  const text = await upstreamRes.text()
  res.writeHead(upstreamRes.status, {
    'Content-Type': upstreamRes.headers.get('content-type') || 'application/json',
    'Access-Control-Allow-Origin': '*',
  })
  res.end(text)
})

server.listen(PORT, () => {
  console.log(`Proxy listening on http://127.0.0.1:${PORT}/proxy -> ${TARGET}/api/v1`)
})
