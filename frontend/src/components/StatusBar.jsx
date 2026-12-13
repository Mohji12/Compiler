export default function StatusBar({
  languageName,
  monacoLanguage,
  connection,
  lspStatus,
  runtimeLabel = null,
  shortcutHint = 'Ctrl+Enter to run',
}) {
  const lspLabel = {
    connecting: 'IntelliSense: Connecting',
    ready: 'IntelliSense: Ready',
    analyzing: 'IntelliSense: Analyzing',
    'indexing packages': 'IntelliSense: Indexing packages',
    reconnecting: 'IntelliSense: Reconnecting',
    disconnected: 'IntelliSense: Disconnected',
    unavailable: 'IntelliSense: Unavailable',
  }[lspStatus] || (lspStatus ? `IntelliSense: ${lspStatus}` : null)

  return (
    <footer className="panel-surface flex h-8 shrink-0 items-center justify-between gap-3 border-t px-3 text-[11px] text-[var(--color-ink-muted)]">
      <div className="flex min-w-0 items-center gap-3">
        <span className="truncate">{languageName || 'No language'}</span>
        {runtimeLabel && (
          <span className="hidden truncate sm:inline">Runtime: {runtimeLabel}</span>
        )}
        <span className="hidden sm:inline">Monaco: {monacoLanguage}</span>
        {lspLabel && (
          <span
            className={
              lspStatus === 'ready'
                ? 'text-[var(--color-ok)]'
                : lspStatus === 'unavailable' || lspStatus === 'disconnected'
                  ? 'text-[var(--color-danger)]'
                  : 'text-[var(--color-accent)]'
            }
          >
            {lspLabel}
          </span>
        )}
      </div>
      <div className="flex items-center gap-3">
        <span className="hidden md:inline">{shortcutHint}</span>
        <span
          className={
            connection === 'online'
              ? 'text-[var(--color-ok)]'
              : connection === 'checking'
                ? ''
                : 'text-[var(--color-danger)]'
          }
        >
          {connection === 'online'
            ? 'Backend ready'
            : connection === 'checking'
              ? 'Checking backend'
              : 'Backend unavailable'}
        </span>
      </div>
    </footer>
  )
}
