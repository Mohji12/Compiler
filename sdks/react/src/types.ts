import type { ExecuteResult } from '@btccode/sdk'

export type AuthHeaders = Record<string, string>

export interface BTCCodeEditorProps {
  language?: string
  supportedLanguages?: Array<{ id: number; name: string; monaco?: string }>
  initialCode?: string
  /** Controlled value — when set, parent owns the source. */
  value?: string
  theme?: 'dark' | 'light'
  height?: number | string
  width?: number | string
  fontSize?: number
  readOnly?: boolean
  /** Browser-safe proxy base URL (never permanent API keys). */
  apiBaseUrl: string
  projectId?: number | null
  languageId?: number
  /** python-standard | python-enhanced */
  runtimeId?: string
  enableIntelliSense?: boolean
  enablePackages?: boolean
  enablePackageManager?: boolean
  enableStdin?: boolean
  enableOutput?: boolean
  enableOutputPanel?: boolean
  enableFullscreen?: boolean
  showLanguageSelector?: boolean
  showRunButton?: boolean
  showExecutionMetrics?: boolean
  showBranding?: boolean
  brandLabel?: string
  getAuthHeaders: () => Promise<AuthHeaders> | AuthHeaders
  onChange?: (code: string) => void
  onCodeChange?: (code: string) => void
  onLanguageChange?: (languageId: number) => void
  onExecutionStart?: () => void
  onRunStart?: () => void
  onExecutionComplete?: (result: ExecuteResult) => void
  onRunComplete?: (result: ExecuteResult) => void
  onError?: (error: Error) => void
  className?: string
}
