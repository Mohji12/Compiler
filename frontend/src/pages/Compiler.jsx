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
  loadStdin,
  loadTheme,
  saveCode,
  saveFontSize,
  saveLanguageId,
  saveStdin,
  saveTheme,
} from '../utils/storage'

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
  const [runtimeId, setRuntimeId] = useState('python-standard')
  const [runtimes, setRuntimes] = useState([])
  const [serviceMessage, setServiceMessage] = useState('')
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

  const applyRuntimeSelection = useCallback((runtimePayload, preferredLangIsPython) => {
    if (!runtimePayload?.items?.length) return
    setRuntimes(runtimePayload.items)
    if (runtimePayload.service_message) {
      setServiceMessage(runtimePayload.service_message)
    }
    const standard = runtimePayload.items.find((r) => r.id === 'python-standard')
    const enhanced = runtimePayload.items.find((r) => r.id === 'python-enhanced')
    const defaultId = runtimePayload.default_runtime_id
    if (preferredLangIsPython) {
      if (enhanced?.available && (!standard?.available || defaultId === 'python-enhanced')) {
        setRuntimeId('python-enhanced')
      } else if (standard?.available) {
        setRuntimeId('python-standard')
      } else if (enhanced?.available) {
        setRuntimeId('python-enhanced')
      }
    }
  }, [])

  const bootstrap = useCallback(async () => {
    setConnection('checking')
    setLoadError('')
    setServiceMessage('')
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
    if (runtimePayload?.service_message) {
      setServiceMessage(runtimePayload.service_message)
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
      applyRuntimeSelection(runtimePayload, /python/i.test(preferred.name || ''))
    } else if (runtimePayload) {
      applyRuntimeSelection(runtimePayload, true)
    }

    if (langsResult.status === 'rejected' && runtimeResult.status === 'rejected') {
      setConnection('offline')
    }
  }, [languageId, applyRuntimeSelection])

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
        if (!current) {
          current = await createProject({
            name: 'Code Studio Project',
            description: 'Auto-created for IntelliSense and packages',
            source_code: code || null,
          })
        } else if (code) {
          current = await updateProject(current.id, { source_code: code })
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
      const standard = runtimes.find((r) => r.id === 'python-standard')
      const enhanced = runtimes.find((r) => r.id === 'python-enhanced')
      if (enhanced?.available && !standard?.available) {
        setRuntimeId('python-enhanced')
      } else if (standard?.available && runtimeId === 'python-enhanced' && !enhanced?.available) {
        setRuntimeId('python-standard')
      }
    }
  }

  const languageExecutable = useMemo(() => {
    if (!selectedLanguage) return false
    if (selectedLanguage.available === false) {
      const isPython = /python/i.test(selectedLanguage.name || '')
      const enhancedOk = runtimes.some(
        (r) => r.id === 'python-enhanced' && r.available,
      )
      return isPython && enhancedOk && runtimeId === 'python-enhanced'
    }
    if (/python/i.test(selectedLanguage.name || '')) {
      const rt = runtimes.find((r) => r.id === runtimeId)
      if (rt && rt.available === false) return false
    }
    return true
  }, [selectedLanguage, runtimes, runtimeId])

  const handleRun = useCallback(async () => {
    if (!selectedLanguage || isRunning) return

    if (!languageExecutable) {
      setErrorMessage(
        selectedLanguage.unavailable_reason ||
          serviceMessage ||
          'Selected language/runtime is currently unavailable.',
      )
      return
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
      const isPython = /python/i.test(selectedLanguage.name || '')
      const data = await executeCode({
        languageId: selectedLanguage.id,
        sourceCode: code,
        stdin,
        runtimeId: isPython ? runtimeId : null,
        projectId: isPython && runtimeId === 'python-enhanced' ? projectId : null,
      })
      setResult(data)
      setConnection('online')
    } catch (error) {
      setErrorMessage(error.message || 'Execution failed')
      if (!error.status || error.status >= 500) {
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
    languageExecutable,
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
            runtimeId={runtimeId}
            runtimes={runtimes}
            onRuntimeChange={setRuntimeId}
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
            ? runtimes.find((r) => r.id === runtimeId)?.name || runtimeId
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
            await refreshAnalysisEnv(project.id)
          } catch {
            // Analysis env refresh is best-effort; IntelliSense reconnect picks up later
          }
        }}
      />
    </div>
  )
}
