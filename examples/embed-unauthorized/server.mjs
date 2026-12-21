/** Serves a deliberately unauthorized origin for embed rejection demos. */
import http from 'node:http'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = dirname(fileURLToPath(import.meta.url))
const PORT = Number(process.env.PORT || 5103)
const html = readFileSync(join(__dirname, 'static', 'index.html'), 'utf8')

http
  .createServer((req, res) => {
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' })
    res.end(html)
  })
  .listen(PORT, '127.0.0.1', () => {
    console.log(`Unauthorized demo on http://127.0.0.1:${PORT}`)
  })
