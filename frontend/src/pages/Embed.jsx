import Editor from '@monaco-editor/react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import usePyrightIntelliSense from '../hooks/usePyrightIntelliSense'
import '../monacoSetup'

const API = import.meta.env.VITE_API_BASE_URL || '/api/v1'

function readSessionToken(searchParams) {
  // Prefer fragment (not sent to servers/logs); fall back to query then strip.
  const hash = window.location.hash.replace(/^#/, '')
  const hashParams = new URLSearchParams(hash)
  const fromHash = hashParams.get('session')
  if (fromHash) {
    hashParams.delete('session')
    const next = hashParams.toString()
    window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}${next ? `#${next}` : ''}`)
    return fromHash
  }
  return searchParams.get('session') || ''
}

export default function Embed() {
  const { publicId } = useParams()
  const [searchParams, setSearchParams] = useSearchParams()
  const [sessionToken, setSessionToken] = useState(() => readSessionToken(searchParams))
  const [config, setConfig] = useState(null)
  const [languages, setLanguages] = useState([])
  const [languageId, setLanguageId] = useState(71)
  const [code, setCode] = useState("print('Hello')\n")
  const [stdin, setStdin] = useState('')
  const [output, setOutput] = useState('')
  const [error, setError] = useState('')
  const [compileOut, setCompileOut] = useState('')
  const [status, setStatus] = useState('Connecting…')
  const [running, setRunning] = useState(false)
  const [meta, setMeta] = useState({ time: null, memory: null })
  const [themeOverride, setThemeOverride] = useState(null)
  const [fullscreen, setFullscreen] = useState(false)
  const [editor, setEditor] = useState(null)
  const [monaco, setMonaco] = useState(null)
  const rootRef = useRef(null)
  const parentOriginRef = useRef('*')

  const monacoLang = useMemo(() => {
    const map = {
      71: 'python',
      63: 'javascript',
      74: 'typescript',
      50: 'c',
      54: 'cpp',
      62: 'java',
      60: 'go',
      73: 'rust',
      68: 'php',
      72: 'ruby',
    }
    return map[languageId] || 'plaintext'
  }, [languageId])

  const embedTicketProvider = useCallback(async () => {
    const res = await fetch(`${API}/embed/widget/intellisense/ticket`, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'X-Embed-Session': sessionToken,
      },
    })
    if (!res.ok) throw new Error(await res.text())
    return res.json()
  }, [sessionToken])

  const { status: lspStatus } = usePyrightIntelliSense({
    editor,
    monaco,
    enabled: Boolean(config?.enable_intellisense) && monacoLang === 'python',
    language: monacoLang,
    projectId: null,
    value: code,
    ticketProvider: config?.enable_intellisense ? embedTicketProvider : undefined,
  })

  const headers = useMemo(
    () => ({
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-Embed-Session': sessionToken,
    }),
    [sessionToken],
  )

  const postToParent = useCallback((type, payload = {}) => {
    const target = parentOriginRef.current
    if (!window.parent || window.parent === window) return
    if (target === '*') return // never send with wildcard once we know better — wait until config
    window.parent.postMessage({ source: 'btccode-embed', type, ...payload }, target)
  }, [])

  useEffect(() => {
    if (searchParams.get('session')) {
      const next = new URLSearchParams(searchParams)
      next.delete('session')
      setSearchParams(next, { replace: true })
    }
  }, [])

  useEffect(() => {
    if (!sessionToken) {
      setStatus('Missing session token')
      return
    }
    let cancelled = false
    ;(async () => {
      try {
        const cfgRes = await fetch(`${API}/embed/widget/config`, { headers })
        if (!cfgRes.ok) throw new Error(await cfgRes.text())
        const cfg = await cfgRes.json()
        if (cancelled) return
        setConfig(cfg)
        setLanguageId(cfg.default_language_id || 71)
        setCode(cfg.default_source_code || "print('Hello')\n")
        const langRes = await fetch(`${API}/embed/widget/languages`, { headers })
        if (langRes.ok) {
          const langs = await langRes.json()
          if (!cancelled) setLanguages(langs)
        }
        setStatus('Ready')
        // Notify parent only with exact origin if known from session status
        const st = await fetch(`${API}/embed/sessions/me`, { headers })
        if (st.ok) {
          const body = await st.json()
          if (body.authorized_origin) {
            parentOriginRef.current = body.authorized_origin
            window.parent?.postMessage(
              { source: 'btccode-embed', type: 'ready', publicId: cfg.public_id },
              body.authorized_origin,
            )
          }
        }
      } catch (err) {
        setStatus('Unauthorized or expired session')
        setError(String(err.message || err))
      }
    })()
    return () => {
      cancelled = true
    }
  }, [sessionToken, headers])

  useEffect(() => {
    const onMessage = (event) => {
      if (!config) return
      if (event.origin !== parentOriginRef.current) return
      const data = event.data
      if (!data || data.source !== 'btccode-host') return
      switch (data.type) {
        case 'setCode':
          if (typeof data.code === 'string' && !config.read_only) setCode(data.code)
          break
        case 'getCode':
          window.parent.postMessage(
            { source: 'btccode-embed', type: 'code', code },
            parentOriginRef.current,
          )
          break
        case 'setLanguage':
          if (data.languageId) setLanguageId(Number(data.languageId))
          break
        case 'setInput':
          if (typeof data.stdin === 'string') setStdin(data.stdin)
          break
        case 'run':
          run()
          break
        case 'reset':
          setCode(config.default_source_code || '')
          setOutput('')
          setError('')
          setCompileOut('')
          break
        default:
          break
      }
    }
    window.addEventListener('message', onMessage)
    return () => window.removeEventListener('message', onMessage)
  }, [config, code])

  const run = async () => {
    if (!sessionToken || !config?.show_run_button || config.read_only) return
    setRunning(true)
    setStatus('Running…')
    postToParent('executionStart')
    try {
      const res = await fetch(`${API}/embed/widget/execute`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          language_id: languageId,
          source_code: code,
          stdin,
          runtime_id: config.default_runtime_id || undefined,
        }),
      })
      const body = await res.json().catch(() => ({}))
      if (!res.ok) {
        setError(body.detail || `HTTP ${res.status}`)
        postToParent('executionError', { error: body.detail || res.status })
        setStatus('Error')
        return
      }
      setOutput(body.output || '')
      setError(body.error || '')
      setCompileOut(body.compile_output || '')
      setMeta({ time: body.execution_time, memory: body.memory_kb })
      setStatus(body.status || 'Done')
      postToParent('executionComplete', {
        status: body.status,
        output: body.output,
        error: body.error,
        compile_output: body.compile_output,
        execution_time: body.execution_time,
        memory_kb: body.memory_kb,
      })
    } catch (err) {
      setError(String(err.message || err))
      postToParent('executionError', { error: String(err.message || err) })
      setStatus('Error')
    } finally {
      setRunning(false)
    }
  }

  const effectiveTheme = themeOverride || config?.theme || 'dark'
  const theme = effectiveTheme === 'light' ? 'light' : 'vs-dark'
  const accent = config?.accent_color || '#3b82f6'
  const isLight = effectiveTheme === 'light'

  return (
    <div
      ref={rootRef}
      className="flex min-h-screen flex-col"
      style={{
        background: isLight ? '#f8fafc' : '#0f1419',
        color: isLight ? '#0f172a' : '#e2e8f0',
      }}
    >
      <header
        className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2"
        style={{ borderColor: 'rgba(128,128,128,0.25)' }}
      >
        <div className="flex items-center gap-2">
          {config?.enable_branding && config?.logo_url ? (
            <img src={config.logo_url} alt="" className="h-6 w-auto" />
          ) : null}
          <strong style={{ color: accent }}>{config?.title || 'Compiler'}</strong>
          <span className="text-xs opacity-60">{status}</span>
          {config?.enable_intellisense && monacoLang === 'python' ? (
            <span className="text-xs opacity-50">LSP:{lspStatus}</span>
          ) : null}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            className="rounded border bg-transparent px-2 py-1 text-sm"
            value={languageId}
            disabled={config?.read_only}
            onChange={(e) => {
              setLanguageId(Number(e.target.value))
              postToParent('languageChange', { languageId: Number(e.target.value) })
            }}
          >
            {(languages.length ? languages : [{ id: 71, name: 'Python' }]).map((lang) => (
              <option key={lang.id} value={lang.id}>
                {lang.name}
              </option>
            ))}
          </select>
          {config?.show_run_button && !config?.read_only ? (
            <button
              type="button"
              onClick={run}
              disabled={running}
              className="rounded px-3 py-1 text-sm font-medium text-white"
              style={{ background: accent }}
            >
              {running ? 'Running…' : 'Run Code'}
            </button>
          ) : null}
          <button
            type="button"
            className="rounded border px-2 py-1 text-sm"
            onClick={() => {
              setCode(config?.default_source_code || '')
              setOutput('')
              setError('')
              setCompileOut('')
            }}
          >
            Reset
          </button>
          <button
            type="button"
            className="rounded border px-2 py-1 text-sm"
            onClick={() => setThemeOverride(isLight ? 'dark' : 'light')}
          >
            {isLight ? 'Dark' : 'Light'}
          </button>
          <button
            type="button"
            className="rounded border px-2 py-1 text-sm"
            onClick={async () => {
              try {
                if (!document.fullscreenElement && rootRef.current?.requestFullscreen) {
                  await rootRef.current.requestFullscreen()
                  setFullscreen(true)
                } else if (document.exitFullscreen) {
                  await document.exitFullscreen()
                  setFullscreen(false)
                }
              } catch {
                setFullscreen(!fullscreen)
              }
            }}
          >
            {fullscreen ? 'Exit' : 'Fullscreen'}
          </button>
        </div>
      </header>

      <div className="min-h-0 flex-1" style={{ height: fullscreen ? '70vh' : config?.editor_height_px || 420 }}>
        <Editor
          height="100%"
          theme={theme}
          language={monacoLang}
          value={code}
          onMount={(ed, mon) => {
            setEditor(ed)
            setMonaco(mon)
          }}
          onChange={(v) => {
            const next = v ?? ''
            setCode(next)
            postToParent('codeChange', { code: next })
          }}
          options={{
            readOnly: Boolean(config?.read_only),
            fontSize: config?.font_size || 14,
            minimap: { enabled: false },
            automaticLayout: true,
          }}
        />
      </div>

      {config?.enable_stdin ? (
        <div className="border-t px-3 py-2" style={{ borderColor: 'rgba(128,128,128,0.25)' }}>
          <label className="text-xs opacity-70">Standard input</label>
          <textarea
            className="mt-1 w-full rounded border bg-transparent p-2 font-mono text-xs"
            rows={2}
            value={stdin}
            onChange={(e) => setStdin(e.target.value)}
          />
        </div>
      ) : null}

      {config?.enable_output ? (
        <div className="border-t px-3 py-2 font-mono text-xs" style={{ borderColor: 'rgba(128,128,128,0.25)' }}>
          {meta.time != null ? (
            <p className="opacity-60">
              time={meta.time}s memory={meta.memory}KB
            </p>
          ) : null}
          {compileOut ? <pre className="whitespace-pre-wrap text-amber-400">{compileOut}</pre> : null}
          {error ? <pre className="whitespace-pre-wrap text-red-400">{error}</pre> : null}
          {output ? <pre className="whitespace-pre-wrap">{output}</pre> : null}
        </div>
      ) : null}

      {!sessionToken ? (
        <p className="p-4 text-sm text-red-400">
          Embed requires a short-lived session token from your backend (X-API-Key → POST /api/v1/embed/sessions).
        </p>
      ) : null}
      <p className="sr-only">publicId={publicId}</p>
    </div>
  )
}
