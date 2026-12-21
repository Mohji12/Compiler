import { useEffect, useRef } from 'react'
import { BTCCodeEmbed, type EmbedEventType } from '@btccode/embed'

export interface BTCCodeEmbedFrameProps {
  studioOrigin: string
  publicId: string
  /** Async provider that returns a short-lived embed session (never an API key) */
  getSessionToken: () => Promise<string> | string
  height?: string | number
  width?: string | number
  className?: string
  onReady?: (payload: Record<string, unknown>) => void
  onCodeChange?: (payload: Record<string, unknown>) => void
  onExecutionComplete?: (payload: Record<string, unknown>) => void
  onError?: (payload: Record<string, unknown>) => void
  onSessionExpired?: (payload: Record<string, unknown>) => void
}

/**
 * Mounts a single iframe embed instance and destroys it on unmount.
 */
export function BTCCodeEmbedFrame({
  studioOrigin,
  publicId,
  getSessionToken,
  height = 560,
  width = '100%',
  className,
  onReady,
  onCodeChange,
  onExecutionComplete,
  onError,
  onSessionExpired,
}: BTCCodeEmbedFrameProps) {
  const hostRef = useRef<HTMLDivElement | null>(null)
  const clientRef = useRef<BTCCodeEmbed | null>(null)

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      const token = await getSessionToken()
      if (cancelled || !hostRef.current) return
      if (typeof token === 'string' && token.startsWith('btc_live_')) {
        onError?.({ error: 'Do not pass long-lived API keys to the embed frame' })
        return
      }
      const client = new BTCCodeEmbed({
        studioOrigin,
        publicId,
        sessionToken: token,
        height,
        width,
        className,
      }).initialize()

      const bind = (type: EmbedEventType, fn?: (p: Record<string, unknown>) => void) => {
        if (fn) client.on(type, fn)
      }
      bind('ready', onReady)
      bind('codeChange', onCodeChange)
      bind('executionComplete', onExecutionComplete)
      bind('executionError', onError)
      bind('sessionExpired', onSessionExpired)

      client.mount(hostRef.current)
      clientRef.current = client
    })().catch((err) => {
      onError?.({ error: String(err?.message || err) })
    })

    return () => {
      cancelled = true
      clientRef.current?.destroy()
      clientRef.current = null
    }
    // Intentionally mount once per publicId/studioOrigin; token refresh via remount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [studioOrigin, publicId])

  return <div ref={hostRef} className={className} style={{ width: '100%' }} />
}

export { BTCCodeEmbed } from '@btccode/embed'
