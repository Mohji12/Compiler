import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import Modal from '../../components/common/Modal'
import StatusBadge from '../../components/common/StatusBadge'
import { getExecutions } from '../../services/dashboardApi'

export default function ExecutionLogs() {
  const { applications, selectedAppId } = useOutletContext()
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null)
  const pageSize = 20

  useEffect(() => {
    let alive = true
    ;(async () => {
      setLoading(true)
      setError('')
      try {
        const data = await getExecutions({
          page,
          page_size: pageSize,
          client_id: selectedAppId || undefined,
          status: status || undefined,
          search: search || undefined,
        })
        if (!alive) return
        setItems(data.items || [])
        setTotal(data.total || 0)
      } catch (err) {
        if (!alive) return
        setError(err.message || 'Failed to load executions')
      } finally {
        if (alive) setLoading(false)
      }
    })()
    return () => {
      alive = false
    }
  }, [page, selectedAppId, status, search])

  const totalPages = Math.max(Math.ceil(total / pageSize), 1)

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold">Execution Logs</h2>
        <p className="text-sm text-[var(--muted)]">
          Authorized execution history for your applications. Source code and stdin are
          only available if retention is enabled on the backend.
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <input
          value={search}
          onChange={(event) => {
            setPage(1)
            setSearch(event.target.value)
          }}
          placeholder="Search submission ID or status"
          className="h-10 min-w-[220px] flex-1 rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 text-sm"
        />
        <select
          value={status}
          onChange={(event) => {
            setPage(1)
            setStatus(event.target.value)
          }}
          className="h-10 rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 text-sm"
        >
          <option value="">All statuses</option>
          <option value="Accepted">Accepted</option>
          <option value="Queued">Queued</option>
          <option value="Compilation Error">Compilation Error</option>
          <option value="Runtime Error">Runtime Error</option>
          <option value="Time Limit Exceeded">Time Limit Exceeded</option>
        </select>
      </div>

      {loading ? (
        <LoadingSkeleton className="h-72" />
      ) : error ? (
        <EmptyState title="Unable to load executions" description={error} />
      ) : items.length === 0 ? (
        <EmptyState
          title="No executions found"
          description="Run the developer API or Code Studio to create execution records."
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-[var(--panel-2)] text-xs uppercase tracking-wide text-[var(--muted)]">
              <tr>
                <th className="px-4 py-3">Execution</th>
                <th className="px-4 py-3">Application</th>
                <th className="px-4 py-3">API key</th>
                <th className="px-4 py-3">Language</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Memory</th>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((row) => (
                <tr key={row.id} className="border-t border-[var(--border)]">
                  <td className="px-4 py-3 font-mono text-xs">
                    {row.submission_id || row.id}
                  </td>
                  <td className="px-4 py-3">
                    {row.client_name ||
                      applications.find((app) => app.id === row.client_id)?.name ||
                      row.client_id}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">
                    {row.api_key_prefix || row.api_key_id || '—'}
                  </td>
                  <td className="px-4 py-3">{row.language_id}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={row.status} />
                  </td>
                  <td className="px-4 py-3">
                    {row.execution_time != null ? `${row.execution_time}s` : '—'}
                  </td>
                  <td className="px-4 py-3">
                    {row.memory_kb != null ? `${row.memory_kb} KB` : '—'}
                  </td>
                  <td className="px-4 py-3 text-xs text-[var(--muted)]">
                    {new Date(row.requested_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">
                    <Button size="sm" variant="secondary" onClick={() => setSelected(row)}>
                      Details
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="flex items-center justify-between gap-3 text-sm">
        <div className="text-[var(--muted)]">
          Page {page} of {totalPages} · {total} total
        </div>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant="secondary"
            disabled={page <= 1}
            onClick={() => setPage((value) => value - 1)}
          >
            Previous
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={page >= totalPages}
            onClick={() => setPage((value) => value + 1)}
          >
            Next
          </Button>
        </div>
      </div>

      <Modal open={Boolean(selected)} title="Execution details" onClose={() => setSelected(null)} wide>
        {selected && (
          <div className="grid gap-3 text-sm sm:grid-cols-2">
            <Detail label="Execution ID" value={selected.submission_id || selected.id} mono />
            <Detail label="Application" value={selected.client_name || selected.client_id} />
            <Detail label="Language ID" value={selected.language_id} />
            <Detail label="Status" value={selected.status || '—'} />
            <Detail
              label="Execution time"
              value={selected.execution_time != null ? `${selected.execution_time}s` : '—'}
            />
            <Detail
              label="Memory"
              value={selected.memory_kb != null ? `${selected.memory_kb} KB` : '—'}
            />
            <Detail
              label="Requested at"
              value={new Date(selected.requested_at).toLocaleString()}
            />
            <Detail label="Success" value={selected.success ? 'Yes' : 'No'} />
            <div className="sm:col-span-2 rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3 text-xs text-[var(--muted)]">
              Output, compile errors, source code, and stdin are not included in the
              execution-log list API. Retrieve submission results through the developer
              submissions endpoint when you have the submission ID and a valid API key.
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}

function Detail({ label, value, mono = false }) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
      <div className="mb-1 text-xs text-[var(--muted)]">{label}</div>
      <div className={mono ? 'break-all font-mono text-xs' : 'font-medium'}>{value}</div>
    </div>
  )
}
