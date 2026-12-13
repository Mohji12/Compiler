/**
 * Minimal JSON-RPC LSP client over WebSocket for Pyright.
 * Uses Monaco providers — real Pyright analysis, not hardcoded completions.
 */

import { getStoredToken } from './apiClient'
import apiClient, { toErrorMessage } from './apiClient'

let nextId = 1

export async function fetchLspStatus() {
  try {
    const { data } = await apiClient.get('/lsp/status')
    return data
  } catch (error) {
    throw Object.assign(new Error(toErrorMessage(error, 'LSP status unavailable')), {
      status: error?.response?.status,
    })
  }
}

export async function createLspTicket(projectId) {
  const { data } = await apiClient.post('/lsp/ticket', { project_id: projectId })
  return data
}

export async function refreshAnalysisEnv(projectId) {
  const { data } = await apiClient.post(`/lsp/projects/${projectId}/refresh`)
  return data
}

function wsUrl(path, ticket) {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const host = window.location.host
  return `${proto}//${host}${path}?ticket=${encodeURIComponent(ticket)}`
}

export class PyrightLspSession {
  constructor() {
    this.ws = null
    this.pending = new Map()
    this.handlers = new Map()
    this.rootUri = null
    this.documentUri = null
    this.extraPaths = []
    this.pythonPath = null
    this.sessionId = null
    this.ready = false
    this.status = 'disconnected'
    this.onStatus = null
    this.onDiagnostics = null
    this.documentVersion = 1
    this._lastSyncedText = null
    this._completionSeq = 0
    this._reconnectAttempts = 0
    this.onDisconnected = null
  }

  setStatus(next) {
    this.status = next
    this.onStatus?.(next)
  }

  on(method, handler) {
    this.handlers.set(method, handler)
  }

  async connect({ projectId }) {
    this.setStatus('connecting')
    const ticketInfo = await createLspTicket(projectId)
    if (!ticketInfo.pyright_available) {
      this.setStatus('unavailable')
      throw new Error('Pyright language server is not installed on the server')
    }

    await new Promise((resolve, reject) => {
      const socket = new WebSocket(wsUrl(ticketInfo.ws_path, ticketInfo.ticket))
      this.ws = socket
      socket.onopen = () => resolve()
      socket.onerror = () => reject(new Error('WebSocket connection failed'))
      socket.onclose = (event) => {
        this.ready = false
        this.setStatus('disconnected')
        if (event?.code === 4401) {
          this.setStatus('unauthorized')
        }
        this.onDisconnected?.(event?.code)
      }
      socket.onmessage = (event) => this._onMessage(event.data)
    })

    // Wait for session bootstrap from gateway — prefer server-provided documentUri
    // so completion URIs match gateway rewrites exactly.
    await new Promise((resolve) => {
      this.on('$/btccode/session', (params) => {
        this.sessionId = params.session_id
        this.rootUri = params.rootUri
        this.documentUri =
          params.documentUri ||
          `${String(params.rootUri || '').replace(/\/$/, '')}/main.py`
        this.extraPaths = Array.isArray(params.extraPaths) ? params.extraPaths : []
        this.pythonPath = params.pythonPath || null
        resolve()
      })
    })

    this.setStatus('indexing packages')
    // Keep initialize aligned with the working pyright --stdio diagnostic.
    // Do not advertise workspaceFolders — that capability stalls completion
    // after didOpen through the FastAPI gateway (see lsp.py + phase15_16 report).
    const init = await this.request('initialize', {
      processId: null,
      clientInfo: { name: 'btcCode Studio', version: '1.0.0' },
      rootUri: this.rootUri,
      capabilities: {
        textDocument: {
          synchronization: { didSave: true, dynamicRegistration: false },
          completion: {
            completionItem: {
              snippetSupport: false,
              documentationFormat: ['markdown', 'plaintext'],
            },
            contextSupport: true,
          },
          hover: { contentFormat: ['markdown', 'plaintext'] },
          signatureHelp: {
            signatureInformation: {
              documentationFormat: ['markdown', 'plaintext'],
              parameterInformation: { labelOffsetSupport: true },
            },
          },
          publishDiagnostics: { relatedInformation: true },
          definition: { linkSupport: true },
          references: {},
          rename: {},
          codeAction: { codeActionLiteralSupport: { codeActionKind: { valueSet: ['quickfix'] } } },
        },
      },
      initializationOptions: {
        extraPaths: this.extraPaths,
        autoSearchPaths: true,
        ...(this.pythonPath ? { pythonPath: this.pythonPath } : {}),
      },
    })

    this.notify('initialized', {})
    this.ready = true
    this.setStatus('ready')
    return init
  }

  _onMessage(raw) {
    let msg
    try {
      msg = JSON.parse(raw)
    } catch {
      return
    }
    if (msg.id != null && (msg.result !== undefined || msg.error !== undefined)) {
      const pending = this.pending.get(msg.id)
      if (pending) {
        this.pending.delete(msg.id)
        if (msg.error) pending.reject(new Error(msg.error.message || 'LSP error'))
        else pending.resolve(msg.result)
      }
      return
    }
    if (msg.method) {
      if (msg.method === 'textDocument/publishDiagnostics') {
        this.onDiagnostics?.(msg.params)
      }
      const handler = this.handlers.get(msg.method)
      handler?.(msg.params)
      // Respond to any server requests that reach the browser. Prefer correct
      // shapes — bare null for workspace/configuration can stall Pyright.
      // The gateway normally answers these itself; this is defense in depth.
      if (msg.id != null) {
        let result = null
        if (msg.method === 'workspace/configuration') {
          const items = msg.params?.items || []
          result = items.map((item) => {
            const section = item?.section || ''
            if (
              section === 'python.analysis.extraPaths' ||
              section === 'python.autoComplete.extraPaths'
            ) {
              return this.extraPaths || []
            }
            if (
              section === 'python.pythonPath' ||
              section === 'python.defaultInterpreterPath'
            ) {
              return this.pythonPath || null
            }
            if (section === 'python.analysis') {
              return {
                extraPaths: this.extraPaths || [],
                useLibraryCodeForTypes: true,
                autoSearchPaths: true,
              }
            }
            if (section === 'python') {
              return {
                pythonPath: this.pythonPath || undefined,
                analysis: {
                  extraPaths: this.extraPaths || [],
                  useLibraryCodeForTypes: true,
                  autoSearchPaths: true,
                },
              }
            }
            return {}
          })
        } else if (msg.method === 'workspace/workspaceFolders') {
          result = this.rootUri
            ? [{ uri: this.rootUri, name: 'project' }]
            : []
        }
        this._send({ jsonrpc: '2.0', id: msg.id, result })
      }
    }
  }

  _send(payload) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload))
    }
  }

  request(method, params, { timeoutMs = 15000, signal } = {}) {
    const id = nextId++
    const payload = { jsonrpc: '2.0', id, method, params }
    return new Promise((resolve, reject) => {
      const cleanup = () => {
        this.pending.delete(id)
        if (signal) signal.removeEventListener('abort', onAbort)
      }
      const onAbort = () => {
        clearTimeout(timer)
        cleanup()
        // Best-effort cancel so Pyright can drop in-flight work.
        this._send({ jsonrpc: '2.0', method: '$/cancelRequest', params: { id } })
        reject(new Error(`LSP cancelled: ${method}`))
      }
      const timer = setTimeout(() => {
        cleanup()
        this._send({ jsonrpc: '2.0', method: '$/cancelRequest', params: { id } })
        reject(new Error(`LSP timeout: ${method}`))
      }, timeoutMs)
      if (signal) {
        if (signal.aborted) {
          clearTimeout(timer)
          onAbort()
          return
        }
        signal.addEventListener('abort', onAbort, { once: true })
      }
      this.pending.set(id, {
        resolve: (value) => {
          clearTimeout(timer)
          cleanup()
          resolve(value)
        },
        reject: (err) => {
          clearTimeout(timer)
          cleanup()
          reject(err)
        },
      })
      this._send(payload)
    })
  }

  notify(method, params) {
    this._send({ jsonrpc: '2.0', method, params })
  }

  openDocument(text) {
    this.documentVersion = 1
    this._lastSyncedText = text
    this.notify('textDocument/didOpen', {
      textDocument: {
        uri: this.documentUri,
        languageId: 'python',
        version: this.documentVersion,
        text,
      },
    })
  }

  /**
   * Full-document sync to Pyright. No-ops when text is unchanged.
   * Must run before completion/hover when Monaco may be ahead of React state
   * (debounced didChange alone caused empty completions in ~2ms on EC2).
   */
  syncDocument(text) {
    const next = text ?? ''
    if (next === this._lastSyncedText) return false
    this._lastSyncedText = next
    this.documentVersion += 1
    this.setStatus('analyzing')
    this.notify('textDocument/didChange', {
      textDocument: { uri: this.documentUri, version: this.documentVersion },
      contentChanges: [{ text: next }],
    })
    return true
  }

  changeDocument(text) {
    this.syncDocument(text)
  }

  _completionItems(result) {
    if (Array.isArray(result)) return { items: result, isIncomplete: false }
    if (result && Array.isArray(result.items)) {
      return { items: result.items, isIncomplete: Boolean(result.isIncomplete) }
    }
    return { items: [], isIncomplete: false }
  }

  async completion(position, triggerCharacter, options = {}) {
    if (this._completionAbort) this._completionAbort.abort()
    this._completionAbort = new AbortController()
    const seq = ++this._completionSeq
    const trigger =
      typeof triggerCharacter === 'string' && triggerCharacter.length === 1
        ? triggerCharacter
        : undefined
    const params = {
      textDocument: { uri: this.documentUri },
      position,
      context: trigger
        ? { triggerKind: 2, triggerCharacter: trigger }
        : { triggerKind: 1 },
    }
    const timeoutMs = options.timeoutMs ?? 12000
    const signal = this._completionAbort.signal
    let result = await this.request('textDocument/completion', params, {
      timeoutMs,
      signal,
    })
    let { items, isIncomplete } = this._completionItems(result)
    if (seq !== this._completionSeq) return []
    // Pyright can answer instantly with isIncomplete+[] right after didChange.
    // One short retry matches real analysis without inventing suggestions.
    if (!items.length && isIncomplete && !signal.aborted && seq === this._completionSeq) {
      await new Promise((r) => setTimeout(r, 350))
      if (!signal.aborted && seq === this._completionSeq) {
        result = await this.request('textDocument/completion', params, {
          timeoutMs,
          signal,
        })
        ;({ items } = this._completionItems(result))
      }
    }
    if (seq !== this._completionSeq) return []
    return items
  }

  async hover(position) {
    return this.request('textDocument/hover', {
      textDocument: { uri: this.documentUri },
      position,
    })
  }

  async signatureHelp(position) {
    return this.request('textDocument/signatureHelp', {
      textDocument: { uri: this.documentUri },
      position,
      context: { triggerKind: 1, isRetrigger: false },
    })
  }

  async definition(position) {
    return this.request('textDocument/definition', {
      textDocument: { uri: this.documentUri },
      position,
    })
  }

  async dispose() {
    try {
      if (this.ready) {
        await this.request('shutdown', null)
        this.notify('exit', undefined)
      }
    } catch {
      // ignore
    }
    this.ws?.close()
    this.ready = false
    this.setStatus('disconnected')
  }
}

export function sanitizeMarkdown(value) {
  if (!value) return ''
  if (typeof value === 'string') return value.replace(/<script[\s\S]*?>[\s\S]*?<\/script>/gi, '')
  if (value.kind === 'markdown' || value.kind === 'plaintext') {
    return String(value.value || '').replace(/<script[\s\S]*?>[\s\S]*?<\/script>/gi, '')
  }
  if (Array.isArray(value)) return value.map(sanitizeMarkdown).join('\n\n')
  return String(value)
}

// Silence unused import warning in some bundlers
void getStoredToken
