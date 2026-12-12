/**
 * Copy Monaco AMD build into public/ so the editor loads same-origin.
 * Required because staging CSP blocks the default jsDelivr CDN load.
 */
import { cpSync, existsSync, mkdirSync, rmSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const source = join(root, 'node_modules', 'monaco-editor', 'min', 'vs')
const dest = join(root, 'public', 'monaco', 'vs')

if (!existsSync(source)) {
  console.error('monaco-editor not installed; run npm ci first')
  process.exit(1)
}

rmSync(dest, { recursive: true, force: true })
mkdirSync(dirname(dest), { recursive: true })
cpSync(source, dest, { recursive: true })
console.log(`Copied Monaco assets → ${dest}`)
