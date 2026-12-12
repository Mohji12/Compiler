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
    this.sessionId = null
    this.ready = false
    this.status = 'disconnected'
    this.onStatus = null
    this.onDiagnostics = null
    this.documentVersion = 1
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
      socket.onclose = () => {
        this.ready = false
        this.setStatus('disconnected')
      }
      socket.onmessage = (event) => this._onMessage(event.data)
    })

    // Wait for session bootstrap from gateway
    await new Promise((resolve) => {
      this.on('$/btccode/session', (params) => {
        this.sessionId = params.session_id
        this.rootUri = params.rootUri
        this.documentUri = `${params.rootUri.replace(/\/$/, '')}/main.py`
        resolve()
      })
    })

    this.setStatus('indexing packages')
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
        workspace: { workspaceFolders: true },
      },
      workspaceFolders: [{ uri: this.rootUri, name: `project-${projectId}` }],
      initializationOptions: {},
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
      // Respond to server requests that expect an ack
      if (msg.id != null) {
        this._send({ jsonrpc: '2.0', id: msg.id, result: null })
      }
    }
  }

  _send(payload) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload))
    }
  }

  request(method, params) {
    const id = nextId++
    const payload = { jsonrpc: '2.0', id, method, params }
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id)
        reject(new Error(`LSP timeout: ${method}`))
      }, 15000)
      this.pending.set(id, {
        resolve: (value) => {
          clearTimeout(timer)
          resolve(value)
        },
        reject: (err) => {
          clearTimeout(timer)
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
    this.notify('textDocument/didOpen', {
      textDocument: {
        uri: this.documentUri,
        languageId: 'python',
        version: this.documentVersion,
        text,
      },
    })
  }

  changeDocument(text) {
    this.documentVersion += 1
    this.setStatus('analyzing')
    this.notify('textDocument/didChange', {
      textDocument: { uri: this.documentUri, version: this.documentVersion },
      contentChanges: [{ text }],
    })
    // Ready again after a short quiet period is handled by caller status updates
  }

  async completion(position, triggerCharacter) {
    const result = await this.request('textDocument/completion', {
      textDocument: { uri: this.documentUri },
      position,
      context: triggerCharacter
        ? { triggerKind: 2, triggerCharacter }
        : { triggerKind: 1 },
    })
    return Array.isArray(result) ? result : result?.items || []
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
