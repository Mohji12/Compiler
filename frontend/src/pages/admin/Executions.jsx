import { useCallback, useEffect, useState } from 'react'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import StatusBadge from '../../components/common/StatusBadge'
import { useToast } from '../../context/ToastContext'
import { listAdminExecutions } from '../../services/adminApi'

export default function AdminExecutions() {
  const toast = useToast()
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [successFilter, setSuccessFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const pageSize = 25

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const params = { page, page_size: pageSize }
      if (successFilter !== '') params.success = successFilter === 'true'
      const data = await listAdminExecutions(params)
      setItems(data.items || [])
      setTotal(data.total || 0)
    } catch (err) {
      toast.error(err.message || 'Failed to load executions')
    } finally {
      setLoading(false)
    }
  }, [page, successFilter, toast])

  useEffect(() => {
    load()
  }, [load])

  const totalPages = Math.max(1, Math.ceil(total / pageSize))

  return (
    <div className="space-y-4">
      <div className="card flex flex-col gap-3 p-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-lg font-semibold">Platform executions</h2>
          <p className="text-sm text-[var(--muted)]">{total} recorded executions</p>
        </div>
        <select
          value={successFilter}
          onChange={(event) => {
            setPage(1)
            setSuccessFilter(event.target.value)
          }}
          className="h-10 rounded-xl border border-[var(--border)] bg-[var(--card)] px-3 text-sm"
        >
          <option value="">All outcomes</option>
          <option value="true">Successful</option>
          <option value="false">Failed</option>
        </select>
      </div>

      {loading ? (
        <LoadingSkeleton className="h-64" />
      ) : items.length === 0 ? (
        <EmptyState title="No executions" description="Execution history will appear as clients run code." />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-[var(--border)] bg-[var(--panel-2)] text-xs uppercase tracking-wide text-[var(--muted)]">
                <tr>
                  <th className="px-4 py-3">Time</th>
                  <th className="px-4 py-3">Application</th>
                  <th className="px-4 py-3">Language</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Time (s)</th>
                  <th className="px-4 py-3">Memory (KB)</th>
                  <th className="px-4 py-3">Result</th>
                </tr>
              </thead>
              <tbody>
                {items.map((row) => (
                  <tr key={row.id} className="border-b border-[var(--border)] last:border-0">
                    <td className="px-4 py-3 text-[var(--muted)]">
                      {new Date(row.requested_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">{row.client_name || row.client_id}</td>
                    <td className="px-4 py-3">{row.language_id}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={row.status || 'Unknown'} />
                    </td>
                    <td className="px-4 py-3 text-[var(--muted)]">
                      {row.execution_time ?? '—'}
                    </td>
                    <td className="px-4 py-3 text-[var(--muted)]">{row.memory_kb ?? '—'}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={row.success ? 'Success' : 'Failed'} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-[var(--border)] px-4 py-3 text-sm">
            <span className="text-[var(--muted)]">
              Page {page} of {totalPages}
            </span>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage((v) => v - 1)}>
                Previous
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={page >= totalPages}
                onClick={() => setPage((v) => v + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
