import { useEffect } from 'react'
import type { editor, languages } from 'monaco-editor'
import type { BTCCodeClient } from '@btccode/sdk'

/**
 * Registers Monaco providers backed by REST IntelliSense endpoints.
 * Prefer WebSocket LSP in the main studio; REST is safer for embeds/proxies.
 */
export function useRestIntelliSense(opts: {
  monaco: typeof import('monaco-editor') | null
  editor: editor.IStandaloneCodeEditor | null
  client: BTCCodeClient
  enabled: boolean
  language: string
  projectId?: number | null
}) {
  const { monaco, editor: ed, client, enabled, language, projectId } = opts

  useEffect(() => {
    if (!monaco || !ed || !enabled || !projectId || language !== 'python') return undefined

    const disposables: Array<{ dispose: () => void }> = []

    disposables.push(
      monaco.languages.registerCompletionItemProvider('python', {
        triggerCharacters: ['.'],
        provideCompletionItems: async (model, position) => {
          try {
            const result = await client.completions({
              project_id: projectId,
              source_code: model.getValue(),
              line: position.lineNumber - 1,
              character: position.column - 1,
              filename: 'main.py',
              language: 'python',
            })
            const word = model.getWordUntilPosition(position)
            const range = {
              startLineNumber: position.lineNumber,
              endLineNumber: position.lineNumber,
              startColumn: word.startColumn,
              endColumn: word.endColumn,
            }
            return {
              suggestions: (result.items || []).map((item) => ({
                label: item.label,
                kind: monaco.languages.CompletionItemKind.Function,
                insertText: item.insert_text || item.label,
                detail: item.detail || undefined,
                documentation: item.documentation || undefined,
                range,
              })),
            }
          } catch {
            return { suggestions: [] }
          }
        },
      }),
    )

    disposables.push(
      monaco.languages.registerHoverProvider('python', {
        provideHover: async (model, position) => {
          try {
            const result = await client.hover({
              project_id: projectId,
              source_code: model.getValue(),
              line: position.lineNumber - 1,
              character: position.column - 1,
            })
            if (!result.contents) return null
            return { contents: [{ value: String(result.contents) }] }
          } catch {
            return null
          }
        },
      }),
    )

    disposables.push(
      monaco.languages.registerSignatureHelpProvider('python', {
        signatureHelpTriggerCharacters: ['(', ','],
        provideSignatureHelp: async (model, position) => {
          try {
            const result = await client.signature({
              project_id: projectId,
              source_code: model.getValue(),
              line: position.lineNumber - 1,
              character: position.column - 1,
            })
            const signatures: languages.SignatureInformation[] = (result.signatures || []).map(
              (s) => ({
                label: s.label,
                documentation: s.documentation || undefined,
                parameters: (s.parameters || []).map((p) => ({
                  label: p.label,
                  documentation: p.documentation || undefined,
                })),
              }),
            )
            return {
              value: {
                signatures,
                activeSignature: result.active_signature || 0,
                activeParameter: result.active_parameter || 0,
              },
              dispose: () => undefined,
            }
          } catch {
            return null
          }
        },
      }),
    )

    let cancelled = false
    const refreshDiagnostics = async () => {
      try {
        const result = await client.diagnostics({
          project_id: projectId,
          source_code: ed.getValue(),
        })
        if (cancelled) return
        monaco.editor.setModelMarkers(
          ed.getModel()!,
          'btccode-pyright',
          (result.diagnostics || []).map((d) => ({
            severity:
              d.severity === 1
                ? monaco.MarkerSeverity.Error
                : d.severity === 2
                  ? monaco.MarkerSeverity.Warning
                  : monaco.MarkerSeverity.Info,
            message: d.message,
            startLineNumber: d.line,
            startColumn: d.column,
            endLineNumber: d.end_line || d.line,
            endColumn: d.end_column || d.column + 1,
          })),
        )
      } catch {
        /* ignore */
      }
    }

    const sub = ed.onDidChangeModelContent(() => {
      window.clearTimeout((ed as unknown as { __diagTimer?: number }).__diagTimer)
      ;(ed as unknown as { __diagTimer?: number }).__diagTimer = window.setTimeout(
        refreshDiagnostics,
        700,
      )
    })
    disposables.push(sub)
    void refreshDiagnostics()

    return () => {
      cancelled = true
      disposables.forEach((d) => d.dispose())
    }
  }, [monaco, ed, client, enabled, language, projectId])
}
