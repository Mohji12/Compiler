import { AppWindow, Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import Button from '../../components/common/Button'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import Modal from '../../components/common/Modal'
import StatusBadge from '../../components/common/StatusBadge'
import { useToast } from '../../context/ToastContext'
import {
  createApplication,
  setApplicationActive,
  updateApplication,
} from '../../services/applicationsApi'

export default function Applications() {
  const toast = useToast()
  const { applications, refreshApplications } = useOutletContext()
  const [loading, setLoading] = useState(false)
  const [open, setOpen] = useState(false)
  const [editApp, setEditApp] = useState(null)
  const [deactivateTarget, setDeactivateTarget] = useState(null)
  const [form, setForm] = useState({ name: '', description: '', slug: '' })
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    setLoading(true)
    refreshApplications()
      .catch((err) => toast.error(err.message || 'Failed to load applications'))
      .finally(() => setLoading(false))
  }, [])

  const openCreate = () => {
    setEditApp(null)
    setForm({ name: '', description: '', slug: '' })
    setOpen(true)
  }

  const openEdit = (app) => {
    setEditApp(app)
    setForm({
      name: app.name || '',
      description: app.description || '',
      slug: app.slug || '',
    })
    setOpen(true)
  }

  const onSave = async (event) => {
    event.preventDefault()
    setSaving(true)
    try {
      if (editApp) {
        await updateApplication(editApp.id, {
          name: form.name,
          description: form.description || null,
        })
        toast.success('Application updated')
      } else {
        await createApplication({
          name: form.name,
          description: form.description || null,
          slug: form.slug || null,
        })
        toast.success('Application created')
      }
      setOpen(false)
      await refreshApplications()
    } catch (err) {
      toast.error(err.message || 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  const onDeactivate = async () => {
    if (!deactivateTarget) return
    setSaving(true)
    try {
      await setApplicationActive(deactivateTarget.id, false)
      toast.success('Application deactivated')
      setDeactivateTarget(null)
      await refreshApplications()
    } catch (err) {
      toast.error(err.message || 'Deactivation failed')
    } finally {
      setSaving(false)
    }
  }

  if (loading && applications.length === 0) {
    return (
      <div className="grid gap-4 md:grid-cols-2">
        <LoadingSkeleton className="h-40" />
        <LoadingSkeleton className="h-40" />
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">Applications</h2>
          <p className="text-sm text-[var(--muted)]">
            Register client applications that will consume the compiler API.
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" />
          Create application
        </Button>
      </div>

      {applications.length === 0 ? (
        <EmptyState
          icon={AppWindow}
          title="No applications yet"
          description="Create your first client application to generate API keys."
          action={
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Create application
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {applications.map((app) => (
            <article key={app.id} className="card flex flex-col p-4">
              <div className="mb-3 flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-semibold">{app.name}</h3>
                  <p className="mt-1 font-mono text-xs text-[var(--muted)]">{app.slug}</p>
                </div>
                <StatusBadge status={app.is_active ? 'Active' : 'Inactive'} />
              </div>
              <p className="mb-4 flex-1 text-sm text-[var(--muted)]">
                {app.description || 'No description provided.'}
              </p>
              <div className="mb-4 grid grid-cols-2 gap-2 text-xs text-[var(--muted)]">
                <div className="rounded-lg bg-[var(--panel-2)] p-2">
                  Daily limit
                  <div className="font-semibold text-[var(--text)]">
                    {app.daily_execution_limit ?? '—'}
                  </div>
                </div>
                <div className="rounded-lg bg-[var(--panel-2)] p-2">
                  Monthly limit
                  <div className="font-semibold text-[var(--text)]">
                    {app.monthly_execution_limit ?? '—'}
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" onClick={() => openEdit(app)}>
                  Edit
                </Button>
                {app.is_active && (
                  <Button size="sm" variant="danger" onClick={() => setDeactivateTarget(app)}>
                    Deactivate
                  </Button>
                )}
              </div>
              <p className="mt-3 text-[11px] text-[var(--muted)]">
                Created {new Date(app.created_at).toLocaleString()}
              </p>
            </article>
          ))}
        </div>
      )}

      <Modal
        open={open}
        title={editApp ? 'Edit application' : 'Create application'}
        onClose={() => setOpen(false)}
      >
        <form onSubmit={onSave} className="space-y-4">
          <label className="block text-sm">
            <span className="mb-1.5 block font-medium">Application name</span>
            <input
              required
              minLength={2}
              value={form.name}
              onChange={(event) => setForm((prev) => ({ ...prev, name: event.target.value }))}
              className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3"
            />
          </label>
          <label className="block text-sm">
            <span className="mb-1.5 block font-medium">Description</span>
            <textarea
              rows={3}
              value={form.description}
              onChange={(event) =>
                setForm((prev) => ({ ...prev, description: event.target.value }))
              }
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3 py-2"
            />
          </label>
          {!editApp && (
            <label className="block text-sm">
              <span className="mb-1.5 block font-medium">Slug (optional)</span>
              <input
                value={form.slug}
                onChange={(event) => setForm((prev) => ({ ...prev, slug: event.target.value }))}
                className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3"
              />
            </label>
          )}
          <p className="text-xs text-[var(--muted)]">
            Website, application type, and environment fields are not supported by the
            current backend schema and are omitted.
          </p>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              {editApp ? 'Save changes' : 'Create'}
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deactivateTarget)}
        title="Deactivate application"
        message={`Deactivate "${deactivateTarget?.name}"? API keys for this application will stop working while it remains inactive.`}
        confirmLabel="Deactivate"
        loading={saving}
        onClose={() => setDeactivateTarget(null)}
        onConfirm={onDeactivate}
      />
    </div>
  )
}
