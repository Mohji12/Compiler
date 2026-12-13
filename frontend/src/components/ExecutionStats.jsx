import { Clock3, HardDrive, Hash } from 'lucide-react'

export default function ExecutionStats({ result }) {
  const items = [
    {
      icon: Hash,
      label: 'Status',
      value: result ? `${result.status}${result.status_id != null ? ` (#${result.status_id})` : ''}` : '—',
    },
    {
      icon: Clock3,
      label: 'Time',
      value:
        result?.execution_time != null
          ? `${Number(result.execution_time).toFixed(3)} s`
          : '—',
    },
    {
      icon: HardDrive,
      label: 'Memory',
      value: (() => {
        if (!result) return '—'
        const kb = result.memory_kb
        if (kb == null || Number(kb) <= 0) return 'Unavailable'
        return `${kb} KB`
      })(),
    },
  ]

  return (
    <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
      {items.map((item) => (
        <div
          key={item.label}
          className="flex items-center gap-2 rounded-lg border border-[var(--color-line)] bg-[var(--color-panel-muted)] px-3 py-2"
        >
          <item.icon className="h-4 w-4 text-[var(--color-accent)]" />
          <div className="min-w-0">
            <div className="muted text-[11px] uppercase tracking-wide">{item.label}</div>
            <div className="truncate text-sm font-medium">{item.value}</div>
          </div>
        </div>
      ))}
    </div>
  )
}
