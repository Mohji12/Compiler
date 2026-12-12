export default function KPICard({ icon: Icon, label, value, description }) {
  return (
    <div className="card p-4 transition hover:border-[var(--accent)]">
      <div className="mb-3 flex items-center justify-between">
        <div className="text-xs font-medium uppercase tracking-wide text-[var(--muted)]">
          {label}
        </div>
        {Icon && (
          <div className="rounded-lg bg-[var(--accent-soft)] p-2 text-[var(--accent)]">
            <Icon className="h-4 w-4" />
          </div>
        )}
      </div>
      <div className="text-2xl font-semibold text-[var(--text)]">{value}</div>
      {description && <p className="mt-1 text-xs text-[var(--muted)]">{description}</p>}
    </div>
  )
}
