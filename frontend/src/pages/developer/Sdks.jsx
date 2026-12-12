import { useState } from 'react'
import Button from '../../components/common/Button'
import { useToast } from '../../context/ToastContext'

const VERSION = '0.1.0'

const SNIPPETS = {
  pythonInstall: `# Local package only — not on PyPI yet
pip install -e sdks/python`,
  pythonAuth: `import os
from btccode import BTCCode

client = BTCCode(
    api_key=os.environ["BTCCODE_API_KEY"],
    base_url=os.environ.get("BTCCODE_BASE_URL", "http://127.0.0.1:8000"),
)
print(client.execute(language_id=71, source_code="print(1+1)").output)`,
  jsInstall: `# Local package only — not on npm yet
cd sdks/javascript
npm install
npm run build`,
  jsAuth: `import { BTCCodeClient } from '@btccode/sdk'

const client = new BTCCodeClient({
  apiKey: process.env.BTCCODE_API_KEY,
  baseUrl: process.env.BTCCODE_BASE_URL || 'http://127.0.0.1:8000',
})
const result = await client.execute({ languageId: 71, sourceCode: 'print(1+1)' })`,
  react: `import { BTCCodeEditor } from '@btccode/react'
import '@btccode/react/styles.css'

<BTCCodeEditor
  apiBaseUrl="/proxy"
  projectId={42}
  getAuthHeaders={async () => ({
    Authorization: \`Bearer \${await getSessionToken()}\`,
  })}
  enableIntelliSense
  enableStdin
  enableOutputPanel
/>`,
  rest: `curl -X POST "$BASE/api/v1/developer/execute" \\
  -H "X-API-Key: $BTCCODE_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"language_id":71,"source_code":"print(1)","stdin":""}'`,
  ws: `# 1) POST /api/v1/intellisense/ticket with X-API-Key or JWT
# 2) Connect WS /api/v1/intellisense/ws?ticket=SHORT_LIVED_TICKET
# Never put permanent API keys in the WebSocket URL.`,
  errors: `from btccode import BTCCode, UnauthorizedError, RateLimitError, QuotaExhaustedError

try:
    BTCCode().execute(language_id=71, source_code="print(1)")
except UnauthorizedError:
    ...
except QuotaExhaustedError:
    ...
except RateLimitError as exc:
    print(exc.retry_after)`,
}

function Snippet({ title, code, onCopy }) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-4">
      <div className="mb-2 flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-[var(--ink)]">{title}</h3>
        <Button type="button" variant="ghost" onClick={() => onCopy(code)}>
          Copy
        </Button>
      </div>
      <pre className="overflow-x-auto whitespace-pre-wrap font-mono text-xs text-[var(--muted)]">{code}</pre>
    </div>
  )
}

export default function Sdks() {
  const toast = useToast()
  const [tab, setTab] = useState('python')

  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success('Copied')
    } catch {
      toast.error('Could not copy')
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      <header className="space-y-2">
        <p className="text-xs uppercase tracking-[0.2em] text-[var(--accent)]">Integrations</p>
        <h1 className="text-2xl font-semibold text-[var(--ink)]">SDKs and Integrations</h1>
        <p className="text-sm text-[var(--muted)]">
          Local SDK version <code>{VERSION}</code>. Packages are available in this repository only —
          they are <strong>not</strong> published to PyPI or npm yet. Prefer server-side API keys; use a
          backend proxy for browser embeds.
        </p>
      </header>

      <div className="flex flex-wrap gap-2">
        {[
          ['rest', 'REST API'],
          ['python', 'Python SDK'],
          ['javascript', 'JavaScript SDK'],
          ['react', 'React Code Editor'],
        ].map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`rounded-lg border px-3 py-1.5 text-sm ${
              tab === id
                ? 'border-[var(--accent)] text-[var(--accent)]'
                : 'border-[var(--border)] text-[var(--muted)]'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'python' ? (
        <div className="space-y-4">
          <Snippet title="Local install" code={SNIPPETS.pythonInstall} onCopy={copy} />
          <Snippet title="Authentication + execute" code={SNIPPETS.pythonAuth} onCopy={copy} />
          <Snippet title="Error handling" code={SNIPPETS.errors} onCopy={copy} />
          <p className="text-sm text-[var(--muted)]">
            Path: <code>sdks/python</code> · Docs: <code>docs/SDK.md</code> · Example:{' '}
            <code>examples/python/quickstart.py</code>
          </p>
        </div>
      ) : null}

      {tab === 'javascript' ? (
        <div className="space-y-4">
          <Snippet title="Local install / build" code={SNIPPETS.jsInstall} onCopy={copy} />
          <Snippet title="Server-side client" code={SNIPPETS.jsAuth} onCopy={copy} />
          <p className="text-sm text-[var(--muted)]">
            Do not place permanent API keys in browser apps. Path: <code>sdks/javascript</code>
          </p>
        </div>
      ) : null}

      {tab === 'react' ? (
        <div className="space-y-4">
          <Snippet title="Embed BTCCodeEditor (proxy auth)" code={SNIPPETS.react} onCopy={copy} />
          <p className="text-sm text-[var(--muted)]">
            Package <code>@btccode/react</code> uses Monaco + REST IntelliSense. See{' '}
            <code>examples/react-embed/</code> for a proxy sketch.
          </p>
        </div>
      ) : null}

      {tab === 'rest' ? (
        <div className="space-y-4">
          <Snippet title="REST execute" code={SNIPPETS.rest} onCopy={copy} />
          <Snippet title="WebSocket IntelliSense" code={SNIPPETS.ws} onCopy={copy} />
          <p className="text-sm text-[var(--muted)]">
            OpenAPI: <a className="text-[var(--accent)]" href="http://127.0.0.1:8000/docs">/docs</a> ·
            Reference: <code>docs/DEVELOPER_API.md</code>
          </p>
        </div>
      ) : null}
    </div>
  )
}
