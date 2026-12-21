/**
 * Coding assessment sketch: candidates submit code; API key stays on the assessor backend.
 */

import express from 'express'
import { BTCCodeClient } from '../../../sdks/javascript/dist/index.js'

const app = express()
app.use(express.json({ limit: '1mb' }))

const EXPECTED = {
  python: { language: 'python', stdin: '2\n3\n', expected: '5' },
}

function client() {
  return new BTCCodeClient({
    apiKey: process.env.BTCCODE_API_KEY,
    baseUrl: process.env.BTCCODE_BASE_URL || 'http://127.0.0.1:8000',
  })
}

app.post('/assess/:problemId', async (req, res) => {
  const problem = EXPECTED[req.params.problemId]
  if (!problem) return res.status(404).json({ detail: 'Unknown problem' })
  const sourceCode = req.body?.sourceCode
  if (!sourceCode) return res.status(400).json({ detail: 'sourceCode required' })
  try {
    const result = await client().run({
      language: problem.language,
      sourceCode,
      stdin: problem.stdin,
    })
    const out = (result.output || '').trim()
    res.json({
      status: result.status,
      passed: result.status === 'Accepted' && out === problem.expected,
      output: result.output,
      error: result.error,
      compile_output: result.compile_output,
      execution_time: result.execution_time,
      memory_kb: result.memory_kb,
    })
  } catch (err) {
    res.status(err.statusCode || 500).json({ detail: 'Assessment execution failed' })
  }
})

const port = Number(process.env.PORT || 8093)
app.listen(port, () => console.log(`assessment integration on :${port}`))
