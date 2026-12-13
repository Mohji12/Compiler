import { useMemo, useState } from 'react'
import { ChevronDown, Search } from 'lucide-react'

export default function LanguageSelector({
  languages,
  selectedId,
  onChange,
  disabled = false,
}) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')

  const selected = useMemo(
    () => languages.find((lang) => lang.id === selectedId) || null,
    [languages, selectedId],
  )

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return languages
    return languages.filter((lang) => lang.name.toLowerCase().includes(q))
  }, [languages, query])

  return (
    <div className="relative min-w-0 flex-1 sm:max-w-xs">
      <button
        type="button"
        disabled={disabled || languages.length === 0}
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between gap-2 rounded-lg border border-[var(--color-line)] bg-[var(--color-panel)] px-3 py-2 text-left text-sm transition hover:border-[var(--color-accent)] disabled:cursor-not-allowed disabled:opacity-60"
      >
        <span className="truncate">
          {selected?.name || (languages.length ? 'Select language' : 'Loading languages…')}
        </span>
        <ChevronDown className="h-4 w-4 shrink-0 text-[var(--color-ink-muted)]" />
      </button>

      {open && (
        <>
          <button
            type="button"
            className="fixed inset-0 z-40 cursor-default"
            aria-label="Close language menu"
            onClick={() => setOpen(false)}
          />
          <div className="absolute left-0 right-0 z-50 mt-1 overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-2xl">
            <div className="flex items-center gap-2 border-b border-[var(--border)] bg-[var(--card)] px-3 py-2">
              <Search className="h-4 w-4 text-[var(--muted)]" />
              <input
                autoFocus
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search languages"
                className="w-full bg-transparent text-sm text-[var(--text)] outline-none placeholder:text-[var(--muted)]"
              />
            </div>
            <ul className="max-h-64 overflow-y-auto bg-[var(--card)] py-1">
              {filtered.length === 0 && (
                <li className="px-3 py-2 text-sm text-[var(--muted)]">No languages found</li>
              )}
              {filtered.map((lang) => {
                const unavailable = lang.available === false
                return (
                  <li key={lang.id}>
                    <button
                      type="button"
                      disabled={unavailable}
                      title={unavailable ? lang.unavailable_reason || 'Unavailable' : lang.name}
                      className={`block w-full px-3 py-2 text-left text-sm transition ${
                        unavailable
                          ? 'cursor-not-allowed text-[var(--muted)] opacity-60'
                          : `text-[var(--text)] hover:bg-[var(--panel-2)] ${
                              lang.id === selectedId
                                ? 'bg-[var(--accent-soft)] text-[var(--accent)]'
                                : ''
                            }`
                      }`}
                      onClick={() => {
                        if (unavailable) return
                        onChange(lang)
                        setOpen(false)
                        setQuery('')
                      }}
                    >
                      {lang.name}
                      {unavailable ? ' (unavailable)' : ''}
                    </button>
                  </li>
                )
              })}
            </ul>
          </div>
        </>
      )}
    </div>
  )
}
