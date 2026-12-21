export { BTCCodeClient } from './client.js'
export { BTCCodeClient as BTCCode } from './client.js'
export { openIntelliSenseSocket } from './websocket.js'
export {
  resolveLanguageId,
  LANGUAGE_ALIASES,
  RUNTIME_ALIASES,
  normalizeBaseUrl,
  normalizeRuntimeId,
} from './languages.js'
export * from './errors.js'
export type * from './types.js'
export {
  createAssessmentSession,
  getAttemptResult,
} from './assessments.js'
export type {
  AssessmentSessionCreate,
  AssessmentSessionResponse,
} from './assessments.js'

export const SDK_VERSION = '0.2.0'
