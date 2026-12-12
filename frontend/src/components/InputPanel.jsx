export default function InputPanel({ value, onChange, disabled = false }) {
  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center justify-between border-b border-[var(--color-line)] px-3 py-2">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-[var(--color-ink-muted)]">
          Standard Input
        </h2>
        <span className="muted text-[11px]">feeds input()</span>
      </div>
      <textarea
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        placeholder={'Type values for input() here, one per line.\nExample:\n10\n20'}
        spellCheck={false}
        className="min-h-0 flex-1 resize-none bg-[var(--color-panel)] px-3 py-2 font-mono text-sm leading-relaxed text-[var(--color-ink)] outline-none placeholder:text-[var(--color-ink-muted)] disabled:opacity-60"
      />
      <div className="border-t border-[var(--color-line)] px-3 py-2 text-[11px] text-[var(--color-ink-muted)]">
        Code Studio is not an interactive terminal. Put answers for{' '}
        <code className="text-[var(--color-accent)]">input()</code> in this box before running.
      </div>
    </div>
  )
}
