export default function StatusBadge({ status }) {
  const value = (status || 'Unknown').toLowerCase()
  let tone = 'bg-slate-500/15 text-slate-300 border-slate-500/30'
  if (value.includes('accept') || value === 'active' || value === 'healthy' || value === 'success') {
    tone = 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
  } else if (value.includes('error') || value.includes('fail') || value === 'revoked' || value === 'unhealthy') {
    tone = 'bg-rose-500/15 text-rose-300 border-rose-500/30'
  } else if (value.includes('queue') || value.includes('process') || value === 'warning') {
    tone = 'bg-amber-500/15 text-amber-300 border-amber-500/30'
  }

  return (
    <span className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium ${tone}`}>
      {status || 'Unknown'}
    </span>
  )
}
