export class BTCCodeError extends Error {
  statusCode?: number
  payload?: unknown

  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message)
    this.name = 'BTCCodeError'
    this.statusCode = opts.statusCode
    this.payload = opts.payload
  }
}

export class UnauthorizedError extends BTCCodeError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'UnauthorizedError'
  }
}

export class ExpiredKeyError extends UnauthorizedError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'ExpiredKeyError'
  }
}

export class RevokedKeyError extends UnauthorizedError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'RevokedKeyError'
  }
}

export class ForbiddenError extends BTCCodeError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'ForbiddenError'
  }
}

export class UnsupportedOperationError extends BTCCodeError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'UnsupportedOperationError'
  }
}

export class ValidationError extends BTCCodeError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'ValidationError'
  }
}

export class NotFoundError extends BTCCodeError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'NotFoundError'
  }
}

export class RateLimitError extends BTCCodeError {
  retryAfter?: number
  constructor(
    message: string,
    opts: { statusCode?: number; payload?: unknown; retryAfter?: number } = {},
  ) {
    super(message, opts)
    this.name = 'RateLimitError'
    this.retryAfter = opts.retryAfter
  }
}

export class QuotaExhaustedError extends RateLimitError {
  constructor(
    message: string,
    opts: { statusCode?: number; payload?: unknown; retryAfter?: number } = {},
  ) {
    super(message, opts)
    this.name = 'QuotaExhaustedError'
  }
}

export class PackageInstallError extends BTCCodeError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'PackageInstallError'
  }
}

export class TimeoutError extends BTCCodeError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'TimeoutError'
  }
}

export class CompilerUnavailableError extends BTCCodeError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'CompilerUnavailableError'
  }
}

export class LanguageServerUnavailableError extends BTCCodeError {
  constructor(message: string, opts: { statusCode?: number; payload?: unknown } = {}) {
    super(message, opts)
    this.name = 'LanguageServerUnavailableError'
  }
}

function detailFrom(payload: unknown): string {
  if (payload == null) return ''
  if (typeof payload === 'string') return payload
  if (typeof payload === 'object' && payload && 'detail' in payload) {
    const d = (payload as { detail: unknown }).detail
    return typeof d === 'string' ? d : JSON.stringify(d)
  }
  return JSON.stringify(payload)
}

export function errorFromResponse(
  status: number,
  payload: unknown,
  headers: Headers,
): BTCCodeError {
  const detail = detailFrom(payload) || `HTTP ${status}`
  const retryRaw = headers.get('retry-after')
  const retryAfter = retryRaw ? Number(retryRaw) : undefined

  if (status === 401) {
    const lower = detail.toLowerCase()
    if (lower.includes('expired')) {
      return new ExpiredKeyError(detail, { statusCode: status, payload })
    }
    if (lower.includes('revoked')) {
      return new RevokedKeyError(detail, { statusCode: status, payload })
    }
    return new UnauthorizedError(detail, { statusCode: status, payload })
  }
  if (status === 403) return new ForbiddenError(detail, { statusCode: status, payload })
  if (status === 400 || status === 422)
    return new ValidationError(detail, { statusCode: status, payload })
  if (status === 404) return new NotFoundError(detail, { statusCode: status, payload })
  if (status === 429) {
    const lower = detail.toLowerCase()
    if (lower.includes('quota')) {
      return new QuotaExhaustedError(detail, { statusCode: status, payload, retryAfter })
    }
    return new RateLimitError(detail, { statusCode: status, payload, retryAfter })
  }
  if (status === 503) {
    if (/language|pyright/i.test(detail)) {
      return new LanguageServerUnavailableError(detail, { statusCode: status, payload })
    }
    return new CompilerUnavailableError(detail, { statusCode: status, payload })
  }
  if (status === 502 || status === 504) {
    return new LanguageServerUnavailableError(detail, { statusCode: status, payload })
  }
  return new BTCCodeError(detail, { statusCode: status, payload })
}
