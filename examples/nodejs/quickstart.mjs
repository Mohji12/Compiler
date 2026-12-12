/**
 * Node.js SDK example.
 * Usage: BTCCODE_API_KEY=... node examples/nodejs/quickstart.mjs
 */
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const sdkEntry = path.resolve(__dirname, '../../sdks/javascript/dist/index.js')

const { BTCCodeClient } = await import(pathToFileURL(sdkEntry).href)

if (!process.env.BTCCODE_API_KEY) {
  console.error('Set BTCCODE_API_KEY (server-side only).')
  process.exit(1)
}

const client = new BTCCodeClient({
  apiKey: process.env.BTCCODE_API_KEY,
  baseUrl: process.env.BTCCODE_BASE_URL || 'http://127.0.0.1:8000',
})

const result = await client.execute({
  languageId: 71,
  sourceCode: "print('hello from node sdk')",
})
console.log(result.status, result.output)

const project = await client.createProject(`node-example-${Date.now()}`)
console.log('project', project.id)
await client.deleteProject(project.id)
