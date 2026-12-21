export interface Language {
  id: number
  name: string
}

export interface RuntimeProfile {
  id?: string
  name?: string
  description?: string
  language_id?: number
  available?: boolean
  unavailable_reason?: string | null
  packages?: Record<string, unknown>
}

export interface RuntimeCatalog {
  items: RuntimeProfile[]
  default_runtime_id?: string | null
  enhanced_execution_enabled?: boolean
  judge0_available?: boolean
  enhanced_available?: boolean
  notes?: string[]
  service_message?: string | null
}

export interface HealthStatus {
  backend_status?: string
  judge0_status?: string
  languages_count?: number
}

export interface ExecuteRequest {
  language_id: number
  source_code: string
  stdin?: string
  runtime_id?: string
  project_id?: number
}

export interface ExecuteResult {
  id?: string
  token?: string | null
  status_id?: number | null
  status?: string | null
  output?: string | null
  error?: string | null
  compile_output?: string | null
  execution_time?: number | null
  memory_kb?: number | null
  language_id?: number | null
  runtime_id?: string | null
  created_at?: string | null
  finished_at?: string | null
}

export interface SubmissionCreated {
  id: string
  token: string
}

export interface UsageBucket {
  period: string
  used: number
  limit: number
  remaining: number
}

export interface FeatureUsage {
  rate_limit_per_minute: number
  daily: UsageBucket
  monthly: UsageBucket
  lsp_sessions_daily?: number | null
}

export interface UsageSnapshot {
  client_id: number
  rate_limit_per_minute: number
  daily: UsageBucket
  monthly: UsageBucket
  intellisense?: FeatureUsage | null
  package_ops?: FeatureUsage | null
}

export interface PackageSearchResult {
  items: Array<{
    id: number
    name: string
    normalized_name?: string
    summary?: string | null
    approval_status?: string
    is_active?: boolean
  }>
  total: number
}

export interface PackageVersionsResult {
  name: string
  normalized_name?: string
  versions: Array<{
    id?: number
    version: string
    requires_python?: string | null
    approval_status?: string
    is_yanked?: boolean
  }>
}

export interface Project {
  id: number
  name: string
  slug?: string
  description?: string | null
  python_version?: string
  dependencies?: Array<Record<string, unknown>>
  dependency_count?: number
  [key: string]: unknown
}

export interface ProjectList {
  items: Project[]
  total: number
}

export interface InstallJob {
  id: number
  project_id: number
  status: string
  message?: string | null
  runtime_ready?: boolean
  [key: string]: unknown
}

export interface CompletionResult {
  items: Array<{
    label: string
    kind?: number
    detail?: string | null
    documentation?: string | null
    insert_text?: string | null
  }>
  is_incomplete?: boolean
}

export interface HoverResult {
  contents?: string | null
  range?: Record<string, unknown> | null
}

export interface SignatureResult {
  signatures: Array<{
    label: string
    documentation?: string | null
    parameters?: Array<{ label: string; documentation?: string | null }>
  }>
  active_signature?: number
  active_parameter?: number
}

export interface DiagnosticsResult {
  diagnostics: Array<{
    severity: number
    message: string
    line: number
    column: number
    end_line?: number
    end_column?: number
    source?: string
    code?: string | null
  }>
}

export interface DefinitionResult {
  locations: Array<{
    uri: string
    line: number
    character: number
    end_line?: number
    end_character?: number
  }>
}

export interface IntelliSenseTicket {
  ticket: string
  expires_in: number
  project_id: number
  ws_path: string
  pyright_available: boolean
}

export interface ClientOptions {
  /** Required for server-side integrations. Never embed long-lived keys in browsers. */
  apiKey?: string
  baseUrl?: string
  timeoutMs?: number
  maxRetries?: number
  fetchImpl?: typeof fetch
  /** Optional header provider for browser proxy auth (Bearer JWT, etc.). */
  getHeaders?: () => Promise<Record<string, string>> | Record<string, string>
}
