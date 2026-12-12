import { Search } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import Button from '../../components/common/Button'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import Modal from '../../components/common/Modal'
import StatusBadge from '../../components/common/StatusBadge'
import { useToast } from '../../context/ToastContext'
import {
  listAdminApplications,
  setAdminApplicationActive,
  updateAdminApplicationQuota,
} from '../../services/adminApi'

export default function AdminApplications() {
  const toast = useToast()
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [confirm, setConfirm] = useState(null)
  const [quotaTarget, setQuotaTarget] = useState(null)
  const [quotaForm, setQuotaForm] = useState({
    daily_execution_limit: '',
    monthly_execution_limit: '',
    rate_limit_per_minute: '',
  })
  const [busy, setBusy] = useState(false)
  const pageSize = 20

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const params = { page, page_size: pageSize }
      if (query.trim()) params.search = query.trim()
      const data = await listAdminApplications(params)
      setItems(data.items || [])
      setTotal(data.total || 0)
    } catch (err) {
      toast.error(err.message || 'Failed to load applications')
    } finally {
      setLoading(false)
    }
  }, [page, query, toast])

  useEffect(() => {
    load()
  }, [load])

  const onToggle = async () => {
    if (!confirm) return
    setBusy(true)
    try {
      await setAdminApplicationActive(confirm.id, confirm.nextActive)
      toast.success(confirm.nextActive ? 'Application activated' : 'Application suspended')
      setConfirm(null)
      await load()
    } catch (err) {
      toast.error(err.message || 'Failed to update application')
    } finally {
      setBusy(false)
    }
  }

  const onSaveQuota = async (event) => {
    event.preventDefault()
    if (!quotaTarget) return
    setBusy(true)
    try {
      const payload = {
        daily_execution_limit: Number(quotaForm.daily_execution_limit),
        monthly_execution_limit: Number(quotaForm.monthly_execution_limit),
        rate_limit_per_minute: Number(quotaForm.rate_limit_per_minute),
      }
      await updateAdminApplicationQuota(quotaTarget.id, payload)
      toast.success('Quota updated')
      setQuotaTarget(null)
      await load()
    } catch (err) {
      toast.error(err.message || 'Failed to update quota')
    } finally {
      setBusy(false)
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / pageSize))

  return (
    <div className="space-y-4">
      <div className="card flex flex-col gap-3 p-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-lg font-semibold">Applications</h2>
          <p className="text-sm text-[var(--muted)]">{total} client applications</p>
        </div>
        <div className="flex gap-2">
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter') {
                setPage(1)
                setQuery(search)
              }
            }}
            placeholder="Search name, slug, or owner"
            className="h-10 min-w-[240px] rounded-xl border border-[var(--border)] bg-[var(--card)] px-3 text-sm outline-none ring-[var(--accent)] focus:ring-2"
          />
          <Button
            variant="secondary"
            onClick={() => {
              setPage(1)
              setQuery(search)
            }}
          >
            <Search className="h-4 w-4" /> Search
          </Button>
        </div>
      </div>

      {loading ? (
        <LoadingSkeleton className="h-64" />
      ) : items.length === 0 ? (
        <EmptyState title="No applications found" description="No matching client applications." />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-[var(--border)] bg-[var(--panel-2)] text-xs uppercase tracking-wide text-[var(--muted)]">
                <tr>
                  <th className="px-4 py-3">Application</th>
                  <th className="px-4 py-3">Owner</th>
                  <th className="px-4 py-3">Quota</th>
                  <th className="px-4 py-3">Keys</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((app) => (
                  <tr key={app.id} className="border-b border-[var(--border)] last:border-0">
                    <td className="px-4 py-3">
                      <div className="font-medium">{app.name}</div>
                      <div className="text-xs text-[var(--muted)]">{app.slug}</div>
                    </td>
                    <td className="px-4 py-3 text-[var(--muted)]">{app.owner_email || app.owner_user_id}</td>
                    <td className="px-4 py-3 text-xs text-[var(--muted)]">
                      D {app.daily_execution_limit ?? '—'} / M {app.monthly_execution_limit ?? '—'} / RPM{' '}
                      {app.rate_limit_per_minute ?? '—'}
                    </td>
                    <td className="px-4 py-3">{app.api_keys_count}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={app.is_active ? 'Active' : 'Suspended'} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => {
                            setQuotaTarget(app)
                            setQuotaForm({
                              daily_execution_limit: app.daily_execution_limit ?? '',
                              monthly_execution_limit: app.monthly_execution_limit ?? '',
                              rate_limit_per_minute: app.rate_limit_per_minute ?? '',
                            })
                          }}
                        >
                          Edit quota
                        </Button>
                        <Button
                          size="sm"
                          variant={app.is_active ? 'danger' : 'secondary'}
                          onClick={() =>
                            setConfirm({
                              id: app.id,
                              name: app.name,
                              nextActive: !app.is_active,
                            })
                          }
                        >
                          {app.is_active ? 'Suspend' : 'Activate'}
                        </Button>
                      </div>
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

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.nextActive ? 'Activate application?' : 'Suspend application?'}
        message={
          confirm
            ? `${confirm.nextActive ? 'Activate' : 'Suspend'} ${confirm.name}?`
            : ''
        }
        confirmLabel={confirm?.nextActive ? 'Activate' : 'Suspend'}
        tone={confirm?.nextActive ? 'primary' : 'danger'}
        loading={busy}
        onConfirm={onToggle}
        onClose={() => !busy && setConfirm(null)}
      />

      <Modal
        open={Boolean(quotaTarget)}
        title={`Quota — ${quotaTarget?.name || ''}`}
        onClose={() => !busy && setQuotaTarget(null)}
      >
        <form onSubmit={onSaveQuota} className="space-y-3">
          {[
            ['daily_execution_limit', 'Daily execution limit'],
            ['monthly_execution_limit', 'Monthly execution limit'],
            ['rate_limit_per_minute', 'Requests per minute'],
          ].map(([key, label]) => (
            <label key={key} className="block text-sm">
              <span className="mb-1 block text-[var(--muted)]">{label}</span>
              <input
                type="number"
                min="0"
                required
                value={quotaForm[key]}
                onChange={(event) =>
                  setQuotaForm((prev) => ({ ...prev, [key]: event.target.value }))
                }
                className="h-10 w-full rounded-xl border border-[var(--border)] bg-[var(--card)] px-3"
              />
            </label>
          ))}
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setQuotaTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" loading={busy}>
              Save quota
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
