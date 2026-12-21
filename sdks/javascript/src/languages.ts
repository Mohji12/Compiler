/** Friendly language aliases -> Judge0 language_id */
export const LANGUAGE_ALIASES: Record<string, number> = {
  python: 71,
  python3: 71,
  py: 71,
  'python-enhanced': 71,
  'enhanced-python': 71,
  javascript: 63,
  js: 63,
  node: 63,
  typescript: 74,
  ts: 74,
  java: 62,
  c: 50,
  cpp: 54,
  'c++': 54,
  csharp: 51,
  'c#': 51,
  cs: 51,
  go: 60,
  golang: 60,
  rust: 73,
  php: 68,
  ruby: 72,
  rb: 72,
}

export const RUNTIME_ALIASES: Record<string, string> = {
  'python-enhanced': 'python-enhanced',
  'enhanced-python': 'python-enhanced',
  enhanced: 'python-enhanced',
  'python-standard': 'python-standard',
  standard: 'python-standard',
  judge0: 'python-standard',
}

export function resolveLanguageId(input: {
  language?: string | number
  languageId?: number
}): number {
  if (typeof input.languageId === 'number') return input.languageId
  if (typeof input.language === 'number') return input.language
  if (typeof input.language === 'string') {
    const key = input.language.trim().toLowerCase()
    if (/^\d+$/.test(key)) return Number(key)
    if (key in LANGUAGE_ALIASES) return LANGUAGE_ALIASES[key]
  }
  throw new Error(
    `Unknown language '${input.language}'. Pass languageId explicitly or use a known alias.`,
  )
}

export function normalizeRuntimeId(runtimeId?: string): string | undefined {
  if (!runtimeId) return undefined
  const key = runtimeId.trim().toLowerCase()
  return RUNTIME_ALIASES[key] ?? runtimeId
}

export function normalizeBaseUrl(baseUrl?: string): string {
  const env =
    typeof process !== 'undefined' ? process.env?.BTCCODE_BASE_URL : undefined
  let raw = (baseUrl || env || 'http://127.0.0.1:8000').replace(/\/$/, '')
  if (raw.endsWith('/api/v1')) raw = raw.slice(0, -'/api/v1'.length)
  return raw.replace(/\/$/, '')
}
