export type EmbedEventType =
  | 'ready'
  | 'codeChange'
  | 'executionStart'
  | 'executionComplete'
  | 'executionError'
  | 'languageChange'
  | 'sessionExpired'

export type EmbedEventHandler = (payload: Record<string, unknown>) => void

export interface EmbedClientOptions {
  /** Absolute studio origin, e.g. https://compiler.xzintix.com */
  studioOrigin: string
  /** Embed configuration public_id */
  publicId: string
  /** Short-lived session from your backend (never a long-lived API key) */
  sessionToken: string
  /** Host page origin used when creating the session */
  origin?: string
  width?: string | number
  height?: string | number
  className?: string
}

/**
 * Browser iframe client. Do not pass developer API keys here.
 */
export class BTCCodeEmbed {
  private iframe: HTMLIFrameElement | null = null
  private container: HTMLElement | null = null
  private handlers = new Map<EmbedEventType, Set<EmbedEventHandler>>()
  private readonly opts: EmbedClientOptions
  private readonly onMessage: (event: MessageEvent) => void

  constructor(opts: EmbedClientOptions) {
    if (!opts.sessionToken || opts.sessionToken.startsWith('btc_live_')) {
      throw new Error('Pass a short-lived embed session token, not a developer API key')
    }
    this.opts = opts
    this.onMessage = (event: MessageEvent) => {
      if (event.origin !== this.studioOrigin) return
      const data = event.data
      if (!data || data.source !== 'btccode-embed') return
      const type = data.type as EmbedEventType
      const set = this.handlers.get(type)
      if (set) {
        for (const fn of set) fn(data as Record<string, unknown>)
      }
    }
  }

  get studioOrigin(): string {
    return this.opts.studioOrigin.replace(/\/$/, '')
  }

  initialize(): this {
    window.addEventListener('message', this.onMessage)
    return this
  }

  mount(container: HTMLElement | string): this {
    const el = typeof container === 'string' ? document.querySelector(container) : container
    if (!el) throw new Error('mount container not found')
    this.container = el as HTMLElement
    const iframe = document.createElement('iframe')
    const height = this.opts.height ?? 560
    const width = this.opts.width ?? '100%'
    iframe.src = `${this.studioOrigin}/embed/${encodeURIComponent(this.opts.publicId)}#session=${encodeURIComponent(this.opts.sessionToken)}`
    iframe.width = String(width)
    iframe.height = String(height)
    iframe.title = 'btcCode Embed'
    iframe.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-forms')
    iframe.setAttribute('allow', 'clipboard-write')
    if (this.opts.className) iframe.className = this.opts.className
    el.innerHTML = ''
    el.appendChild(iframe)
    this.iframe = iframe
    return this
  }

  on(type: EmbedEventType, handler: EmbedEventHandler): this {
    if (!this.handlers.has(type)) this.handlers.set(type, new Set())
    this.handlers.get(type)!.add(handler)
    return this
  }

  off(type: EmbedEventType, handler: EmbedEventHandler): this {
    this.handlers.get(type)?.delete(handler)
    return this
  }

  private post(type: string, payload: Record<string, unknown> = {}): void {
    const win = this.iframe?.contentWindow
    if (!win) return
    win.postMessage({ source: 'btccode-host', type, ...payload }, this.studioOrigin)
  }

  setCode(code: string): void {
    this.post('setCode', { code })
  }

  getCode(): void {
    this.post('getCode')
  }

  setLanguage(languageId: number): void {
    this.post('setLanguage', { languageId })
  }

  setInput(stdin: string): void {
    this.post('setInput', { stdin })
  }

  run(): void {
    this.post('run')
  }

  reset(): void {
    this.post('reset')
  }

  resize(height: number | string): void {
    if (this.iframe) this.iframe.height = String(height)
  }

  destroy(): void {
    window.removeEventListener('message', this.onMessage)
    this.handlers.clear()
    if (this.iframe?.parentNode) this.iframe.parentNode.removeChild(this.iframe)
    this.iframe = null
    this.container = null
  }
}

export const EMBED_SDK_VERSION = '0.1.0'
