import { Code2, Moon, Sun, Wifi, WifiOff } from 'lucide-react'

export default function Header({ theme, onToggleTheme, connection }) {
  const online = connection === 'online'
  const checking = connection === 'checking'

  return (
    <header className="panel-surface flex h-14 shrink-0 items-center justify-between gap-3 border-b px-3 sm:px-4">
      <div className="flex min-w-0 items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--color-accent-soft)] text-[var(--color-accent)]">
          <Code2 className="h-5 w-5" strokeWidth={2.25} />
        </div>
        <div className="min-w-0">
          <div className="truncate text-sm font-semibold tracking-tight sm:text-base">
            btcCode Studio
          </div>
          <div className="muted hidden text-xs sm:block">
            Multi-language online compiler
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        <div
          className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs ${
            online
              ? 'border-[color-mix(in_srgb,var(--color-ok)_35%,var(--color-line))] text-[var(--color-ok)]'
              : checking
                ? 'border-[var(--color-line)] text-[var(--color-ink-muted)]'
                : 'border-[color-mix(in_srgb,var(--color-danger)_35%,var(--color-line))] text-[var(--color-danger)]'
          }`}
          title="Backend connection status"
        >
          {online ? (
            <Wifi className="h-3.5 w-3.5" />
          ) : (
            <WifiOff className={`h-3.5 w-3.5 ${checking ? 'pulse-dot' : ''}`} />
          )}
          <span className="hidden sm:inline">
            {online ? 'API Connected' : checking ? 'Checking…' : 'API Offline'}
          </span>
        </div>

        <button
          type="button"
          onClick={onToggleTheme}
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--color-line)] bg-[var(--color-panel-muted)] text-[var(--color-ink)] transition hover:border-[var(--color-accent)]"
          aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
          title={theme === 'dark' ? 'Light theme' : 'Dark theme'}
        >
          {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>
      </div>
    </header>
  )
}
