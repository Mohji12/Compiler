import { RefreshCw, Server } from 'lucide-react'
import { useEffect, useState } from 'react'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import StatusBadge from '../../components/common/StatusBadge'
import { getAdminInfrastructure } from '../../services/adminApi'

export default function AdminInfrastructure() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      setData(await getAdminInfrastructure())
    } catch (err) {
      setError(err.message || 'Failed to load infrastructure')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  if (loading) {
    return (
      <div className="grid gap-4 md:grid-cols-2">
        {Array.from({ length: 4 }).map((_, index) => (
          <LoadingSkeleton key={index} className="h-28" />
        ))}
      </div>
    )
  }

  if (error) {
    return <EmptyState title="Infrastructure unavailable" description={error} />
  }

  const cards = [
    ['Backend API', data.backend],
    ['Judge0', data.judge0],
    ['Database', data.database],
    ['Workers', data.workers],
  ]

  return (
    <div className="space-y-4">
      <div className="card flex items-center justify-between p-4">
        <div>
          <h2 className="text-lg font-semibold">Infrastructure health</h2>
          <p className="text-sm text-[var(--muted)]">
            Only metrics that are actually reachable are reported. CPU, memory, and worker counts show as
            unavailable when not instrumented.
          </p>
        </div>
        <Button variant="secondary" onClick={load}>
          <RefreshCw className="h-4 w-4" /> Refresh
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map(([label, status]) => (
          <div key={label} className="card p-4">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-xs uppercase tracking-wide text-[var(--muted)]">{label}</span>
              <Server className="h-4 w-4 text-[var(--accent)]" />
            </div>
            <StatusBadge status={status || 'unknown'} />
          </div>
        ))}
      </div>

      <div className="card p-5">
        <h3 className="mb-3 text-sm font-semibold">Details</h3>
        {data.details && Object.keys(data.details).length > 0 ? (
          <pre className="overflow-x-auto rounded-xl bg-[var(--panel-2)] p-4 text-xs text-[var(--muted)]">
            {JSON.stringify(data.details, null, 2)}
          </pre>
        ) : (
          <p className="text-sm text-[var(--muted)]">No additional infrastructure details available.</p>
        )}
      </div>
    </div>
  )
}
