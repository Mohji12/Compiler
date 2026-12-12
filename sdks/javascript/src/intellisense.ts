import type { BTCCodeClient } from './client.js'
import { openIntelliSenseSocket } from './websocket.js'

export class IntelliSenseResource {
  constructor(private readonly client: BTCCodeClient) {}

  status(signal?: AbortSignal) {
    return this.client.intellisenseStatus(signal)
  }

  ticket(projectId: number, signal?: AbortSignal) {
    return this.client.intellisenseTicket(projectId, signal)
  }

  complete(
    body: {
      project_id: number
      source_code: string
      line: number
      character: number
      filename?: string
      language?: string
    },
    signal?: AbortSignal,
  ) {
    return this.client.completions(body, signal)
  }

  hover(
    body: {
      project_id: number
      source_code: string
      line: number
      character: number
    },
    signal?: AbortSignal,
  ) {
    return this.client.hover(body, signal)
  }

  signature(
    body: {
      project_id: number
      source_code: string
      line: number
      character: number
    },
    signal?: AbortSignal,
  ) {
    return this.client.signature(body, signal)
  }

  diagnostics(
    body: { project_id: number; source_code: string; filename?: string },
    signal?: AbortSignal,
  ) {
    return this.client.diagnostics(body, signal)
  }

  definition(
    body: {
      project_id: number
      source_code: string
      line: number
      character: number
    },
    signal?: AbortSignal,
  ) {
    return this.client.definition(body, signal)
  }

  openWebSocket(projectId: number) {
    return openIntelliSenseSocket(this.client, projectId)
  }
}
