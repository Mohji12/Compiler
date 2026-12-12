import * as MonacoReactNamespace from '@monaco-editor/react'
import { useCallback, useEffect, useState, type ComponentType } from 'react'
import type { ExecuteResult } from '@btccode/sdk'
import type { BTCCodeEditorProps } from '../types.js'
import { useProxyClient } from '../hooks/useProxyClient.js'
import { useRestIntelliSense } from '../hooks/useRestIntelliSense.js'

const MonacoReactMod = MonacoReactNamespace as unknown as {
  default: ComponentType<Record<string, unknown>>
  useMonaco: typeof MonacoReactNamespace.useMonaco
}
const Editor = MonacoReactMod.default
const useMonaco = MonacoReactNamespace.useMonaco

export function BTCCodeEditor(props: BTCCodeEditorProps) {
  const {
    initialCode = 'print("Hello from btcCode")\n',
    value,
    language = 'python',
    languageId = 71,
    runtimeId,
    theme = 'dark',
    fontSize: fontSizeProp = 14,
    height = 420,
    width = '100%',
    readOnly = false,
    apiBaseUrl,
    projectId = null,
    supportedLanguages,
    enableIntelliSense = true,
    enablePackages,
    enablePackageManager = false,
    enableStdin = true,
    enableOutput,
    enableOutputPanel = true,
    enableFullscreen = true,
    showLanguageSelector = true,
    showRunButton = true,
    showExecutionMetrics = true,
    showBranding = true,
    brandLabel = 'btcCode',
    getAuthHeaders,
    onChange,
    onCodeChange,
    onLanguageChange,
    onExecutionStart,
    onRunStart,
    onExecutionComplete,
    onRunComplete,
    onError,
    className,
  } = props

  const packagesEnabled = enablePackages ?? enablePackageManager
  const outputEnabled = enableOutput ?? enableOutputPanel
  const client = useProxyClient(apiBaseUrl, getAuthHeaders)
  const monaco = useMonaco()
  const [internalCode, setInternalCode] = useState(initialCode)
  const code = value !== undefined ? value : internalCode
  const [stdin, setStdin] = useState('')
  const [output, setOutput] = useState('')
  const [isError, setIsError] = useState(false)
  const [running, setRunning] = useState(false)
  const [status, setStatus] = useState('Idle')
  const [meta, setMeta] = useState<{ time?: number | null; memory?: number | null }>({})
  const [editor, setEditor] = useState<import('monaco-editor').editor.IStandaloneCodeEditor | null>(
    null,
  )
  const [fullscreen, setFullscreen] = useState(false)
  const [packages, setPackages] = useState<string[]>([])
  const [selectedLanguageId, setSelectedLanguageId] = useState(languageId)
  const [fontSize, setFontSize] = useState(fontSizeProp)

  useRestIntelliSense({
    monaco,
    editor,
    client,
    enabled: enableIntelliSense,
    language,
    projectId,
  })

  const setCode = (next: string) => {
    if (value === undefined) setInternalCode(next)
    onChange?.(next)
    onCodeChange?.(next)
  }

  const refreshPackages = useCallback(async () => {
    if (!packagesEnabled || !projectId) return
    try {
      const project = await client.listProjectPackages(projectId)
      const deps = (project.dependencies || []) as Array<{
        package_name?: string
        locked_version?: string
      }>
      setPackages(deps.map((d) => `${d.package_name || '?'}==${d.locked_version || '?'}`))
    } catch (err) {
      onError?.(err instanceof Error ? err : new Error(String(err)))
    }
  }, [client, packagesEnabled, projectId, onError])

  useEffect(() => {
    void refreshPackages()
  }, [refreshPackages])

  const run = async () => {
    setRunning(true)
    setStatus('Running')
    onExecutionStart?.()
    onRunStart?.()
    try {
      const result: ExecuteResult = await client.execute({
        languageId: selectedLanguageId,
        sourceCode: code,
        stdin,
        runtimeId: runtimeId || undefined,
        projectId: projectId ?? undefined,
      })
      const text =
        result.compile_output || result.error || result.output || `(${result.status || 'done'})`
      const err = Boolean(result.compile_output || result.error) && result.status_id !== 3
      setOutput(String(text))
      setIsError(err)
      setMeta({ time: result.execution_time, memory: result.memory_kb })
      setStatus(result.status || 'Done')
      onExecutionComplete?.(result)
      onRunComplete?.(result)
    } catch (err) {
      const error = err instanceof Error ? err : new Error(String(err))
      setIsError(true)
      setOutput(error.message)
      setStatus('Error')
      onError?.(error)
    } finally {
      setRunning(false)
    }
  }

  const copyCode = async () => {
    try {
      await navigator.clipboard.writeText(code)
    } catch (err) {
      onError?.(err instanceof Error ? err : new Error(String(err)))
    }
  }

  const downloadCode = () => {
    const blob = new Blob([code], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = language === 'python' ? 'main.py' : 'source.txt'
    a.click()
    URL.revokeObjectURL(url)
  }

  const rootClass = ['btccode-editor', className, fullscreen ? 'btccode-editor--fullscreen' : '']
    .filter(Boolean)
    .join(' ')

  return (
    <div
      className={rootClass}
      style={{
        height: fullscreen ? '100vh' : height,
        width: fullscreen ? '100vw' : width,
        position: fullscreen ? 'fixed' : 'relative',
        inset: fullscreen ? 0 : undefined,
        zIndex: fullscreen ? 9999 : undefined,
      }}
    >
      <div className="btccode-editor__toolbar">
        {showBranding ? <div className="btccode-editor__brand">{brandLabel}</div> : <div />}
        {showLanguageSelector && supportedLanguages && supportedLanguages.length > 0 ? (
          <select
            value={selectedLanguageId}
            onChange={(e) => {
              const id = Number(e.target.value)
              setSelectedLanguageId(id)
              onLanguageChange?.(id)
            }}
            className="btccode-editor__btn"
          >
            {supportedLanguages.map((lang) => (
              <option key={lang.id} value={lang.id}>
                {lang.name}
              </option>
            ))}
          </select>
        ) : null}
        <button type="button" className="btccode-editor__btn" onClick={() => setFontSize((n) => n + 1)}>
          A+
        </button>
        <button
          type="button"
          className="btccode-editor__btn"
          onClick={() => setFontSize((n) => Math.max(10, n - 1))}
        >
          A-
        </button>
        <button type="button" className="btccode-editor__btn" onClick={() => void copyCode()}>
          Copy
        </button>
        <button type="button" className="btccode-editor__btn" onClick={downloadCode}>
          Download
        </button>
        <button
          type="button"
          className="btccode-editor__btn"
          onClick={() => {
            setCode(initialCode)
            setOutput('')
            setStatus('Reset')
          }}
        >
          Reset
        </button>
        <button
          type="button"
          className="btccode-editor__btn"
          onClick={() => {
            setOutput('')
            setIsError(false)
          }}
        >
          Clear output
        </button>
        {showRunButton ? (
          <button
            type="button"
            className="btccode-editor__btn btccode-editor__btn--primary"
            disabled={running || readOnly}
            onClick={() => void run()}
          >
            {running ? 'Running…' : 'Run Code'}
          </button>
        ) : null}
        {enableFullscreen ? (
          <button
            type="button"
            className="btccode-editor__btn"
            onClick={() => setFullscreen((v) => !v)}
          >
            {fullscreen ? 'Exit Fullscreen' : 'Fullscreen'}
          </button>
        ) : null}
        <span className="btccode-editor__status">{status}</span>
      </div>

      <div className="btccode-editor__main">
        <div className="btccode-editor__monaco">
          <Editor
            height="100%"
            language={language}
            theme={theme === 'dark' ? 'vs-dark' : 'light'}
            value={code}
            onChange={(next: string | undefined) => setCode(next ?? '')}
            onMount={(instance: import('monaco-editor').editor.IStandaloneCodeEditor) =>
              setEditor(instance)
            }
            options={{
              readOnly,
              fontSize,
              minimap: { enabled: false },
              automaticLayout: true,
              scrollBeyondLastLine: false,
              lineNumbers: 'on',
              fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
            }}
          />
        </div>

        {outputEnabled || enableStdin || packagesEnabled ? (
          <div className="btccode-editor__side">
            {enableStdin ? (
              <>
                <div className="btccode-editor__label">Standard input</div>
                <textarea
                  className="btccode-editor__textarea"
                  value={stdin}
                  onChange={(e) => setStdin(e.target.value)}
                  placeholder="Optional stdin"
                />
              </>
            ) : null}
            {outputEnabled ? (
              <>
                <div className="btccode-editor__label">Output</div>
                <pre
                  className={`btccode-editor__output${isError ? ' btccode-editor__output--error' : ''}`}
                >
                  {output || '—'}
                </pre>
                {showExecutionMetrics ? (
                  <div className="btccode-editor__meta">
                    <span>Time: {meta.time ?? '—'} s</span>
                    <span>Memory: {meta.memory ?? '—'} KB</span>
                  </div>
                ) : null}
              </>
            ) : null}
            {packagesEnabled && projectId ? (
              <>
                <div className="btccode-editor__label">Project packages (lockfile)</div>
                <div className="btccode-editor__packages">
                  {packages.length ? packages.map((p) => <div key={p}>{p}</div>) : 'No locked packages'}
                </div>
                <button
                  type="button"
                  className="btccode-editor__btn"
                  onClick={() => void refreshPackages()}
                >
                  Refresh packages
                </button>
              </>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  )
}

export default BTCCodeEditor
