import { Copy, KeyRound, Plus, RefreshCw, ShieldOff } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import Button from '../../components/common/Button'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import Modal from '../../components/common/Modal'
import StatusBadge from '../../components/common/StatusBadge'
import KPICard from '../../components/dashboard/KPICard'
import { useToast } from '../../context/ToastContext'
import {
  createApiKey,
  listApiKeys,
  revokeApiKey,
  rotateApiKey,
} from '../../services/apiKeysApi'

function expiryFromPreset(preset, customDate) {
  if (preset === 'custom') {
    return customDate ? new Date(customDate).toISOString() : null
  }
  if (preset === 'never') return null
  const days = Number(preset)
  const date = new Date()
  date.setDate(date.getDate() + days)
  return date.toISOString()
}

export default function APIKeys() {
  const toast = useToast()
  const { applications, selectedAppId, refreshApplications } = useOutletContext()
  const [keysByApp, setKeysByApp] = useState({})
  const [loading, setLoading] = useState(true)
  const [createOpen, setCreateOpen] = useState(false)
  const [createdKey, setCreatedKey] = useState(null)
  const [confirm, setConfirm] = useState(null)
  const [busy, setBusy] = useState(false)
  const [form, setForm] = useState({
    clientId: '',
    name: '',
    preset: '90',
    customDate: '',
  })

  const loadKeys = async () => {
    setLoading(true)
    try {
      const apps = applications.length ? applications : await refreshApplications()
      const entries = await Promise.all(
        apps.map(async (app) => [app.id, await listApiKeys(app.id)]),
      )
      setKeysByApp(Object.fromEntries(entries))
    } catch (err) {
      toast.error(err.message || 'Failed to load API keys')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadKeys()
  }, [applications.length])

  const flatKeys = useMemo(() => {
    const rows = []
    for (const app of applications) {
      const keys = keysByApp[app.id] || []
      for (const key of keys) {
        if (selectedAppId && app.id !== selectedAppId) continue
        rows.push({ ...key, applicationName: app.name })
      }
    }
    return rows.sort((a, b) => b.id - a.id)
  }, [applications, keysByApp, selectedAppId])

  const kpis = useMemo(() => {
    const total = flatKeys.length
    const active = flatKeys.filter((key) => key.is_active).length
    const revoked = flatKeys.filter((key) => key.revoked_at).length
    const expiring = flatKeys.filter((key) => {
      if (!key.expires_at || key.revoked_at) return false
      const ms = new Date(key.expires_at).getTime() - Date.now()
      return ms > 0 && ms < 1000 * 60 * 60 * 24 * 30
    }).length
    return { total, active, revoked, expiring }
  }, [flatKeys])

  const onCreate = async (event) => {
    event.preventDefault()
    setBusy(true)
    try {
      const expiresAt = expiryFromPreset(form.preset, form.customDate)
      const data = await createApiKey(Number(form.clientId), {
        name: form.name,
        expiresAt,
      })
      setCreateOpen(false)
      setCreatedKey(data)
      setForm({ clientId: form.clientId, name: '', preset: '90', customDate: '' })
      await loadKeys()
      toast.success('API key created')
    } catch (err) {
      toast.error(err.message || 'Failed to create API key')
    } finally {
      setBusy(false)
    }
  }

  const onConfirmAction = async () => {
    if (!confirm) return
    setBusy(true)
    try {
      if (confirm.type === 'revoke') {
        await revokeApiKey(confirm.clientId, confirm.keyId)
        toast.success('API key revoked')
      } else if (confirm.type === 'rotate') {
        const rotated = await rotateApiKey(confirm.clientId, confirm.keyId, {
          name: confirm.name,
        })
        setCreatedKey(rotated)
        toast.success('API key rotated')
      }
      setConfirm(null)
      await loadKeys()
    } catch (err) {
      toast.error(err.message || 'Action failed')
    } finally {
      setBusy(false)
    }
  }

  const copyKey = async () => {
    if (!createdKey?.api_key) return
    await navigator.clipboard.writeText(createdKey.api_key)
    toast.success('API key copied')
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <LoadingSkeleton className="h-24" />
        <LoadingSkeleton className="h-64" />
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">API Keys</h2>
          <p className="text-sm text-[var(--muted)]">
            Generate and manage client API keys. Full secrets are shown only once.
          </p>
        </div>
        <Button
          onClick={() => {
            setForm((prev) => ({
              ...prev,
              clientId: String(selectedAppId || applications[0]?.id || ''),
            }))
            setCreateOpen(true)
          }}
          disabled={applications.length === 0}
        >
          <Plus className="h-4 w-4" />
          Create API key
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KPICard icon={KeyRound} label="Total keys" value={kpis.total} />
        <KPICard icon={KeyRound} label="Active keys" value={kpis.active} />
        <KPICard icon={ShieldOff} label="Revoked keys" value={kpis.revoked} />
        <KPICard icon={RefreshCw} label="Expiring soon" value={kpis.expiring} description="Next 30 days" />
      </div>

      {applications.length === 0 ? (
        <EmptyState
          icon={KeyRound}
          title="Create an application first"
          description="API keys belong to applications. Register an application before generating keys."
        />
      ) : flatKeys.length === 0 ? (
        <EmptyState
          icon={KeyRound}
          title="No API keys yet"
          description="Create a key to authenticate developer API requests with X-API-Key."
          action={
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" />
              Create API key
            </Button>
          }
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-[var(--panel-2)] text-xs uppercase tracking-wide text-[var(--muted)]">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Masked key</th>
                <th className="px-4 py-3">Application</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-4 py-3">Expires</th>
                <th className="px-4 py-3">Last used</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {flatKeys.map((key) => (
                <tr key={key.id} className="border-t border-[var(--border)]">
                  <td className="px-4 py-3 font-medium">{key.name}</td>
                  <td className="px-4 py-3 font-mono text-xs">{key.masked_key}</td>
                  <td className="px-4 py-3">{key.applicationName}</td>
                  <td className="px-4 py-3 text-xs text-[var(--muted)]">
                    {new Date(key.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-xs text-[var(--muted)]">
                    {key.expires_at ? new Date(key.expires_at).toLocaleDateString() : 'Never'}
                  </td>
                  <td className="px-4 py-3 text-xs text-[var(--muted)]">
                    {key.last_used_at ? new Date(key.last_used_at).toLocaleString() : '—'}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      status={
                        key.revoked_at
                          ? 'Revoked'
                          : key.is_active
                            ? 'Active'
                            : 'Expired'
                      }
                    />
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={!key.is_active}
                        onClick={() =>
                          setConfirm({
                            type: 'rotate',
                            clientId: key.client_id,
                            keyId: key.id,
                            name: `${key.name} (rotated)`,
                          })
                        }
                      >
                        Rotate
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        disabled={Boolean(key.revoked_at)}
                        onClick={() =>
                          setConfirm({
                            type: 'revoke',
                            clientId: key.client_id,
                            keyId: key.id,
                          })
                        }
                      >
                        Revoke
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={createOpen} title="Create API key" onClose={() => setCreateOpen(false)}>
        <form onSubmit={onCreate} className="space-y-4">
          <label className="block text-sm">
            <span className="mb-1.5 block font-medium">Application</span>
            <select
              required
              value={form.clientId}
              onChange={(event) => setForm((prev) => ({ ...prev, clientId: event.target.value }))}
              className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3"
            >
              <option value="">Select application</option>
              {applications.map((app) => (
                <option key={app.id} value={app.id}>
                  {app.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="mb-1.5 block font-medium">Key name</span>
            <input
              required
              value={form.name}
              onChange={(event) => setForm((prev) => ({ ...prev, name: event.target.value }))}
              className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3"
            />
          </label>
          <label className="block text-sm">
            <span className="mb-1.5 block font-medium">Expiration</span>
            <select
              value={form.preset}
              onChange={(event) => setForm((prev) => ({ ...prev, preset: event.target.value }))}
              className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3"
            >
              <option value="30">30 days</option>
              <option value="90">90 days</option>
              <option value="180">180 days</option>
              <option value="365">1 year</option>
              <option value="never">No expiration</option>
              <option value="custom">Custom date</option>
            </select>
          </label>
          {form.preset === 'custom' && (
            <label className="block text-sm">
              <span className="mb-1.5 block font-medium">Custom expiry</span>
              <input
                type="datetime-local"
                required
                value={form.customDate}
                onChange={(event) =>
                  setForm((prev) => ({ ...prev, customDate: event.target.value }))
                }
                className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3"
              />
            </label>
          )}
          <p className="text-xs text-[var(--muted)]">
            Permission and environment scopes are not enforced by the current backend and
            are therefore not configurable here.
          </p>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={busy}>
              Generate key
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(createdKey)}
        title="API key created"
        onClose={() => setCreatedKey(null)}
      >
        <div className="space-y-4">
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-100">
            Copy and securely store this API key. You will not be able to view the complete
            key again.
          </div>
          <div>
            <div className="mb-1 text-xs text-[var(--muted)]">Name</div>
            <div className="font-medium">{createdKey?.name}</div>
          </div>
          <div>
            <div className="mb-1 text-xs text-[var(--muted)]">API key</div>
            <div className="break-all rounded-xl bg-[var(--panel-2)] p-3 font-mono text-xs">
              {createdKey?.api_key}
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <div className="text-xs text-[var(--muted)]">Expires</div>
              <div>
                {createdKey?.expires_at
                  ? new Date(createdKey.expires_at).toLocaleString()
                  : 'Never'}
              </div>
            </div>
            <div>
              <div className="text-xs text-[var(--muted)]">Prefix</div>
              <div className="font-mono text-xs">{createdKey?.key_prefix}</div>
            </div>
          </div>
          <Button onClick={copyKey} className="w-full">
            <Copy className="h-4 w-4" />
            Copy API key
          </Button>
        </div>
      </Modal>

      <ConfirmDialog
        open={Boolean(confirm)}
        title={confirm?.type === 'rotate' ? 'Rotate API key?' : 'Revoke API key?'}
        message={
          confirm?.type === 'rotate'
            ? 'The current key will be revoked immediately and a new key will be issued.'
            : 'Revoked keys stop working immediately and cannot be restored.'
        }
        confirmLabel={confirm?.type === 'rotate' ? 'Rotate key' : 'Revoke key'}
        loading={busy}
        onClose={() => setConfirm(null)}
        onConfirm={onConfirmAction}
      />
    </div>
  )
}
