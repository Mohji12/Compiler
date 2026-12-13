const CODE_PREFIX = 'btccode:code:'
const STDIN_KEY = 'btccode:stdin'
const THEME_KEY = 'btccode:theme'
const FONT_KEY = 'btccode:fontSize'
const LANGUAGE_KEY = 'btccode:languageId'
const RUNTIME_KEY = 'btccode:runtimeId'

export function loadCode(languageId) {
  try {
    return localStorage.getItem(`${CODE_PREFIX}${languageId}`)
  } catch {
    return null
  }
}

export function saveCode(languageId, code) {
  try {
    localStorage.setItem(`${CODE_PREFIX}${languageId}`, code)
  } catch {
    // Ignore quota / private mode errors.
  }
}

export function loadStdin() {
  try {
    return localStorage.getItem(STDIN_KEY) ?? ''
  } catch {
    return ''
  }
}

export function saveStdin(value) {
  try {
    localStorage.setItem(STDIN_KEY, value)
  } catch {
    // Ignore storage failures.
  }
}

export function loadTheme() {
  try {
    return localStorage.getItem(THEME_KEY) || 'dark'
  } catch {
    return 'dark'
  }
}

export function saveTheme(theme) {
  try {
    localStorage.setItem(THEME_KEY, theme)
  } catch {
    // Ignore storage failures.
  }
}

export function loadFontSize() {
  try {
    const value = Number(localStorage.getItem(FONT_KEY))
    return Number.isFinite(value) && value >= 12 && value <= 24 ? value : 14
  } catch {
    return 14
  }
}

export function saveFontSize(size) {
  try {
    localStorage.setItem(FONT_KEY, String(size))
  } catch {
    // Ignore storage failures.
  }
}

export function loadLanguageId() {
  try {
    const value = Number(localStorage.getItem(LANGUAGE_KEY))
    return Number.isFinite(value) ? value : null
  } catch {
    return null
  }
}

export function saveLanguageId(languageId) {
  try {
    localStorage.setItem(LANGUAGE_KEY, String(languageId))
  } catch {
    // Ignore storage failures.
  }
}

export function loadRuntimeId() {
  try {
    return localStorage.getItem(RUNTIME_KEY) || null
  } catch {
    return null
  }
}

export function saveRuntimeId(runtimeId) {
  try {
    if (!runtimeId) localStorage.removeItem(RUNTIME_KEY)
    else localStorage.setItem(RUNTIME_KEY, String(runtimeId))
  } catch {
    // Ignore storage failures.
  }
}
