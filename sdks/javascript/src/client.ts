import {
  errorFromResponse,
  PackageInstallError,
  TimeoutError,
  UnsupportedOperationError,
} from './errors.js'
import type {
  ClientOptions,
  CompletionResult,
  DefinitionResult,
  DiagnosticsResult,
  ExecuteResult,
  HealthStatus,
  HoverResult,
  InstallJob,
  IntelliSenseTicket,
  Language,
  PackageSearchResult,
  PackageVersionsResult,
  Project,
  ProjectList,
  RuntimeCatalog,
  SignatureResult,
  SubmissionCreated,
  UsageSnapshot,
} from './types.js'

import { CompilerResource } from './compiler.js'
import { IntelliSenseResource } from './intellisense.js'
import { normalizeBaseUrl, normalizeRuntimeId } from './languages.js'
import { PackagesResource } from './packages.js'
import { ProjectsResource } from './projects.js'
import { UsageResource } from './usage.js'

function backoffMs(attempt: number, retryAfterHeader: string | null): number {
  if (retryAfterHeader) {
    const n = Number(retryAfterHeader)
    if (Number.isFinite(n)) return Math.max(n, 0.1) * 1000
  }
  const base = Math.min(2 ** attempt, 8) * 1000
  const jitter = Math.random() * Math.min(500, base * 0.25)
  return base + jitter
}

const ENV_KEY = 'BTCCODE_API_KEY'

function env(name: string): string | undefined {
  try {
    return typeof process !== 'undefined' ? process.env?.[name] : undefined
  } catch {
    return undefined
  }
}

export class BTCCodeClient {
  readonly baseUrl: string
  readonly compiler: CompilerResource
  readonly packages: PackagesResource
  readonly projects: ProjectsResource
  readonly intellisense: IntelliSenseResource
  readonly usageApi: UsageResource
  private readonly apiKey?: string
  private readonly timeoutMs: number
  private readonly maxRetries: number
  private readonly fetchImpl: typeof fetch
  private readonly getHeaders?: ClientOptions['getHeaders']

  constructor(options: ClientOptions = {}) {
    const apiKey = options.apiKey ?? env(ENV_KEY)
    this.getHeaders = options.getHeaders
    if (!apiKey && !this.getHeaders) {
      throw new Error(
        `Provide apiKey, set ${ENV_KEY}, or pass getHeaders() for proxy auth. Do not put permanent API keys in browsers.`,
      )
    }
    this.apiKey = apiKey
    this.baseUrl = normalizeBaseUrl(options.baseUrl)
    const envTimeout = env('BTCCODE_TIMEOUT')
    this.timeoutMs = options.timeoutMs ?? (envTimeout ? Number(envTimeout) * 1000 : 60_000)
    this.maxRetries = options.maxRetries ?? 2
    this.fetchImpl = options.fetchImpl ?? globalThis.fetch
    if (!this.fetchImpl) {
      throw new Error('fetch is unavailable; use Node 18+ or pass fetchImpl')
    }
    this.compiler = new CompilerResource(this)
    this.packages = new PackagesResource(this)
    this.projects = new ProjectsResource(this)
    this.intellisense = new IntelliSenseResource(this)
    this.usageApi = new UsageResource(this)
  }

  /** Spec-friendly alias used as `new BTCCode(...)`. */
  static create(options?: ClientOptions) {
    return new BTCCodeClient(options)
  }

  private async headers(hasBody: boolean): Promise<Record<string, string>> {
    const extra = this.getHeaders ? await this.getHeaders() : {}
    return {
      Accept: 'application/json',
      ...(this.apiKey ? { 'X-API-Key': this.apiKey } : {}),
      ...(hasBody ? { 'Content-Type': 'application/json' } : {}),
      ...extra,
    }
  }

  private async request<T>(
    method: string,
    path: string,
    opts: { body?: unknown; query?: Record<string, string | undefined>; signal?: AbortSignal } = {},
  ): Promise<T> {
    const url = new URL(`${this.baseUrl}${path}`)
    if (opts.query) {
      for (const [k, v] of Object.entries(opts.query)) {
        if (v !== undefined && v !== null) url.searchParams.set(k, v)
      }
    }

    let attempt = 0
    while (true) {
      const controller = new AbortController()
      const timer = setTimeout(() => controller.abort(), this.timeoutMs)
      const onAbort = () => controller.abort()
      opts.signal?.addEventListener('abort', onAbort)
      try {
        const res = await this.fetchImpl(url, {
          method,
          headers: await this.headers(opts.body !== undefined),
          body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
          signal: controller.signal,
        })
        const text = await res.text()
        let payload: unknown = null
        if (text) {
          try {
            payload = JSON.parse(text)
          } catch {
            payload = text
          }
        }
        if (!res.ok) {
          const hasRetryAfter = Boolean(res.headers.get('retry-after'))
          const retryable =
            (method === 'GET' || method === 'HEAD') &&
            attempt < this.maxRetries &&
            (res.status >= 500 || (res.status === 429 && hasRetryAfter))
          if (retryable) {
            await new Promise((r) =>
              setTimeout(r, backoffMs(attempt, res.headers.get('retry-after'))),
            )
            attempt += 1
            continue
          }
          throw errorFromResponse(res.status, payload, res.headers)
        }
        return payload as T
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') {
          if (opts.signal?.aborted) throw err
          throw new TimeoutError('Request timed out')
        }
        const retryNetwork =
          (method === 'GET' || method === 'HEAD') &&
          attempt < this.maxRetries &&
          !(err instanceof TimeoutError) &&
          !(err && typeof err === 'object' && 'statusCode' in err)
        if (retryNetwork) {
          await new Promise((r) => setTimeout(r, backoffMs(attempt, null)))
          attempt += 1
          continue
        }
        throw err
      } finally {
        clearTimeout(timer)
        opts.signal?.removeEventListener('abort', onAbort)
      }
    }
  }

  languages(signal?: AbortSignal) {
    return this.request<Language[]>('GET', '/api/v1/developer/languages', { signal })
  }

  runtimes(signal?: AbortSignal) {
    return this.request<RuntimeCatalog>('GET', '/api/v1/developer/runtimes', { signal })
  }

  health(signal?: AbortSignal) {
    return this.request<HealthStatus>('GET', '/api/v1/health', { signal })
  }

  execute(
    input: {
      languageId: number
      sourceCode: string
      stdin?: string
      runtimeId?: string
      projectId?: number
    },
    signal?: AbortSignal,
  ) {
    const body: Record<string, unknown> = {
      language_id: input.languageId,
      source_code: input.sourceCode,
      stdin: input.stdin ?? '',
    }
    const rid = normalizeRuntimeId(input.runtimeId)
    if (rid) body.runtime_id = rid
    if (input.projectId != null) body.project_id = input.projectId
    return this.request<ExecuteResult>('POST', '/api/v1/developer/execute', {
      body,
      signal,
    })
  }

  submit(
    input: {
      languageId: number
      sourceCode: string
      stdin?: string
      runtimeId?: string
      projectId?: number
    },
    signal?: AbortSignal,
  ) {
    const body: Record<string, unknown> = {
      language_id: input.languageId,
      source_code: input.sourceCode,
      stdin: input.stdin ?? '',
    }
    const rid = normalizeRuntimeId(input.runtimeId)
    if (rid) body.runtime_id = rid
    if (input.projectId != null) body.project_id = input.projectId
    return this.request<SubmissionCreated>('POST', '/api/v1/developer/submissions', {
      body,
      signal,
    })
  }

  getSubmission(submissionId: string, signal?: AbortSignal) {
    return this.request<ExecuteResult>('GET', `/api/v1/developer/submissions/${submissionId}`, {
      signal,
    })
  }

  async waitForSubmission(
    submissionId: string,
    opts: { timeoutMs?: number; pollIntervalMs?: number; signal?: AbortSignal } = {},
  ) {
    const timeoutMs = opts.timeoutMs ?? 30_000
    const poll = opts.pollIntervalMs ?? 1000
    const deadline = Date.now() + timeoutMs
    while (true) {
      const result = await this.getSubmission(submissionId, opts.signal)
      if (result.status_id !== 1 && result.status_id !== 2) return result
      if (Date.now() >= deadline) {
        throw new TimeoutError(`Timed out waiting for submission ${submissionId}`, {
          payload: result,
        })
      }
      await new Promise((r) => setTimeout(r, poll))
    }
  }

  /**
   * High-level run helper. Uses synchronous /execute by default (no duplicate charge).
   * Pass wait:false to create an async submission instead.
   */
  async run(
    input: {
      language?: string | number
      languageId?: number
      sourceCode: string
      stdin?: string
      runtimeId?: string
      projectId?: number
      wait?: boolean
      timeoutMs?: number
      pollIntervalMs?: number
    },
    signal?: AbortSignal,
  ): Promise<ExecuteResult | SubmissionCreated> {
    if (input.wait === false) {
      return this.compiler.submit(input, signal)
    }
    return this.compiler.execute(input, signal)
  }

  cancelSubmission(submissionId: string): never {
    throw new UnsupportedOperationError(
      `Execution cancellation is not supported by the current developer API. Submission ${submissionId} cannot be cancelled via SDK.`,
    )
  }

  usage(signal?: AbortSignal) {
    return this.request<UsageSnapshot>('GET', '/api/v1/developer/usage', { signal })
  }

  quota(signal?: AbortSignal) {
    return this.request<UsageSnapshot>('GET', '/api/v1/developer/quota', { signal })
  }

  searchPackages(q?: string, signal?: AbortSignal) {
    return this.request<PackageSearchResult>('GET', '/api/v1/packages/search', {
      query: q ? { q } : undefined,
      signal,
    })
  }

  packageVersions(name: string, signal?: AbortSignal) {
    return this.request<PackageVersionsResult>(
      'GET',
      `/api/v1/packages/${encodeURIComponent(name)}/versions`,
      { signal },
    )
  }

  installPackage(
    projectId: number,
    input: { packageName: string; version?: string },
    signal?: AbortSignal,
  ) {
    return this.request<InstallJob>('POST', `/api/v1/projects/${projectId}/packages`, {
      body: { package_name: input.packageName, version: input.version },
      signal,
    }).then((job) => {
      if (['failed', 'blocked', 'conflict', 'timeout'].includes(job.status)) {
        throw new PackageInstallError(job.message || `Package install ${job.status}`, {
          payload: job,
        })
      }
      return job
    })
  }

  getPackageJob(jobId: number, signal?: AbortSignal) {
    return this.request<InstallJob>('GET', `/api/v1/package-jobs/${jobId}`, { signal })
  }

  listProjectPackages(projectId: number, signal?: AbortSignal) {
    return this.request<Project>('GET', `/api/v1/projects/${projectId}/packages`, { signal })
  }

  removePackage(projectId: number, packageName: string, signal?: AbortSignal) {
    return this.request<Project>(
      'DELETE',
      `/api/v1/projects/${projectId}/packages/${encodeURIComponent(packageName)}`,
      { signal },
    )
  }

  createProject(name: string, extra: Record<string, unknown> = {}, signal?: AbortSignal) {
    return this.request<Project>('POST', '/api/v1/projects', {
      body: { name, ...extra },
      signal,
    })
  }

  listProjects(signal?: AbortSignal) {
    return this.request<ProjectList>('GET', '/api/v1/projects', { signal })
  }

  getProject(projectId: number, signal?: AbortSignal) {
    return this.request<Project>('GET', `/api/v1/projects/${projectId}`, { signal })
  }

  updateProject(projectId: number, fields: Record<string, unknown>, signal?: AbortSignal) {
    return this.request<Project>('PATCH', `/api/v1/projects/${projectId}`, {
      body: fields,
      signal,
    })
  }

  deleteProject(projectId: number, signal?: AbortSignal) {
    return this.request<{ id: number; deleted: boolean }>(
      'DELETE',
      `/api/v1/projects/${projectId}`,
      { signal },
    )
  }

  completions(
    body: {
      project_id: number
      source_code: string
      line: number
      character: number
      filename?: string
      language?: string
      document_version?: number
      trigger_character?: string
    },
    signal?: AbortSignal,
  ) {
    return this.request<CompletionResult>('POST', '/api/v1/intellisense/completions', {
      body,
      signal,
    })
  }

  hover(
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
    return this.request<HoverResult>('POST', '/api/v1/intellisense/hover', { body, signal })
  }

  signature(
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
    return this.request<SignatureResult>('POST', '/api/v1/intellisense/signature', {
      body,
      signal,
    })
  }

  diagnostics(
    body: {
      project_id: number
      source_code: string
      filename?: string
      language?: string
    },
    signal?: AbortSignal,
  ) {
    return this.request<DiagnosticsResult>('POST', '/api/v1/intellisense/diagnostics', {
      body,
      signal,
    })
  }

  definition(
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
    return this.request<DefinitionResult>('POST', '/api/v1/intellisense/definition', {
      body,
      signal,
    })
  }

  intellisenseTicket(projectId: number, signal?: AbortSignal) {
    return this.request<IntelliSenseTicket>('POST', '/api/v1/intellisense/ticket', {
      body: { project_id: projectId },
      signal,
    })
  }

  intellisenseStatus(signal?: AbortSignal) {
    return this.request<Record<string, unknown>>('GET', '/api/v1/intellisense/status', { signal })
  }
}
