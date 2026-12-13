/**
 * Pick a compatible Python runtime id from GET /runtimes items.
 * Never returns an unavailable runtime. Prefers saved/current when still valid.
 */
export function pickPythonRuntimeId(
  runtimes,
  preferredId = null,
  { defaultRuntimeId = null } = {},
) {
  const items = Array.isArray(runtimes) ? runtimes : []
  if (!items.length) return null

  const byId = new Map(items.map((item) => [item.id, item]))
  const isAvailable = (id) => {
    const item = byId.get(id)
    return Boolean(item && item.available !== false)
  }

  const candidates = [
    preferredId,
    defaultRuntimeId,
    'python-enhanced',
    'python-standard',
  ].filter(Boolean)

  // Prefer Enhanced when Standard is down (even if preferred was Standard).
  const standardOk = isAvailable('python-standard')
  const enhancedOk = isAvailable('python-enhanced')
  if (!standardOk && enhancedOk) {
    return 'python-enhanced'
  }

  for (const id of candidates) {
    if (isAvailable(id)) return id
  }

  const firstAvailable = items.find((item) => item.available !== false)
  return firstAvailable?.id || null
}

export function runtimeLabel(runtimes, runtimeId) {
  const item = (runtimes || []).find((r) => r.id === runtimeId)
  return item?.name || runtimeId || null
}
