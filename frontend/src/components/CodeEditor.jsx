import Editor, { useMonaco } from '@monaco-editor/react'
import { LoaderCircle } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import usePyrightIntelliSense from '../hooks/usePyrightIntelliSense'

export default function CodeEditor({
  value,
  onChange,
  language,
  theme,
  fontSize,
  readOnly = false,
  intelliSenseEnabled = true,
  projectId = null,
  onDiagnosticsChange,
  onLspStatusChange,
}) {
  const hostRef = useRef(null)
  const editorRef = useRef(null)
  const monacoApi = useMonaco()
  const [editorInstance, setEditorInstance] = useState(null)

  const { status, diagnostics } = usePyrightIntelliSense({
    editor: editorInstance,
    monaco: monacoApi,
    enabled: intelliSenseEnabled,
    language,
    projectId,
    value,
  })

  useEffect(() => {
    onLspStatusChange?.(status)
  }, [status, onLspStatusChange])

  useEffect(() => {
    onDiagnosticsChange?.(diagnostics)
  }, [diagnostics, onDiagnosticsChange])

  useEffect(() => {
    const node = hostRef.current
    if (!node || typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(() => {
      editorRef.current?.layout()
    })
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  return (
    <div
      ref={hostRef}
      className="absolute inset-0 overflow-hidden bg-[var(--color-panel)]"
    >
      <Editor
        height="100%"
        width="100%"
        language={language}
        theme={theme === 'dark' ? 'vs-dark' : 'light'}
        value={value}
        onChange={(next) => onChange(next ?? '')}
        onMount={(editor) => {
          editorRef.current = editor
          setEditorInstance(editor)
          editor.layout()
        }}
        loading={
          <div className="flex h-full items-center justify-center gap-2 text-sm text-[var(--color-ink-muted)]">
            <LoaderCircle className="h-4 w-4 spin-slow" />
            Loading editor…
          </div>
        }
        options={{
          fontSize,
          fontFamily: "ui-monospace, 'Cascadia Code', 'Segoe UI Mono', Consolas, monospace",
          fontLigatures: true,
          minimap: { enabled: false },
          scrollBeyondLastLine: false,
          automaticLayout: true,
          tabSize: 2,
          insertSpaces: true,
          autoIndent: 'full',
          formatOnPaste: true,
          formatOnType: true,
          suggestOnTriggerCharacters: true,
          quickSuggestions: intelliSenseEnabled
            ? { other: true, comments: false, strings: false }
            : false,
          parameterHints: { enabled: intelliSenseEnabled },
          hover: { enabled: intelliSenseEnabled },
          wordBasedSuggestions: language === 'python' && intelliSenseEnabled ? 'off' : 'currentDocument',
          lineNumbers: 'on',
          renderLineHighlight: 'line',
          padding: { top: 12, bottom: 12 },
          readOnly,
          mouseWheelZoom: false,
          smoothScrolling: true,
          cursorBlinking: 'smooth',
          bracketPairColorization: { enabled: true },
        }}
      />
    </div>
  )
}
