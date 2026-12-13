#!/usr/bin/env node
/**
 * Vendor pinned Swagger UI + ReDoc assets into app/static/docs-assets.
 * Keeps /docs and /redoc CSP-compatible (no CDN).
 */
import { execFileSync } from 'node:child_process'
import {
  copyFileSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const SWAGGER_UI_DIST = '5.18.2'
const REDOC = '2.4.0'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const dest = join(root, 'app', 'static', 'docs-assets')
const work = mkdtempSync(join(tmpdir(), 'btccode-docs-'))

function pack(nameVersion) {
  const out = execFileSync('npm', ['pack', nameVersion, '--pack-destination', work], {
    encoding: 'utf8',
    shell: process.platform === 'win32',
  })
  const tgz = out
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean)
    .at(-1)
  if (!tgz?.endsWith('.tgz')) {
    throw new Error(`npm pack failed for ${nameVersion}: ${out}`)
  }
  const extractDir = join(work, nameVersion.replace(/[@/]/g, '_'))
  mkdirSync(extractDir, { recursive: true })
  execFileSync('tar', ['-xzf', join(work, tgz), '-C', extractDir], {
    shell: process.platform === 'win32',
  })
  return join(extractDir, 'package')
}

try {
  mkdirSync(dest, { recursive: true })
  const swagger = pack(`swagger-ui-dist@${SWAGGER_UI_DIST}`)
  const redoc = pack(`redoc@${REDOC}`)

  const copies = [
    ['swagger-ui-bundle.js', 'swagger-ui-bundle.js'],
    ['swagger-ui.css', 'swagger-ui.css'],
    ['swagger-ui-standalone-preset.js', 'swagger-ui-standalone-preset.js'],
    ['favicon-32x32.png', 'favicon.png'],
    ['LICENSE', 'SWAGGER_UI_LICENSE'],
    ['NOTICE', 'SWAGGER_UI_NOTICE'],
    ['oauth2-redirect.html', 'oauth2-redirect.html'],
  ]
  for (const [src, name] of copies) {
    copyFileSync(join(swagger, src), join(dest, name))
  }
  copyFileSync(join(redoc, 'bundles', 'redoc.standalone.js'), join(dest, 'redoc.standalone.js'))
  copyFileSync(join(redoc, 'LICENSE'), join(dest, 'REDOC_LICENSE'))

  const readme = `# API documentation static assets (same-origin)

Pinned, vendored UI bundles for Swagger UI and ReDoc. Served at \`/docs-assets/\`
so staging/production CSP (\`script-src 'self'\`, \`style-src 'self'\`) can load
docs without CDN hosts.

| Package | Version | Primary files |
|---------|---------|---------------|
| \`swagger-ui-dist\` | ${SWAGGER_UI_DIST} | \`swagger-ui-bundle.js\`, \`swagger-ui.css\`, \`favicon.png\` |
| \`redoc\` | ${REDOC} | \`redoc.standalone.js\` |

Licenses: \`SWAGGER_UI_LICENSE\`, \`SWAGGER_UI_NOTICE\`, \`REDOC_LICENSE\`.

Refresh with:

\`\`\`powershell
node scripts/vendor_docs_assets.mjs
\`\`\`
`
  writeFileSync(join(dest, 'README.md'), readme)
  writeFileSync(
    join(dest, 'VERSIONS.json'),
    `${JSON.stringify({ 'swagger-ui-dist': SWAGGER_UI_DIST, redoc: REDOC }, null, 2)}\n`,
  )
  console.log(`Vendored docs assets → ${dest}`)
  console.log(readFileSync(join(dest, 'VERSIONS.json'), 'utf8'))
} finally {
  rmSync(work, { recursive: true, force: true })
}
