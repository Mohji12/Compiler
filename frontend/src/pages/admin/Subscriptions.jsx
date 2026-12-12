import { Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import Modal from '../../components/common/Modal'
import StatusBadge from '../../components/common/StatusBadge'
import { useToast } from '../../context/ToastContext'
import { createAdminPlan, listAdminPlans, updateAdminPlan } from '../../services/adminApi'

const EMPTY_FORM = {
  name: '',
  slug: '',
  description: '',
  daily_execution_limit: 100,
  monthly_execution_limit: 3000,
  rate_limit_per_minute: 30,
  is_active: true,
}

export default function AdminSubscriptions() {
  const toast = useToast()
  const [plans, setPlans] = useState([])
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [busy, setBusy] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const data = await listAdminPlans()
      setPlans(Array.isArray(data) ? data : data.items || [])
    } catch (err) {
      toast.error(err.message || 'Failed to load plans')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const openCreate = () => {
    setEditing(null)
    setForm(EMPTY_FORM)
    setOpen(true)
  }

  const openEdit = (plan) => {
    setEditing(plan)
    setForm({
      name: plan.name,
      slug: plan.slug,
      description: plan.description || '',
      daily_execution_limit: plan.daily_execution_limit,
      monthly_execution_limit: plan.monthly_execution_limit,
      rate_limit_per_minute: plan.rate_limit_per_minute,
      is_active: plan.is_active,
    })
    setOpen(true)
  }

  const onSubmit = async (event) => {
    event.preventDefault()
    setBusy(true)
    try {
      const payload = {
        name: form.name.trim(),
        description: form.description.trim() || null,
        daily_execution_limit: Number(form.daily_execution_limit),
        monthly_execution_limit: Number(form.monthly_execution_limit),
        rate_limit_per_minute: Number(form.rate_limit_per_minute),
        is_active: Boolean(form.is_active),
      }
      if (editing) {
        await updateAdminPlan(editing.id, payload)
        toast.success('Plan updated')
      } else {
        await createAdminPlan({
          ...payload,
          slug: form.slug.trim().toLowerCase().replace(/\s+/g, '-'),
        })
        toast.success('Plan created')
      }
      setOpen(false)
      await load()
    } catch (err) {
      toast.error(err.message || 'Failed to save plan')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <div className="card flex items-center justify-between p-4">
        <div>
          <h2 className="text-lg font-semibold">Subscription plans</h2>
          <p className="text-sm text-[var(--muted)]">
            Configure daily, monthly, and per-minute execution limits. Payment gateways are not integrated.
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" /> New plan
        </Button>
      </div>

      {loading ? (
        <LoadingSkeleton className="h-64" />
      ) : plans.length === 0 ? (
        <EmptyState title="No plans" description="Create a subscription plan to assign quotas." />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {plans.map((plan) => (
            <div key={plan.id} className="card flex flex-col gap-3 p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-semibold">{plan.name}</h3>
                  <p className="text-xs text-[var(--muted)]">{plan.slug}</p>
                </div>
                <StatusBadge status={plan.is_active ? 'Active' : 'Inactive'} />
              </div>
              <p className="text-sm text-[var(--muted)]">{plan.description || 'No description'}</p>
              <dl className="grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded-xl bg-[var(--panel-2)] p-2">
                  <dt className="text-[var(--muted)]">Daily</dt>
                  <dd className="mt-1 text-sm font-semibold">{plan.daily_execution_limit}</dd>
                </div>
                <div className="rounded-xl bg-[var(--panel-2)] p-2">
                  <dt className="text-[var(--muted)]">Monthly</dt>
                  <dd className="mt-1 text-sm font-semibold">{plan.monthly_execution_limit}</dd>
                </div>
                <div className="rounded-xl bg-[var(--panel-2)] p-2">
                  <dt className="text-[var(--muted)]">RPM</dt>
                  <dd className="mt-1 text-sm font-semibold">{plan.rate_limit_per_minute}</dd>
                </div>
              </dl>
              <Button variant="secondary" size="sm" onClick={() => openEdit(plan)}>
                Edit plan
              </Button>
            </div>
          ))}
        </div>
      )}

      <Modal
        open={open}
        title={editing ? 'Edit plan' : 'Create plan'}
        onClose={() => !busy && setOpen(false)}
      >
        <form onSubmit={onSubmit} className="space-y-3">
          <label className="block text-sm">
            <span className="mb-1 block text-[var(--muted)]">Name</span>
            <input
              required
              value={form.name}
              onChange={(event) => setForm((prev) => ({ ...prev, name: event.target.value }))}
              className="h-10 w-full rounded-xl border border-[var(--border)] bg-[var(--card)] px-3"
            />
          </label>
          {!editing && (
            <label className="block text-sm">
              <span className="mb-1 block text-[var(--muted)]">Slug</span>
              <input
                required
                value={form.slug}
                onChange={(event) => setForm((prev) => ({ ...prev, slug: event.target.value }))}
                className="h-10 w-full rounded-xl border border-[var(--border)] bg-[var(--card)] px-3"
              />
            </label>
          )}
          <label className="block text-sm">
            <span className="mb-1 block text-[var(--muted)]">Description</span>
            <textarea
              rows={3}
              value={form.description}
              onChange={(event) => setForm((prev) => ({ ...prev, description: event.target.value }))}
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--card)] px-3 py-2"
            />
          </label>
          {[
            ['daily_execution_limit', 'Daily limit'],
            ['monthly_execution_limit', 'Monthly limit'],
            ['rate_limit_per_minute', 'Requests per minute'],
          ].map(([key, label]) => (
            <label key={key} className="block text-sm">
              <span className="mb-1 block text-[var(--muted)]">{label}</span>
              <input
                type="number"
                min="0"
                required
                value={form[key]}
                onChange={(event) => setForm((prev) => ({ ...prev, [key]: event.target.value }))}
                className="h-10 w-full rounded-xl border border-[var(--border)] bg-[var(--card)] px-3"
              />
            </label>
          ))}
          <label className="inline-flex items-center gap-2 text-sm text-[var(--muted)]">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(event) => setForm((prev) => ({ ...prev, is_active: event.target.checked }))}
            />
            Active plan
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={busy}>
              {editing ? 'Save changes' : 'Create plan'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
