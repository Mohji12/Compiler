import type { BTCCodeClient } from './client.js'
import { resolveLanguageId } from './languages.js'
import type { ExecuteResult, Language, RuntimeCatalog, SubmissionCreated } from './types.js'

export class CompilerResource {
  constructor(private readonly client: BTCCodeClient) {}

  languages(signal?: AbortSignal) {
    return this.client.languages(signal)
  }

  runtimes(signal?: AbortSignal) {
    return this.client.runtimes(signal)
  }

  execute(
    input: {
      language?: string | number
      languageId?: number
      sourceCode: string
      stdin?: string
      runtimeId?: string
      projectId?: number
    },
    signal?: AbortSignal,
  ) {
    const languageId = resolveLanguageId(input)
    return this.client.execute(
      {
        languageId,
        sourceCode: input.sourceCode,
        stdin: input.stdin,
        runtimeId: input.runtimeId,
        projectId: input.projectId,
      },
      signal,
    )
  }

  submit(
    input: {
      language?: string | number
      languageId?: number
      sourceCode: string
      stdin?: string
      runtimeId?: string
      projectId?: number
    },
    signal?: AbortSignal,
  ) {
    const languageId = resolveLanguageId(input)
    return this.client.submit(
      {
        languageId,
        sourceCode: input.sourceCode,
        stdin: input.stdin,
        runtimeId: input.runtimeId,
        projectId: input.projectId,
      },
      signal,
    )
  }

  getSubmission(id: string, signal?: AbortSignal) {
    return this.client.getSubmission(id, signal)
  }

  waitForSubmission(
    id: string,
    opts?: { timeoutMs?: number; pollIntervalMs?: number; signal?: AbortSignal },
  ) {
    return this.client.waitForSubmission(id, opts)
  }

  run(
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
  ) {
    return this.client.run(input, signal)
  }
}

export type { RuntimeCatalog }

export type { ExecuteResult, Language, SubmissionCreated }
