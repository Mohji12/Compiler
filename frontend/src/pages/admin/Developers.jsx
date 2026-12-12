import { Search, UserCheck, UserX } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import Button from '../../components/common/Button'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import StatusBadge from '../../components/common/StatusBadge'
import { useToast } from '../../context/ToastContext'
import { listAdminDevelopers, setDeveloperActive } from '../../services/adminApi'

export default function AdminDevelopers() {
  const toast = useToast()
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [activeFilter, setActiveFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [confirm, setConfirm] = useState(null)
  const [busy, setBusy] = useState(false)
  const pageSize = 20

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const params = { page, page_size: pageSize }
      if (query.trim()) params.search = query.trim()
      if (activeFilter !== '') params.is_active = activeFilter === 'true'
      const data = await listAdminDevelopers(params)
      setItems(data.items || [])
      setTotal(data.total || 0)
    } catch (err) {
      toast.error(err.message || 'Failed to load developers')
    } finally {
      setLoading(false)
    }
  }, [page, query, activeFilter, toast])

  useEffect(() => {
    load()
  }, [load])

  const onToggle = async () => {
    if (!confirm) return
    setBusy(true)
    try {
      await setDeveloperActive(confirm.id, confirm.nextActive)
      toast.success(confirm.nextActive ? 'Developer reactivated' : 'Developer suspended')
      setConfirm(null)
      await load()
    } catch (err) {
      toast.error(err.message || 'Failed to update developer')
    } finally {
      setBusy(false)
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / pageSize))

  return (
    <div className="space-y-4">
      <div className="card flex flex-col gap-3 p-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-lg font-semibold">Developers</h2>
          <p className="text-sm text-[var(--muted)]">{total} registered developer accounts</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--muted)]" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') {
                  setPage(1)
                  setQuery(search)
                }
              }}
              placeholder="Search email or name"
              className="h-10 w-full rounded-xl border border-[var(--border)] bg-[var(--card)] pl-9 pr-3 text-sm outline-none ring-[var(--accent)] focus:ring-2"
            />
          </div>
          <select
            value={activeFilter}
            onChange={(event) => {
              setPage(1)
              setActiveFilter(event.target.value)
            }}
            className="h-10 rounded-xl border border-[var(--border)] bg-[var(--card)] px-3 text-sm"
          >
            <option value="">All statuses</option>
            <option value="true">Active</option>
            <option value="false">Suspended</option>
          </select>
          <Button
            variant="secondary"
            onClick={() => {
              setPage(1)
              setQuery(search)
            }}
          >
            Search
          </Button>
        </div>
      </div>

      {loading ? (
        <LoadingSkeleton className="h-64" />
      ) : items.length === 0 ? (
        <EmptyState title="No developers found" description="Try adjusting search or filters." />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-[var(--border)] bg-[var(--panel-2)] text-xs uppercase tracking-wide text-[var(--muted)]">
                <tr>
                  <th className="px-4 py-3">Account</th>
                  <th className="px-4 py-3">Registered</th>
                  <th className="px-4 py-3">Plan</th>
                  <th className="px-4 py-3">Apps</th>
                  <th className="px-4 py-3">Executions (30d)</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((dev) => (
                  <tr key={dev.id} className="border-b border-[var(--border)] last:border-0">
                    <td className="px-4 py-3">
                      <div className="font-medium">{dev.full_name || '—'}</div>
                      <div className="text-xs text-[var(--muted)]">{dev.email}</div>
                    </td>
                    <td className="px-4 py-3 text-[var(--muted)]">
                      {new Date(dev.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3">{dev.plan_name || '—'}</td>
                    <td className="px-4 py-3">{dev.applications_count}</td>
                    <td className="px-4 py-3">{dev.executions_30d}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={dev.is_active ? 'Active' : 'Suspended'} />
                    </td>
                    <td className="px-4 py-3">
                      <Button
                        size="sm"
                        variant={dev.is_active ? 'danger' : 'secondary'}
                        onClick={() =>
                          setConfirm({
                            id: dev.id,
                            email: dev.email,
                            nextActive: !dev.is_active,
                          })
                        }
                      >
                        {dev.is_active ? (
                          <>
                            <UserX className="h-3.5 w-3.5" /> Suspend
                          </>
                        ) : (
                          <>
                            <UserCheck className="h-3.5 w-3.5" /> Reactivate
                          </>
                        )}
                      </Button>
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
              <Button
                size="sm"
                variant="secondary"
                disabled={page <= 1}
                onClick={() => setPage((value) => Math.max(1, value - 1))}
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
        </div>
      )}

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.nextActive ? 'Reactivate developer?' : 'Suspend developer?'}
        message={
          confirm
            ? confirm.nextActive
              ? `Reactivate ${confirm.email}? They will regain API and dashboard access.`
              : `Suspend ${confirm.email}? Active sessions and API usage for this account will be blocked.`
            : ''
        }
        confirmLabel={confirm?.nextActive ? 'Reactivate' : 'Suspend'}
        tone={confirm?.nextActive ? 'primary' : 'danger'}
        loading={busy}
        onConfirm={onToggle}
        onClose={() => !busy && setConfirm(null)}
      />
    </div>
  )
}
