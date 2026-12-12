import { AlertCircle, AlertTriangle, Info } from 'lucide-react'

export default function ProblemsPanel({ diagnostics = [], onNavigate, collapsed = false }) {
  const errors = diagnostics.filter((d) => d.severity === 1).length
  const warnings = diagnostics.filter((d) => d.severity === 2).length

  if (collapsed) return null

  return (
    <div className="flex h-full min-h-0 flex-col border-t border-[var(--border)] bg-[var(--card)]">
      <div className="flex shrink-0 items-center gap-3 border-b border-[var(--border)] px-3 py-1.5 text-xs">
        <span className="font-semibold text-[var(--text)]">Problems</span>
        <span className="inline-flex items-center gap-1 text-rose-300">
          <AlertCircle className="h-3.5 w-3.5" /> {errors}
        </span>
        <span className="inline-flex items-center gap-1 text-amber-300">
          <AlertTriangle className="h-3.5 w-3.5" /> {warnings}
        </span>
      </div>
      <div className="min-h-0 flex-1 overflow-auto">
        {diagnostics.length === 0 ? (
          <div className="px-3 py-4 text-xs text-[var(--muted)]">No problems detected by Pyright.</div>
        ) : (
          <ul className="divide-y divide-[var(--border)]">
            {diagnostics.map((d, index) => (
              <li key={`${d.line}-${d.column}-${index}`}>
                <button
                  type="button"
                  onClick={() => onNavigate?.(d.line, d.column)}
                  className="flex w-full items-start gap-2 px-3 py-2 text-left text-xs hover:bg-[var(--panel-2)]"
                >
                  {d.severity === 1 ? (
                    <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-300" />
                  ) : d.severity === 2 ? (
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />
                  ) : (
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--muted)]" />
                  )}
                  <span className="min-w-0 flex-1">
                    <span className="text-[var(--text)]">{d.message}</span>
                    <span className="mt-0.5 block text-[var(--muted)]">
                      Ln {d.line}, Col {d.column}
                      {d.source ? ` · ${d.source}` : ''}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
