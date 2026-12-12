import { Search, ShieldOff } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import Button from '../../components/common/Button'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import StatusBadge from '../../components/common/StatusBadge'
import { useToast } from '../../context/ToastContext'
import { listAdminApiKeys, revokeAdminApiKey } from '../../services/adminApi'

export default function AdminApiKeys() {
  const toast = useToast()
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [confirm, setConfirm] = useState(null)
  const [busy, setBusy] = useState(false)
  const pageSize = 20

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const params = { page, page_size: pageSize }
      if (query.trim()) params.search = query.trim()
      const data = await listAdminApiKeys(params)
      setItems(data.items || [])
      setTotal(data.total || 0)
    } catch (err) {
      toast.error(err.message || 'Failed to load API keys')
    } finally {
      setLoading(false)
    }
  }, [page, query, toast])

  useEffect(() => {
    load()
  }, [load])

  const onRevoke = async () => {
    if (!confirm) return
    setBusy(true)
    try {
      await revokeAdminApiKey(confirm.id)
      toast.success('API key revoked')
      setConfirm(null)
      await load()
    } catch (err) {
      toast.error(err.message || 'Failed to revoke API key')
    } finally {
      setBusy(false)
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / pageSize))

  return (
    <div className="space-y-4">
      <div className="card flex flex-col gap-3 p-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-lg font-semibold">API keys</h2>
          <p className="text-sm text-[var(--muted)]">
            Masked keys only — full secrets and hashes are never returned.
          </p>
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
            placeholder="Search prefix, name, or app"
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
        <EmptyState title="No API keys found" description="No matching keys on the platform." />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-[var(--border)] bg-[var(--panel-2)] text-xs uppercase tracking-wide text-[var(--muted)]">
                <tr>
                  <th className="px-4 py-3">Key</th>
                  <th className="px-4 py-3">Application</th>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-4 py-3">Expires</th>
                  <th className="px-4 py-3">Last used</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((key) => (
                  <tr key={key.id} className="border-b border-[var(--border)] last:border-0">
                    <td className="px-4 py-3">
                      <div className="font-medium">{key.name}</div>
                      <div className="font-mono text-xs text-[var(--muted)]">{key.masked_key}</div>
                    </td>
                    <td className="px-4 py-3 text-[var(--muted)]">{key.client_name || key.client_id}</td>
                    <td className="px-4 py-3 text-[var(--muted)]">
                      {new Date(key.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-[var(--muted)]">
                      {key.expires_at ? new Date(key.expires_at).toLocaleDateString() : 'Never'}
                    </td>
                    <td className="px-4 py-3 text-[var(--muted)]">
                      {key.last_used_at ? new Date(key.last_used_at).toLocaleString() : '—'}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        status={key.revoked_at ? 'Revoked' : key.is_active ? 'Active' : 'Inactive'}
                      />
                    </td>
                    <td className="px-4 py-3">
                      <Button
                        size="sm"
                        variant="danger"
                        disabled={Boolean(key.revoked_at)}
                        onClick={() => setConfirm({ id: key.id, name: key.name, masked: key.masked_key })}
                      >
                        <ShieldOff className="h-3.5 w-3.5" /> Revoke
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-[var(--border)] px-4 py-3 text-sm">
            <span className="text-[var(--muted)]">
              Page {page} of {totalPages} · {total} keys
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
        title="Revoke API key?"
        message={
          confirm
            ? `Revoke ${confirm.name} (${confirm.masked})? This cannot be undone.`
            : ''
        }
        confirmLabel="Revoke key"
        loading={busy}
        onConfirm={onRevoke}
        onClose={() => !busy && setConfirm(null)}
      />
    </div>
  )
}
