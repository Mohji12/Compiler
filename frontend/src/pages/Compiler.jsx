import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import Header from '../components/Header'
import LanguageSelector from '../components/LanguageSelector'
import EditorToolbar from '../components/EditorToolbar'
import CodeEditor from '../components/CodeEditor'
import InputPanel from '../components/InputPanel'
import OutputPanel from '../components/OutputPanel'
import ExecutionStats from '../components/ExecutionStats'
import StatusBar from '../components/StatusBar'
import PackageManagerDrawer from '../components/PackageManagerDrawer'
import ProblemsPanel from '../components/ProblemsPanel'
import { useTheme } from '../context/ThemeContext'
import { executeCode, getHealth, getLanguages, getRuntimes } from '../services/compilerApi'
import { createProject, listProjects, updateProject } from '../services/packagesApi'
import { refreshAnalysisEnv } from '../services/lspClient'
import {
  getMonacoLanguage,
  getStarterTemplate,
} from '../utils/languageTemplates'
import {
  loadCode,
  loadFontSize,
  loadLanguageId,
  loadRuntimeId,
  loadStdin,
  loadTheme,
  saveCode,
  saveFontSize,
  saveLanguageId,
  saveRuntimeId,
  saveStdin,
  saveTheme,
} from '../utils/storage'
import {
  pickPythonRuntimeId,
  runtimeLabel as formatRuntimeLabel,
} from '../utils/runtimeSelection'

function extensionFor(monacoLang) {
  const map = {
    python: 'py',
    java: 'java',
    c: 'c',
    cpp: 'cpp',
    javascript: 'js',
    typescript: 'ts',
    php: 'php',
    go: 'go',
    rust: 'rs',
    csharp: 'cs',
    ruby: 'rb',
    kotlin: 'kt',
    swift: 'swift',
    scala: 'scala',
    r: 'r',
    shell: 'sh',
    sql: 'sql',
  }
  return map[monacoLang] || 'txt'
}

export default function Compiler({ embedded = false }) {
  const themeContext = useTheme()
  const [theme, setTheme] = useState(() => themeContext?.theme || loadTheme() || 'dark')
  const [fontSize, setFontSize] = useState(() => loadFontSize())
  const [languages, setLanguages] = useState([])
  const [languageId, setLanguageId] = useState(() => loadLanguageId())
  const [code, setCode] = useState('')
  const [stdin, setStdin] = useState(() => loadStdin())
  const [connection, setConnection] = useState('checking')
  const [isRunning, setIsRunning] = useState(false)
  const [result, setResult] = useState(null)
  const [errorMessage, setErrorMessage] = useState('')
  const [loadError, setLoadError] = useState('')
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [packagesOpen, setPackagesOpen] = useState(false)
  const [bottomHeight, setBottomHeight] = useState(240)
  const [inputWidth, setInputWidth] = useState(38)
  const [projectId, setProjectId] = useState(null)
  const [lspStatus, setLspStatus] = useState('disconnected')
  const [diagnostics, setDiagnostics] = useState([])
  const [runtimeId, setRuntimeId] = useState(() => loadRuntimeId() || 'python-standard')
  const [runtimes, setRuntimes] = useState([])
  const [runtimesLoaded, setRuntimesLoaded] = useState(false)
  const [serviceMessage, setServiceMessage] = useState('')
  const [defaultRuntimeId, setDefaultRuntimeId] = useState(null)
  const showProblems = true

  const shellRef = useRef(null)
  const editorPaneRef = useRef(null)
  const editorNavRef = useRef(null)
  const dragKind = useRef(null)

  const selectedLanguage = useMemo(
    () => languages.find((lang) => lang.id === languageId) || null,
    [languages, languageId],
  )

  const monacoLanguage = useMemo(
    () => getMonacoLanguage(selectedLanguage?.name || ''),
    [selectedLanguage],
  )

  useEffect(() => {
    if (themeContext?.theme) {
      setTheme(themeContext.theme)
    }
  }, [themeContext?.theme])

  useEffect(() => {
    if (!embedded) {
      document.documentElement.classList.toggle('dark', theme === 'dark')
    }
    saveTheme(theme)
  }, [theme, embedded])

  useEffect(() => {
    saveFontSize(fontSize)
  }, [fontSize])

  useEffect(() => {
    saveStdin(stdin)
  }, [stdin])

  useEffect(() => {
    if (languageId == null) return
    saveLanguageId(languageId)
    saveCode(languageId, code)
  }, [languageId, code])

  const syncPythonRuntime = useCallback(
    (items, preferred, apiDefault = null) => {
      const next = pickPythonRuntimeId(items, preferred || loadRuntimeId(), {
        defaultRuntimeId: apiDefault,
      })
      if (next) {
        setRuntimeId(next)
        saveRuntimeId(next)
      }
      return next
    },
    [],
  )

  const bootstrap = useCallback(async () => {
    setConnection('checking')
    setLoadError('')
    setServiceMessage('')
    setRuntimesLoaded(false)
    try {
      const health = await getHealth()
      setConnection('online')
      if (health?.judge0_status && health.judge0_status !== 'healthy') {
        setServiceMessage(
          'Judge0 (multi-language / Python Standard) is unavailable. Python Enhanced may still work.',
        )
      }
    } catch {
      setConnection('offline')
    }

    const [langsResult, runtimeResult] = await Promise.allSettled([
      getLanguages(),
      getRuntimes(),
    ])

    let sorted = []
    if (langsResult.status === 'fulfilled' && Array.isArray(langsResult.value)) {
      sorted = [...langsResult.value].sort((a, b) => a.name.localeCompare(b.name))
      setLanguages(sorted)
    } else {
      setLoadError(
        langsResult.reason?.message ||
          'Failed to load languages from the backend. Start the FastAPI server and refresh.',
      )
    }

    const runtimePayload =
      runtimeResult.status === 'fulfilled' ? runtimeResult.value : null
    if (runtimeResult.status === 'rejected') {
      setServiceMessage(
        (prev) =>
          prev ||
          runtimeResult.reason?.message ||
          'Failed to load runtimes. Python execution is blocked until runtimes are available.',
      )
      setRuntimes([])
      setRuntimesLoaded(true)
    } else if (runtimePayload?.items?.length) {
      setRuntimes(runtimePayload.items)
      setDefaultRuntimeId(runtimePayload.default_runtime_id || null)
      setRuntimesLoaded(true)
      if (runtimePayload.service_message) {
        setServiceMessage(runtimePayload.service_message)
      }
    } else {
      setRuntimes([])
      setRuntimesLoaded(true)
    }

    const preferred =
      sorted.find((lang) => lang.id === languageId && lang.available !== false) ||
      sorted.find((lang) => /python/i.test(lang.name) && lang.available !== false) ||
      sorted.find((lang) => lang.available !== false) ||
      sorted.find((lang) => /python/i.test(lang.name)) ||
      sorted[0]

    if (preferred) {
      const stored = loadCode(preferred.id)
      setLanguageId(preferred.id)
      setCode(stored ?? getStarterTemplate(preferred.name))
      if (/python/i.test(preferred.name || '') && runtimePayload?.items?.length) {
        syncPythonRuntime(
          runtimePayload.items,
          loadRuntimeId(),
          runtimePayload.default_runtime_id,
        )
      }
    } else if (runtimePayload?.items?.length) {
      syncPythonRuntime(
        runtimePayload.items,
        loadRuntimeId(),
        runtimePayload.default_runtime_id,
      )
    }

    if (langsResult.status === 'rejected' && runtimeResult.status === 'rejected') {
      setConnection('offline')
    }
  }, [languageId, syncPythonRuntime])

  useEffect(() => {
    bootstrap()
    const timer = setInterval(async () => {
      try {
        await getHealth()
        setConnection('online')
      } catch {
        setConnection('offline')
      }
    }, 30000)
    return () => clearInterval(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (!/python/i.test(selectedLanguage?.name || '')) {
      setProjectId(null)
      return undefined
    }
    let alive = true
    ;(async () => {
      try {
        const projects = await listProjects()
        let current = projects.items?.[0]
        const preferredRuntime = pickPythonRuntimeId(
          runtimes,
          loadRuntimeId(),
          { defaultRuntimeId },
        )
        const preferredVersion =
          (runtimes || []).find((r) => r.id === preferredRuntime)?.python_version ||
          '3.11.11'
        if (!current) {
          current = await createProject({
            name: 'Code Studio Project',
            description: 'Auto-created for IntelliSense and packages',
            source_code: code || null,
            python_version: preferredVersion,
          })
        } else {
          const patch = {}
          if (code) patch.source_code = code
          if (preferredVersion && current.python_version !== preferredVersion) {
            patch.python_version = preferredVersion
          }
          if (Object.keys(patch).length) {
            current = await updateProject(current.id, patch)
          }
        }
        if (alive) setProjectId(current.id)
      } catch {
        if (alive) setProjectId(null)
      }
    })()
    return () => {
      alive = false
    }
    // Only re-bind when language changes; source sync happens via LSP didChange
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedLanguage?.name])

  const handleLanguageChange = (lang) => {
    if (languageId != null) {
      saveCode(languageId, code)
    }
    const stored = loadCode(lang.id)
    setLanguageId(lang.id)
    setCode(stored ?? getStarterTemplate(lang.name))
    setResult(null)
    setErrorMessage('')
    if (/python/i.test(lang.name || '')) {
      syncPythonRuntime(runtimes, loadRuntimeId(), defaultRuntimeId)
    }
  }

  const handleRuntimeChange = (nextId) => {
    const item = runtimes.find((r) => r.id === nextId)
    if (item && item.available === false) {
      setErrorMessage(item.unavailable_reason || 'That runtime is currently unavailable.')
      return
    }
    setRuntimeId(nextId)
    saveRuntimeId(nextId)
    // Keep project analysis pythonVersion aligned with the selected execution runtime.
    if (projectId && item?.python_version) {
      updateProject(projectId, { python_version: item.python_version }).catch(() => {})
    }
  }

  // Override stale saved runtime whenever catalogue says it is unavailable.
  useEffect(() => {
    if (!runtimesLoaded || !runtimes.length) return
    if (!/python/i.test(selectedLanguage?.name || '')) return
    const next = pickPythonRuntimeId(runtimes, runtimeId, {
      defaultRuntimeId,
    })
    if (next && next !== runtimeId) {
      setRuntimeId(next)
      saveRuntimeId(next)
    }
  }, [runtimes, runtimesLoaded, selectedLanguage, runtimeId, defaultRuntimeId])

  const effectivePythonRuntimeId = useMemo(() => {
    if (!/python/i.test(selectedLanguage?.name || '')) return null
    return pickPythonRuntimeId(runtimes, runtimeId, { defaultRuntimeId })
  }, [selectedLanguage, runtimes, runtimeId, defaultRuntimeId])

  const languageExecutable = useMemo(() => {
    if (!selectedLanguage) return false
    const isPython = /python/i.test(selectedLanguage.name || '')
    if (isPython) {
      if (!runtimesLoaded || !runtimes.length) return false
      return Boolean(effectivePythonRuntimeId)
    }
    return selectedLanguage.available !== false
  }, [
    selectedLanguage,
    runtimes,
    runtimesLoaded,
    effectivePythonRuntimeId,
  ])

  const handleRun = useCallback(async () => {
    if (!selectedLanguage || isRunning) return

    const isPython = /python/i.test(selectedLanguage.name || '')
    const resolvedRuntimeId = isPython
      ? pickPythonRuntimeId(runtimes, runtimeId, { defaultRuntimeId })
      : null

    if (isPython && !resolvedRuntimeId) {
      setErrorMessage(
        serviceMessage ||
          'No compatible Python runtime is available (Judge0 offline and Enhanced unreachable).',
      )
      return
    }

    if (!isPython && selectedLanguage.available === false) {
      setErrorMessage(
        selectedLanguage.unavailable_reason ||
          serviceMessage ||
          'Selected language is currently unavailable.',
      )
      return
    }

    if (isPython && resolvedRuntimeId !== runtimeId) {
      setRuntimeId(resolvedRuntimeId)
      saveRuntimeId(resolvedRuntimeId)
    }

    const usesInput = /\binput\s*\(/.test(code)
    if (usesInput && !stdin.trim()) {
      setErrorMessage(
        'Your code calls input(), but Standard Input is empty. Type values in the Standard Input panel (right side), then run again.',
      )
      setResult(null)
      return
    }

    setIsRunning(true)
    setErrorMessage('')
    setResult(null)

    try {
      const data = await executeCode({
        languageId: selectedLanguage.id,
        sourceCode: code,
        stdin,
        runtimeId: isPython ? resolvedRuntimeId : null,
        projectId:
          isPython && resolvedRuntimeId === 'python-enhanced' ? projectId : null,
      })
      setResult(data)
      setConnection('online')
    } catch (error) {
      const status = error.status
      let message = error.message || 'Execution failed'
      if (status === 503 || /unavailable|failed to connect/i.test(message)) {
        message =
          'Execution engine unavailable (Judge0). Python Enhanced may still work if selected. ' +
          'On EC2, start Judge0 CE on 127.0.0.1:2358 and set JUDGE0_DOCKER_URL=http://host.docker.internal:2358. ' +
          message
      } else if (status === 400 && /runtime|language/i.test(message)) {
        message = `Invalid language or runtime configuration: ${message}`
      }
      setErrorMessage(message)
      if (!status || status >= 500) {
        setConnection('offline')
      }
    } finally {
      setIsRunning(false)
    }
  }, [
    selectedLanguage,
    isRunning,
    code,
    stdin,
    runtimeId,
    projectId,
    runtimes,
    defaultRuntimeId,
    serviceMessage,
  ])

  useEffect(() => {
    const onKeyDown = (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
        event.preventDefault()
        handleRun()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [handleRun])

  useEffect(() => {
    const onMove = (event) => {
      if (!dragKind.current) return
      if (dragKind.current === 'row' && shellRef.current) {
        const rect = shellRef.current.getBoundingClientRect()
        const next = rect.bottom - event.clientY
        setBottomHeight(Math.min(Math.max(next, 160), Math.floor(rect.height * 0.65)))
      }
      if (dragKind.current === 'col' && editorPaneRef.current) {
        const rect = editorPaneRef.current.getBoundingClientRect()
        const ratio = ((event.clientX - rect.left) / rect.width) * 100
        setInputWidth(Math.min(Math.max(100 - ratio, 24), 55))
      }
    }
    const onUp = () => {
      dragKind.current = null
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
    }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [])

  const startRowDrag = () => {
    dragKind.current = 'row'
    document.body.style.cursor = 'row-resize'
    document.body.style.userSelect = 'none'
  }

  const startColDrag = () => {
    dragKind.current = 'col'
    document.body.style.cursor = 'col-resize'
    document.body.style.userSelect = 'none'
  }

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code)
    } catch {
      setErrorMessage('Unable to copy code to clipboard.')
    }
  }

  const handleReset = () => {
    if (!selectedLanguage) return
    const template = getStarterTemplate(selectedLanguage.name)
    setCode(template)
    saveCode(selectedLanguage.id, template)
  }

  const handleDownload = () => {
    const blob = new Blob([code], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `btccode-studio.${extensionFor(monacoLanguage)}`
    anchor.click()
    URL.revokeObjectURL(url)
  }

  const handleClearOutput = () => {
    setResult(null)
    setErrorMessage('')
  }

  const toggleFullscreen = async () => {
    const node = editorPaneRef.current
    if (!node) return
    try {
      if (!document.fullscreenElement) {
        await node.requestFullscreen()
        setIsFullscreen(true)
      } else {
        await document.exitFullscreen()
        setIsFullscreen(false)
      }
    } catch {
      setIsFullscreen((value) => !value)
    }
  }

  useEffect(() => {
    const onFsChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement))
    }
    document.addEventListener('fullscreenchange', onFsChange)
    return () => document.removeEventListener('fullscreenchange', onFsChange)
  }, [])

  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark'
    setTheme(next)
    themeContext?.setTheme?.(next)
  }

  return (
    <div
      className={`flex min-h-0 flex-col bg-[var(--bg)] text-[var(--text)] ${
        embedded
          ? 'h-full min-h-0 overflow-hidden rounded-2xl border border-[var(--border)]'
          : 'h-full'
      }`}
    >
      {!embedded && (
        <Header
          theme={theme}
          onToggleTheme={toggleTheme}
          connection={connection}
        />
      )}

      <div className="flex shrink-0 flex-wrap items-center gap-2 border-b border-[var(--border)] bg-[var(--card)] px-3 py-2">
        <LanguageSelector
          languages={languages}
          selectedId={languageId}
          onChange={handleLanguageChange}
          disabled={isRunning}
        />
        <div className="muted hidden text-xs lg:block">
          Results come directly from the FastAPI backend — no mocked output.
        </div>
        {embedded && (
          <div className="ml-auto text-xs text-[var(--muted)]">
            API: {connection === 'online' ? 'Connected' : connection === 'checking' ? 'Checking…' : 'Offline'}
          </div>
        )}
      </div>

      {loadError && (
        <div className="shrink-0 border-b border-[color-mix(in_srgb,var(--color-danger)_35%,var(--color-line))] bg-[color-mix(in_srgb,var(--color-danger)_10%,var(--color-panel))] px-3 py-2 text-sm text-[var(--color-danger)]">
          {loadError}
        </div>
      )}
      {!loadError && serviceMessage && (
        <div className="shrink-0 border-b border-[color-mix(in_srgb,var(--color-warning)_35%,var(--color-line))] bg-[color-mix(in_srgb,var(--color-warning)_12%,var(--color-panel))] px-3 py-2 text-sm text-[var(--color-warning)]">
          {serviceMessage}
        </div>
      )}

      <div ref={shellRef} className="flex min-h-0 flex-1 flex-col overflow-hidden">
        <div
          ref={editorPaneRef}
          className={`flex min-h-0 flex-1 flex-col overflow-hidden border-b border-[var(--color-line)] bg-[var(--color-panel)] ${
            isFullscreen ? 'fixed inset-0 z-50' : ''
          }`}
        >
          <EditorToolbar
            onRun={handleRun}
            onCopy={handleCopy}
            onReset={handleReset}
            onDownload={handleDownload}
            onClearOutput={handleClearOutput}
            onToggleFullscreen={toggleFullscreen}
            onOpenPackages={() => setPackagesOpen(true)}
            showPackages={/python/i.test(selectedLanguage?.name || '')}
            showRuntime={/python/i.test(selectedLanguage?.name || '')}
            runtimeId={effectivePythonRuntimeId || runtimeId}
            runtimes={runtimes}
            onRuntimeChange={handleRuntimeChange}
            isFullscreen={isFullscreen}
            isRunning={isRunning}
            fontSize={fontSize}
            onFontSizeChange={setFontSize}
            canRun={Boolean(selectedLanguage) && languageExecutable}
          />

          <div className="flex min-h-0 flex-1 flex-col overflow-hidden lg:flex-row">
            <div className="relative flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
              <div className="relative min-h-0 flex-1 overflow-hidden">
                <CodeEditor
                  value={code}
                  onChange={setCode}
                  language={monacoLanguage}
                  theme={theme}
                  fontSize={fontSize}
                  readOnly={isRunning}
                  intelliSenseEnabled={/python/i.test(selectedLanguage?.name || '')}
                  projectId={projectId}
                  onDiagnosticsChange={setDiagnostics}
                  onLspStatusChange={setLspStatus}
                />
              </div>
              {/python/i.test(selectedLanguage?.name || '') && showProblems && (
                <div className="h-28 shrink-0">
                  <ProblemsPanel
                    diagnostics={diagnostics}
                    onNavigate={(line, column) => {
                      const editor = editorNavRef.current
                      // navigation handled via monaco markers click; keep for future wire
                      void line
                      void column
                      void editor
                    }}
                  />
                </div>
              )}
            </div>

            <div
              className="resize-handle-col hidden shrink-0 lg:block"
              onMouseDown={startColDrag}
              role="separator"
              aria-orientation="vertical"
              aria-label="Resize input panel"
            />

            <div
              className="relative min-h-[140px] shrink-0 overflow-hidden border-t border-[var(--color-line)] lg:min-h-0 lg:border-l lg:border-t-0"
              style={{ flexBasis: `${inputWidth}%`, flexGrow: 0, flexShrink: 0 }}
            >
              <InputPanel value={stdin} onChange={setStdin} disabled={isRunning} />
            </div>
          </div>
        </div>

        {!isFullscreen && (
          <>
            <div
              className="resize-handle shrink-0"
              onMouseDown={startRowDrag}
              role="separator"
              aria-orientation="horizontal"
              aria-label="Resize output panel"
            />

            <div
              className="panel-surface flex shrink-0 flex-col overflow-hidden border-t border-[var(--border)] bg-[var(--card)]"
              style={{ height: bottomHeight }}
            >
              <div className="shrink-0 border-b border-[var(--color-line)] px-3 py-2">
                <ExecutionStats result={result} />
              </div>
              <div className="min-h-0 flex-1 overflow-hidden">
                <OutputPanel
                  result={result}
                  errorMessage={errorMessage}
                  isRunning={isRunning}
                />
              </div>
            </div>
          </>
        )}
      </div>

      <StatusBar
        languageName={selectedLanguage?.name}
        monacoLanguage={monacoLanguage}
        connection={connection}
        lspStatus={/python/i.test(selectedLanguage?.name || '') ? lspStatus : null}
        runtimeLabel={
          /python/i.test(selectedLanguage?.name || '')
            ? formatRuntimeLabel(runtimes, effectivePythonRuntimeId || runtimeId)
            : null
        }
      />

      <PackageManagerDrawer
        open={packagesOpen}
        onClose={() => setPackagesOpen(false)}
        sourceCode={code}
        languageName={selectedLanguage?.name}
        projectId={projectId}
        onProjectChange={(project) => {
          if (project?.id) setProjectId(project.id)
        }}
        onPackagesChanged={async (project) => {
          if (!project?.id) return
          try {
            const result = await refreshAnalysisEnv(project.id)
            window.dispatchEvent(
              new CustomEvent('btccode:packages-changed', {
                detail: {
                  projectId: project.id,
                  reconnect: result?.reconnect_lsp_recommended !== false,
                  ok: result?.ok !== false,
                },
              }),
            )
          } catch {
            // Analysis env refresh is best-effort; Package Manager can retry.
          }
        }}
      />
    </div>
  )
}
