/** Friendly language aliases -> Judge0 language_id */
export const LANGUAGE_ALIASES: Record<string, number> = {
  python: 71,
  python3: 71,
  py: 71,
  javascript: 63,
  js: 63,
  node: 63,
  typescript: 74,
  ts: 74,
  java: 62,
  c: 50,
  cpp: 54,
  'c++': 54,
  go: 60,
  rust: 73,
  php: 68,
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

export function normalizeBaseUrl(baseUrl?: string): string {
  const env =
    typeof process !== 'undefined' ? process.env?.BTCCODE_BASE_URL : undefined
  let raw = (baseUrl || env || 'http://127.0.0.1:8000').replace(/\/$/, '')
  if (raw.endsWith('/api/v1')) raw = raw.slice(0, -'/api/v1'.length)
  return raw.replace(/\/$/, '')
}
