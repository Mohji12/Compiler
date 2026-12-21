import { useEffect, useRef, useState } from 'react'
import { PyrightLspSession, sanitizeMarkdown } from '../services/lspClient'

const COMPLETION_KIND_MAP = {
  1: 17, // Text
  2: 0, // Method
  3: 1, // Function
  4: 2, // Constructor
  5: 3, // Field
  6: 4, // Variable
  7: 5, // Class
  8: 6, // Interface
  9: 7, // Module
  10: 8, // Property
  14: 9, // Keyword
  16: 3, // EnumMember ~ Field
}

function toMonacoRange(monaco, range) {
  if (!range) return undefined
  return new monaco.Range(
    range.start.line + 1,
    range.start.character + 1,
    range.end.line + 1,
    range.end.character + 1,
  )
}

export default function usePyrightIntelliSense({
  editor,
  monaco,
  enabled,
  language,
  projectId,
  value,
  ticketProvider,
}) {
  const sessionRef = useRef(null)
  const disposablesRef = useRef([])
  const debounceRef = useRef(null)
  const [status, setStatus] = useState('disconnected')
  const [diagnostics, setDiagnostics] = useState([])

  useEffect(() => {
    if (!editor || !monaco || !enabled || language !== 'python' || (!projectId && !ticketProvider)) {
      setStatus(enabled ? (projectId || ticketProvider ? 'disconnected' : 'unavailable') : 'disconnected')
      return undefined
    }

    let cancelled = false
    const session = new PyrightLspSession()
    sessionRef.current = session
    session.onStatus = (next) => {
      if (!cancelled) setStatus(next)
    }
    session.onDisconnected = (code) => {
      if (cancelled || code === 4401) return
      if (session._reconnectAttempts >= 1) return
      session._reconnectAttempts += 1
      setTimeout(async () => {
        if (cancelled) return
        try {
          await session.connect({ projectId, ticketProvider })
          if (cancelled) return
          const text = editor.getModel()?.getValue() ?? value ?? ''
          session.openDocument(text)
          setStatus('ready')
        } catch {
          if (!cancelled) setStatus('unavailable')
        }
      }, 800)
    }
    session.onDiagnostics = (params) => {
      if (cancelled) return
      const items = (params?.diagnostics || []).map((d) => ({
        severity: d.severity, // 1 error, 2 warning, 3 info, 4 hint
        message: d.message,
        line: (d.range?.start?.line ?? 0) + 1,
        column: (d.range?.start?.character ?? 0) + 1,
        endLine: (d.range?.end?.line ?? 0) + 1,
        endColumn: (d.range?.end?.character ?? 0) + 1,
        source: d.source || 'pyright',
      }))
      setDiagnostics(items)
      monaco.editor.setModelMarkers(
        editor.getModel(),
        'pyright',
        items.map((d) => ({
          severity:
            d.severity === 1
              ? monaco.MarkerSeverity.Error
              : d.severity === 2
                ? monaco.MarkerSeverity.Warning
                : monaco.MarkerSeverity.Info,
          message: d.message,
          startLineNumber: d.line,
          startColumn: d.column,
          endLineNumber: d.endLine,
          endColumn: d.endColumn,
        })),
      )
    }

    let pendingPackageReconnect = false
    let lastTypedAt = 0
    const TYPING_GUARD_MS = 800

    const reconnectForPackages = async () => {
      if (cancelled) return
      const live = sessionRef.current
      if (!live) return
      setStatus('indexing packages')
      const text = editor.getModel()?.getValue() ?? value ?? ''
      try {
        live.dispose()
        const next = new PyrightLspSession()
        sessionRef.current = next
        next.onStatus = (s) => {
          if (!cancelled) setStatus(s)
        }
        next.onDiagnostics = session.onDiagnostics
        next.onDisconnected = session.onDisconnected
        await next.connect({ projectId, ticketProvider })
        if (cancelled) return
        next.openDocument(text)
        registerProviders()
        setStatus('ready')
      } catch {
        if (!cancelled) setStatus('unavailable')
      }
    }

    ;(async () => {
      try {
        await session.connect({ projectId, ticketProvider })
        if (cancelled) return
        // Prefer live Monaco buffer over possibly-stale React value.
        const initial = editor.getModel()?.getValue() ?? value ?? ''
        session.openDocument(initial)
        registerProviders()
        setStatus('ready')
      } catch (err) {
        if (!cancelled) setStatus('unavailable')
        console.warn('[IntelliSense]', err.message)
      }
    })()

    function registerProviders() {
      disposablesRef.current.forEach((d) => d.dispose())
      disposablesRef.current = []

      // Keep Pyright in lockstep with Monaco (not only debounced React value).
      const model = editor.getModel()
      if (model) {
        disposablesRef.current.push(
          model.onDidChangeContent(() => {
            lastTypedAt = Date.now()
            const live = sessionRef.current
            if (!live?.ready) return
            if (debounceRef.current) clearTimeout(debounceRef.current)
            debounceRef.current = setTimeout(() => {
              live.syncDocument(model.getValue())
              setStatus('ready')
              if (pendingPackageReconnect) {
                pendingPackageReconnect = false
                void reconnectForPackages()
              }
            }, 120)
          }),
        )
      }

      disposablesRef.current.push(
        monaco.languages.registerCompletionItemProvider('python', {
          triggerCharacters: ['.', '"', "'"],
          provideCompletionItems: async (model, position, context) => {
            const live = sessionRef.current
            if (!live?.ready) return { suggestions: [] }
            try {
              // Flush Monaco→Pyright before completion so position matches text.
              // Without this, trigger-on-`.` races the debounced didChange and
              // Pyright returns items=0 in ~2ms (EC2 Phase 15.16 evidence).
              live.syncDocument(model.getValue())
              const trigger =
                context?.triggerCharacter ||
                model.getValueInRange({
                  startLineNumber: position.lineNumber,
                  startColumn: Math.max(1, position.column - 1),
                  endLineNumber: position.lineNumber,
                  endColumn: position.column,
                })
              const items = await live.completion(
                { line: position.lineNumber - 1, character: position.column - 1 },
                trigger,
                { timeoutMs: 12000 },
              )
              const word = model.getWordUntilPosition(position)
              const range = {
                startLineNumber: position.lineNumber,
                endLineNumber: position.lineNumber,
                startColumn: word.startColumn,
                endColumn: word.endColumn,
              }
              return {
                suggestions: items.map((item) => ({
                  label: item.label,
                  kind: COMPLETION_KIND_MAP[item.kind] ?? monaco.languages.CompletionItemKind.Text,
                  insertText: item.insertText || item.label,
                  detail: item.detail,
                  documentation: sanitizeMarkdown(item.documentation),
                  range: item.textEdit?.range
                    ? toMonacoRange(monaco, item.textEdit.range)
                    : range,
                  sortText: item.sortText,
                  additionalTextEdits: (item.additionalTextEdits || [])
                    .map((edit) => {
                      const rng = toMonacoRange(monaco, edit.range)
                      if (!rng) return null
                      return { range: rng, text: edit.newText || '' }
                    })
                    .filter(Boolean),
                })),
              }
            } catch (err) {
              const message = err?.message || 'IntelliSense request failed'
              console.warn('[IntelliSense] completion failed:', message)
              // Empty result ends Monaco "Loading…" — never invent fake suggestions.
              return { suggestions: [] }
            }
          },
        }),
      )

      disposablesRef.current.push(
        monaco.languages.registerHoverProvider('python', {
          provideHover: async (model, position) => {
            const live = sessionRef.current
            if (!live?.ready) return null
            try {
              live.syncDocument(model.getValue())
              const result = await live.hover({
                line: position.lineNumber - 1,
                character: position.column - 1,
              })
              if (!result?.contents) return null
              return {
                range: toMonacoRange(monaco, result.range),
                contents: [{ value: sanitizeMarkdown(result.contents) }],
              }
            } catch {
              return null
            }
          },
        }),
      )

      disposablesRef.current.push(
        monaco.languages.registerSignatureHelpProvider('python', {
          signatureHelpTriggerCharacters: ['(', ','],
          signatureHelpRetriggerCharacters: [','],
          provideSignatureHelp: async (model, position) => {
            const live = sessionRef.current
            if (!live?.ready) return null
            try {
              live.syncDocument(model.getValue())
              const result = await live.signatureHelp({
                line: position.lineNumber - 1,
                character: position.column - 1,
              })
              if (!result?.signatures?.length) return null
              return {
                value: {
                  signatures: result.signatures.map((sig) => ({
                    label: sig.label,
                    documentation: sanitizeMarkdown(sig.documentation),
                    parameters: (sig.parameters || []).map((p) => ({
                      label: p.label,
                      documentation: sanitizeMarkdown(p.documentation),
                    })),
                  })),
                  activeSignature: result.activeSignature || 0,
                  activeParameter: result.activeParameter || 0,
                },
                dispose: () => {},
              }
            } catch {
              return null
            }
          },
        }),
      )

      disposablesRef.current.push(
        monaco.languages.registerDefinitionProvider('python', {
          provideDefinition: async (model, position) => {
            const live = sessionRef.current
            if (!live?.ready) return null
            try {
              live.syncDocument(model.getValue())
              const result = await live.definition({
                line: position.lineNumber - 1,
                character: position.column - 1,
              })
              const locs = Array.isArray(result) ? result : result ? [result] : []
              return locs
                .map((loc) => {
                  const target = loc.range || loc.targetRange
                  if (!target) return null
                  return {
                    uri: model.uri,
                    range: toMonacoRange(monaco, target),
                  }
                })
                .filter(Boolean)
            } catch {
              return null
            }
          },
        }),
      )
    }

    const onUnauthorized = () => {
      sessionRef.current?.dispose()
      if (!cancelled) setStatus('unauthorized')
    }
    const onPackagesChanged = (event) => {
      if (cancelled) return
      if (event?.detail?.projectId && event.detail.projectId !== projectId) return
      // Never tear down Pyright mid-keystroke — defer until typing debounce settles.
      if (Date.now() - lastTypedAt < TYPING_GUARD_MS || debounceRef.current) {
        pendingPackageReconnect = true
        return
      }
      void reconnectForPackages()
    }
    window.addEventListener('btccode:unauthorized', onUnauthorized)
    window.addEventListener('btccode:packages-changed', onPackagesChanged)

    return () => {
      cancelled = true
      window.removeEventListener('btccode:unauthorized', onUnauthorized)
      window.removeEventListener('btccode:packages-changed', onPackagesChanged)
      if (debounceRef.current) clearTimeout(debounceRef.current)
      disposablesRef.current.forEach((d) => d.dispose())
      disposablesRef.current = []
      sessionRef.current?.dispose()
      sessionRef.current = null
      monaco.editor.setModelMarkers(editor.getModel(), 'pyright', [])
    }
  }, [editor, monaco, enabled, language, projectId, ticketProvider])

  useEffect(() => {
    const session = sessionRef.current
    if (!session?.ready) return undefined
    // Prefer Monaco model; fall back to React value when model is unavailable.
    const text = editor?.getModel()?.getValue() ?? value ?? ''
    if (debounceRef.current) clearTimeout(debounceRef.current)
    debounceRef.current = setTimeout(() => {
      session.syncDocument(text)
      setStatus('ready')
    }, 120)
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current)
    }
  }, [value, editor])

  return { status, diagnostics, sessionRef }
}
