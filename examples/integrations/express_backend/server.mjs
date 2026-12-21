/**
 * Express.js backend — API key stays on the server.
 *
 *   cd sdks/javascript && npm i && npm run build
 *   npm i express
 *   set BTCCODE_API_KEY=...
 *   node server.mjs
 */

import express from 'express'
import { BTCCodeClient } from '../../../sdks/javascript/dist/index.js'

const app = express()
app.use(express.json({ limit: '1mb' }))

function client() {
  return new BTCCodeClient({
    apiKey: process.env.BTCCODE_API_KEY,
    baseUrl: process.env.BTCCODE_BASE_URL || 'http://127.0.0.1:8000',
  })
}

app.get('/api/languages', async (_req, res) => {
  try {
    res.json(await client().languages())
  } catch (err) {
    res.status(err.statusCode || 500).json({ detail: 'Upstream request failed' })
  }
})

app.post('/api/run', async (req, res) => {
  try {
    const { sourceCode, language = 'python', stdin = '', runtimeId } = req.body || {}
    if (!sourceCode) return res.status(400).json({ detail: 'sourceCode required' })
    const result = await client().run({ language, sourceCode, stdin, runtimeId })
    res.json(result)
  } catch (err) {
    res.status(err.statusCode || 500).json({ detail: 'Upstream request failed' })
  }
})

const port = Number(process.env.PORT || 8092)
app.listen(port, () => console.log(`express integration on :${port}`))
