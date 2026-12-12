import Editor from '@monaco-editor/react'
import { useMemo, useState } from 'react'
import Button from '../../components/common/Button'
import { useTheme } from '../../context/ThemeContext'
import { useToast } from '../../context/ToastContext'
import { getApiBaseUrl } from '../../services/apiClient'
import { developerRawRequest } from '../../services/developerApi'

const ENDPOINTS = [
  { method: 'GET', path: '/developer/languages', body: null },
  {
    method: 'POST',
    path: '/developer/execute',
    body: {
      language_id: 71,
      source_code: 'print(10 + 20)',
      stdin: '',
    },
  },
  {
    method: 'POST',
    path: '/developer/submissions',
    body: {
      language_id: 71,
      source_code: 'print(10 + 20)',
      stdin: '',
    },
  },
  { method: 'GET', path: '/developer/usage', body: null },
  { method: 'GET', path: '/developer/quota', body: null },
]

export default function Playground() {
  const toast = useToast()
  const { theme } = useTheme()
  const [apiKey, setApiKey] = useState('')
  const [endpointIndex, setEndpointIndex] = useState(1)
  const [bodyText, setBodyText] = useState(
    JSON.stringify(ENDPOINTS[1].body, null, 2),
  )
  const [loading, setLoading] = useState(false)
  const [response, setResponse] = useState(null)

  const endpoint = ENDPOINTS[endpointIndex]
  const requestUrl = useMemo(
    () => `${getApiBaseUrl()}${endpoint.path}`,
    [endpoint.path],
  )

  const onEndpointChange = (index) => {
    setEndpointIndex(index)
    const next = ENDPOINTS[index]
    setBodyText(next.body ? JSON.stringify(next.body, null, 2) : '')
  }

  const formatJson = () => {
    try {
      setBodyText(JSON.stringify(JSON.parse(bodyText), null, 2))
    } catch {
      toast.error('Request body is not valid JSON')
    }
  }

  const sendRequest = async () => {
    if (!apiKey.trim()) {
      toast.error('Enter a client API key for testing')
      return
    }
    let parsedBody
    if (endpoint.method !== 'GET') {
      try {
        parsedBody = bodyText.trim() ? JSON.parse(bodyText) : undefined
      } catch {
        toast.error('Request body is not valid JSON')
        return
      }
    }

    setLoading(true)
    try {
      const result = await developerRawRequest({
        apiKey: apiKey.trim(),
        method: endpoint.method,
        path: endpoint.path,
        body: parsedBody,
      })
      setResponse(result)
      if (result.status >= 400) {
        toast.error(`Request returned HTTP ${result.status}`)
      } else {
        toast.success(`Request completed (${result.status})`)
      }
    } catch (err) {
      toast.error(err.message || 'Request failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold">API Playground</h2>
        <p className="text-sm text-[var(--muted)]">
          Test approved developer endpoints with a temporary client API key. The key is
          kept in component state only and is not persisted.
        </p>
      </div>

      <div className="card space-y-4 p-4">
        <div className="grid gap-3 lg:grid-cols-[140px_1fr]">
          <select
            value={endpointIndex}
            onChange={(event) => onEndpointChange(Number(event.target.value))}
            className="h-10 rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3 text-sm"
          >
            {ENDPOINTS.map((item, index) => (
              <option key={item.path + item.method} value={index}>
                {item.method} {item.path}
              </option>
            ))}
          </select>
          <input
            readOnly
            value={requestUrl}
            className="h-10 rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3 font-mono text-xs"
          />
        </div>

        <label className="block text-sm">
          <span className="mb-1.5 block font-medium">X-API-Key (temporary)</span>
          <input
            type="password"
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            placeholder="btc_live_..."
            className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3 font-mono text-xs"
            autoComplete="off"
          />
        </label>

        <div>
          <div className="mb-2 flex items-center justify-between">
            <span className="text-sm font-medium">JSON body</span>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" onClick={formatJson}>
                Format JSON
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() =>
                  setBodyText(
                    endpoint.body ? JSON.stringify(endpoint.body, null, 2) : '',
                  )
                }
              >
                Reset
              </Button>
            </div>
          </div>
          <div className="h-56 overflow-hidden rounded-xl border border-[var(--border)]">
            <Editor
              height="100%"
              language="json"
              theme={theme === 'dark' ? 'vs-dark' : 'light'}
              value={bodyText}
              onChange={(value) => setBodyText(value || '')}
              options={{
                minimap: { enabled: false },
                fontSize: 13,
                fontFamily: "ui-monospace, 'Cascadia Code', Consolas, monospace",
                readOnly: endpoint.method === 'GET',
              }}
            />
          </div>
        </div>

        <Button loading={loading} onClick={sendRequest}>
          Send request
        </Button>
      </div>

      {response && (
        <div className="card space-y-3 p-4">
          <div className="flex flex-wrap gap-3 text-sm">
            <span>Status: <strong>{response.status}</strong></span>
            <span>Duration: <strong>{response.durationMs} ms</strong></span>
            <span>Size: <strong>{response.size} B</strong></span>
            <Button
              size="sm"
              variant="secondary"
              onClick={async () => {
                await navigator.clipboard.writeText(JSON.stringify(response.data, null, 2))
                toast.success('Response copied')
              }}
            >
              Copy response
            </Button>
          </div>
          <pre className="max-h-[28rem] overflow-auto rounded-xl bg-[var(--panel-2)] p-4 font-mono text-xs">
            {JSON.stringify(response.data, null, 2)}
          </pre>
        </div>
      )}
    </div>
  )
}
