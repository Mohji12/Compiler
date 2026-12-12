import { useMemo, useState } from 'react'
import Button from '../../components/common/Button'
import { useToast } from '../../context/ToastContext'
import { getApiBaseUrl } from '../../services/apiClient'

const SECTIONS = [
  'Introduction',
  'Getting started',
  'Authentication',
  'Generate API key',
  'Supported languages',
  'Execute code',
  'Python dependencies',
  'IntelliSense',
  'Asynchronous submissions',
  'Retrieve results',
  'Usage and quotas',
  'Rate limiting',
  'Error handling',
  'Security best practices',
  'Integration examples',
  'FAQ',
]

const EXAMPLES = {
  curl: `curl -X POST "${getApiBaseUrl()}/developer/execute" \\
  -H "X-API-Key: YOUR_CLIENT_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "language_id": 71,
    "source_code": "print(10 + 20)",
    "stdin": ""
  }'`,
  python: `import requests

response = requests.post(
    "${getApiBaseUrl()}/developer/execute",
    headers={"X-API-Key": "YOUR_CLIENT_API_KEY"},
    json={
        "language_id": 71,
        "source_code": "print(10 + 20)",
        "stdin": "",
    },
    timeout=45,
)
print(response.json())`,
  javascript: `const response = await fetch("${getApiBaseUrl()}/developer/execute", {
  method: "POST",
  headers: {
    "X-API-Key": "YOUR_CLIENT_API_KEY",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    language_id: 71,
    source_code: "print(10 + 20)",
    stdin: "",
  }),
});
console.log(await response.json());`,
  php: `<?php
$ch = curl_init("${getApiBaseUrl()}/developer/execute");
curl_setopt_array($ch, [
  CURLOPT_POST => true,
  CURLOPT_HTTPHEADER => [
    "X-API-Key: YOUR_CLIENT_API_KEY",
    "Content-Type: application/json",
  ],
  CURLOPT_POSTFIELDS => json_encode([
    "language_id" => 71,
    "source_code" => "print(10 + 20)",
    "stdin" => "",
  ]),
  CURLOPT_RETURNTRANSFER => true,
]);
echo curl_exec($ch);`,
  go: `package main

import (
  "bytes"
  "fmt"
  "net/http"
)

func main() {
  body := []byte(\`{"language_id":71,"source_code":"print(10 + 20)","stdin":""}\`)
  req, _ := http.NewRequest("POST", "${getApiBaseUrl()}/developer/execute", bytes.NewBuffer(body))
  req.Header.Set("X-API-Key", "YOUR_CLIENT_API_KEY")
  req.Header.Set("Content-Type", "application/json")
  resp, err := http.DefaultClient.Do(req)
  fmt.Println(resp, err)
}`,
}

export default function Documentation() {
  const toast = useToast()
  const [section, setSection] = useState('Introduction')
  const [lang, setLang] = useState('curl')

  const content = useMemo(() => {
    switch (section) {
      case 'Authentication':
        return (
          <>
            <p>Authenticate developer endpoints with the <code>X-API-Key</code> header.</p>
            <pre className="mt-4 overflow-x-auto rounded-xl bg-[var(--panel-2)] p-4 font-mono text-xs">{`X-API-Key: YOUR_CLIENT_API_KEY
Content-Type: application/json`}</pre>
            <p className="mt-4 text-sm text-[var(--muted)]">
              Dashboard management endpoints use JWT bearer tokens from login.
            </p>
          </>
        )
      case 'Execute code':
        return (
          <>
            <p>
              <code>POST /api/v1/developer/execute</code> submits code synchronously and
              returns the completed result.
            </p>
            <pre className="mt-4 overflow-x-auto rounded-xl bg-[var(--panel-2)] p-4 font-mono text-xs">{`{
  "language_id": 71,
  "source_code": "print(10 + 20)",
  "stdin": ""
}`}</pre>
            <p className="mt-4">Actual response fields include an internal submission <code>id</code>:</p>
            <pre className="mt-2 overflow-x-auto rounded-xl bg-[var(--panel-2)] p-4 font-mono text-xs">{`{
  "id": "uuid",
  "token": "judge0-token",
  "status_id": 3,
  "status": "Accepted",
  "output": "30\\n",
  "error": null,
  "compile_output": null,
  "execution_time": 0.183,
  "memory_kb": 3512
}`}</pre>
          </>
        )
      case 'Python dependencies':
        return (
          <>
            <p>
              Approved Python packages can be searched and locked into developer-owned
              projects with JWT <strong>or</strong> <code>X-API-Key</code> under{' '}
              <code>/api/v1/packages/*</code> and <code>/api/v1/projects/*</code>.
            </p>
            <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-[var(--muted)]">
              <li>
                Catalogue search: <code>GET /api/v1/packages/search?q=numpy</code>
              </li>
              <li>
                Versions: <code>GET /api/v1/packages/numpy/versions</code>
              </li>
              <li>
                Create project: <code>POST /api/v1/projects</code>
              </li>
              <li>
                Lock dependency: <code>POST /api/v1/projects/&#123;id&#125;/packages</code>
              </li>
              <li>
                Job status: <code>GET /api/v1/package-jobs/&#123;id&#125;</code>
              </li>
            </ul>
            <p className="mt-4 text-sm text-[var(--muted)]">
              Install jobs update the project lockfile and analysis environment only. They
              do not run <code>pip</code> inside Judge0. See{' '}
              <code>docs/DEVELOPER_API.md</code> and <code>docs/PACKAGE_MANAGEMENT.md</code>.
            </p>
            <pre className="mt-4 overflow-x-auto rounded-xl bg-[var(--panel-2)] p-4 font-mono text-xs">{`{
  "package_name": "numpy",
  "version": "1.24.4"
}`}</pre>
          </>
        )
      case 'IntelliSense':
        return (
          <>
            <p>
              REST IntelliSense uses Pyright. Authenticate with JWT or{' '}
              <code>X-API-Key</code>. Autocomplete does not consume compiler execution quotas.
            </p>
            <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-[var(--muted)]">
              <li>
                <code>POST /api/v1/intellisense/completions</code>
              </li>
              <li>
                <code>POST /api/v1/intellisense/hover</code>
              </li>
              <li>
                <code>POST /api/v1/intellisense/signature</code>
              </li>
              <li>
                <code>POST /api/v1/intellisense/diagnostics</code>
              </li>
              <li>
                Ticket + WS: <code>POST /api/v1/intellisense/ticket</code> then{' '}
                <code>/api/v1/intellisense/ws?ticket=...</code>
              </li>
            </ul>
            <p className="mt-4 text-sm text-[var(--muted)]">
              SDKs: <code>sdk/python</code> and <code>sdk/javascript</code>. Full reference:{' '}
              <code>docs/DEVELOPER_API.md</code>.
            </p>
          </>
        )
      case 'Usage and quotas':
        return (
          <p>
            Use <code>GET /api/v1/developer/usage</code> for execution, IntelliSense, and
            package-ops buckets. Autocomplete has a separate rate limit from compiler
            execute calls.
          </p>
        )
      case 'Rate limiting':
        return (
          <p>
            Exceeding per-minute or daily/monthly quotas returns HTTP 429. Compiler and
            IntelliSense limits are tracked separately.
          </p>
        )
      case 'Security best practices':
        return (
          <ul className="list-disc space-y-2 pl-5 text-sm text-[var(--muted)]">
            <li>Keep client API keys on the server — never ship them in public frontends.</li>
            <li>Rotate keys regularly and revoke unused credentials.</li>
            <li>Judge0 credentials remain private to the backend and are never exposed.</li>
          </ul>
        )
      case 'Integration examples':
        return (
          <p>
            Choose a language below and copy a ready-to-run example that targets the live
            developer execute endpoint.
          </p>
        )
      case 'FAQ':
        return (
          <ul className="list-disc space-y-2 pl-5 text-sm text-[var(--muted)]">
            <li>Forgot password and change-password APIs are not available yet.</li>
            <li>Billing invoices and payment checkout are coming later.</li>
            <li>Studio <code>/api/v1/execute</code> remains available for the interactive IDE.</li>
          </ul>
        )
      default:
        return (
          <p>
            btcCode Studio exposes a Compiler-as-a-Service API on top of self-hosted
            Judge0. Create an application, generate a <code>btc_live_</code> API key, and
            call the developer endpoints from your backend.
          </p>
        )
    }
  }, [section])

  const copy = async () => {
    await navigator.clipboard.writeText(EXAMPLES[lang])
    toast.success('Example copied')
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[220px_1fr_320px]">
      <aside className="card h-fit p-3">
        <div className="mb-2 px-2 text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">
          Docs
        </div>
        <div className="space-y-1">
          {SECTIONS.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setSection(item)}
              className={`block w-full rounded-lg px-2.5 py-2 text-left text-sm ${
                section === item
                  ? 'bg-[var(--accent-soft)] text-[var(--accent)]'
                  : 'text-[var(--muted)] hover:bg-[var(--panel-2)] hover:text-[var(--text)]'
              }`}
            >
              {item}
            </button>
          ))}
        </div>
      </aside>

      <section className="card p-5">
        <h2 className="mb-3 text-xl font-semibold">{section}</h2>
        <div className="prose-invert space-y-3 text-sm leading-relaxed text-[var(--text)]">
          {content}
        </div>
      </section>

      <aside className="card p-4">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h3 className="font-semibold">Examples</h3>
          <Button size="sm" variant="secondary" onClick={copy}>
            Copy
          </Button>
        </div>
        <div className="mb-3 flex flex-wrap gap-1">
          {Object.keys(EXAMPLES).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => setLang(key)}
              className={`rounded-md px-2 py-1 text-xs ${
                lang === key
                  ? 'bg-[var(--accent-soft)] text-[var(--accent)]'
                  : 'text-[var(--muted)] hover:bg-[var(--panel-2)]'
              }`}
            >
              {key}
            </button>
          ))}
        </div>
        <pre className="max-h-[28rem] overflow-auto rounded-xl bg-[var(--panel-2)] p-3 font-mono text-[11px] leading-5 text-[var(--text)]">
          {EXAMPLES[lang]}
        </pre>
      </aside>
    </div>
  )
}
