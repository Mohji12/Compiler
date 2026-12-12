/**
 * btcCode Studio JavaScript / Node.js SDK.
 * Authenticate with X-API-Key. Do not hardcode credentials.
 */

export class BtcCodeClient {
  /**
   * @param {{ baseUrl: string, apiKey: string, timeoutMs?: number, fetchImpl?: typeof fetch }} options
   */
  constructor({ baseUrl, apiKey, timeoutMs = 60000, fetchImpl } = {}) {
    if (!apiKey) throw new Error('apiKey is required')
    this.baseUrl = String(baseUrl || '').replace(/\/$/, '')
    this.apiKey = apiKey
    this.timeoutMs = timeoutMs
    this.fetch = fetchImpl || globalThis.fetch
    if (!this.fetch) throw new Error('fetch is not available; use Node 18+ or pass fetchImpl')
  }

  async request(method, path, { body, query } = {}) {
    const url = new URL(`${this.baseUrl}${path}`)
    if (query) {
      for (const [k, v] of Object.entries(query)) {
        if (v !== undefined && v !== null) url.searchParams.set(k, String(v))
      }
    }
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), this.timeoutMs)
    try {
      const res = await this.fetch(url, {
        method,
        headers: {
          'X-API-Key': this.apiKey,
          Accept: 'application/json',
          ...(body ? { 'Content-Type': 'application/json' } : {}),
        },
        body: body ? JSON.stringify(body) : undefined,
        signal: controller.signal,
      })
      const text = await res.text()
      let data = null
      try {
        data = text ? JSON.parse(text) : null
      } catch {
        data = text
      }
      if (!res.ok) {
        const err = new Error(`API error ${res.status}`)
        err.status = res.status
        err.data = data
        throw err
      }
      return data
    } finally {
      clearTimeout(timer)
    }
  }

  languages() {
    return this.request('GET', '/api/v1/developer/languages')
  }

  execute({ languageId, sourceCode, stdin = '' }) {
    return this.request('POST', '/api/v1/developer/execute', {
      body: { language_id: languageId, source_code: sourceCode, stdin },
    })
  }

  submit({ languageId, sourceCode, stdin = '' }) {
    return this.request('POST', '/api/v1/developer/submissions', {
      body: { language_id: languageId, source_code: sourceCode, stdin },
    })
  }

  getSubmission(submissionId) {
    return this.request('GET', `/api/v1/developer/submissions/${submissionId}`)
  }

  usage() {
    return this.request('GET', '/api/v1/developer/usage')
  }

  searchPackages(q) {
    return this.request('GET', '/api/v1/packages/search', { query: q ? { q } : undefined })
  }

  packageVersions(name) {
    return this.request('GET', `/api/v1/packages/${encodeURIComponent(name)}/versions`)
  }

  createProject(name, extra = {}) {
    return this.request('POST', '/api/v1/projects', { body: { name, ...extra } })
  }

  listProjects() {
    return this.request('GET', '/api/v1/projects')
  }

  getProject(projectId) {
    return this.request('GET', `/api/v1/projects/${projectId}`)
  }

  deleteProject(projectId) {
    return this.request('DELETE', `/api/v1/projects/${projectId}`)
  }

  projectPackages(projectId) {
    return this.request('GET', `/api/v1/projects/${projectId}/packages`)
  }

  addPackage(projectId, { packageName, version }) {
    return this.request('POST', `/api/v1/projects/${projectId}/packages`, {
      body: { package_name: packageName, version },
    })
  }

  removePackage(projectId, packageName) {
    return this.request(
      'DELETE',
      `/api/v1/projects/${projectId}/packages/${encodeURIComponent(packageName)}`,
    )
  }

  packageJob(jobId) {
    return this.request('GET', `/api/v1/package-jobs/${jobId}`)
  }

  completions({ projectId, sourceCode, line, character, filename = 'main.py', ...rest }) {
    return this.request('POST', '/api/v1/intellisense/completions', {
      body: {
        project_id: projectId,
        source_code: sourceCode,
        line,
        character,
        filename,
        language: 'python',
        ...rest,
      },
    })
  }

  hover({ projectId, sourceCode, line, character, ...rest }) {
    return this.request('POST', '/api/v1/intellisense/hover', {
      body: {
        project_id: projectId,
        source_code: sourceCode,
        line,
        character,
        language: 'python',
        ...rest,
      },
    })
  }

  signature({ projectId, sourceCode, line, character, ...rest }) {
    return this.request('POST', '/api/v1/intellisense/signature', {
      body: {
        project_id: projectId,
        source_code: sourceCode,
        line,
        character,
        language: 'python',
        ...rest,
      },
    })
  }

  diagnostics({ projectId, sourceCode, ...rest }) {
    return this.request('POST', '/api/v1/intellisense/diagnostics', {
      body: {
        project_id: projectId,
        source_code: sourceCode,
        language: 'python',
        ...rest,
      },
    })
  }

  intellisenseTicket(projectId) {
    return this.request('POST', '/api/v1/intellisense/ticket', {
      body: { project_id: projectId },
    })
  }
}

export default BtcCodeClient
