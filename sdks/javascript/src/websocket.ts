import type { BTCCodeClient } from './client.js'
import type { IntelliSenseTicket } from './types.js'

export type LspMessage = Record<string, unknown>

/**
 * Server-side / controlled environments only.
 * Obtain a short-lived ticket via the authenticated REST API, then open WS.
 * Do not put permanent API keys in the WebSocket URL.
 */
export async function openIntelliSenseSocket(
  client: BTCCodeClient,
  projectId: number,
  opts: { onMessage?: (msg: LspMessage) => void; WebSocketImpl?: typeof WebSocket } = {},
): Promise<{ ticket: IntelliSenseTicket; socket: WebSocket; close: () => void }> {
  const ticket = await client.intellisenseTicket(projectId)
  const WS = opts.WebSocketImpl ?? globalThis.WebSocket
  if (!WS) throw new Error('WebSocket is not available in this runtime')

  const base = client.baseUrl.replace(/^http/, 'ws')
  const url = `${base}${ticket.ws_path}?ticket=${encodeURIComponent(ticket.ticket)}`
  const socket = new WS(url)

  await new Promise<void>((resolve, reject) => {
    socket.onopen = () => resolve()
    socket.onerror = () => reject(new Error('IntelliSense WebSocket failed to connect'))
  })

  socket.onmessage = (event) => {
    try {
      const data = typeof event.data === 'string' ? JSON.parse(event.data) : event.data
      opts.onMessage?.(data)
    } catch {
      /* ignore malformed */
    }
  }

  return {
    ticket,
    socket,
    close: () => {
      try {
        socket.close()
      } catch {
        /* ignore */
      }
    },
  }
}
