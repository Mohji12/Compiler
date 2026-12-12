import { useEffect, useState } from 'react'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import StatusBadge from '../../components/common/StatusBadge'
import { getOverview, getPlans } from '../../services/dashboardApi'

export default function Billing() {
  const [plans, setPlans] = useState([])
  const [overview, setOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    ;(async () => {
      try {
        const [planRows, ov] = await Promise.all([getPlans(), getOverview()])
        if (!alive) return
        setPlans(planRows)
        setOverview(ov)
      } catch (err) {
        if (!alive) return
        setError(err.message || 'Failed to load billing data')
      } finally {
        if (alive) setLoading(false)
      }
    })()
    return () => {
      alive = false
    }
  }, [])

  if (loading) {
    return (
      <div className="grid gap-4 md:grid-cols-3">
        <LoadingSkeleton className="h-40" />
        <LoadingSkeleton className="h-40" />
        <LoadingSkeleton className="h-40" />
      </div>
    )
  }

  if (error) {
    return <EmptyState title="Unable to load billing" description={error} />
  }

  const kpis = overview?.kpis

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold">Billing & Plans</h2>
        <p className="text-sm text-[var(--muted)]">
          Plan catalog is loaded from the backend. Payment checkout is not enabled yet.
        </p>
      </div>

      <div className="card p-5">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h3 className="font-semibold">Current usage envelope</h3>
          <StatusBadge status="Active" />
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Metric label="Monthly quota" value={kpis?.monthly_limit} />
          <Metric label="Monthly used" value={kpis?.monthly_used} />
          <Metric label="Daily remaining" value={kpis?.daily_remaining} />
          <Metric label="Rate limit" value={`${kpis?.rate_limit_per_minute || 0}/min`} />
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {plans.map((plan) => (
          <article key={plan.id} className="card p-5">
            <h3 className="text-lg font-semibold">{plan.name}</h3>
            <p className="mt-1 text-sm text-[var(--muted)]">
              {plan.description || 'Subscription plan'}
            </p>
            <ul className="mt-4 space-y-2 text-sm text-[var(--muted)]">
              <li>{plan.monthly_execution_limit} monthly executions</li>
              <li>{plan.daily_execution_limit} daily executions</li>
              <li>{plan.rate_limit_per_minute} requests / minute</li>
            </ul>
            <button
              type="button"
              disabled
              className="mt-5 h-10 w-full cursor-not-allowed rounded-lg border border-[var(--border)] text-sm text-[var(--muted)]"
            >
              Checkout coming soon
            </button>
          </article>
        ))}
      </div>

      <div className="card p-5">
        <h3 className="mb-2 font-semibold">Billing history</h3>
        <EmptyState
          title="Coming soon"
          description="Invoice history and payment gateway integration are intentionally disabled for this phase."
        />
      </div>
    </div>
  )
}

function Metric({ label, value }) {
  return (
    <div className="rounded-xl bg-[var(--panel-2)] p-3">
      <div className="text-xs text-[var(--muted)]">{label}</div>
      <div className="mt-1 text-lg font-semibold">{value ?? '—'}</div>
    </div>
  )
}
