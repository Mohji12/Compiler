import {
  Activity,
  AppWindow,
  Gauge,
  KeyRound,
  Server,
  Users,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import StatusBadge from '../../components/common/StatusBadge'
import KPICard from '../../components/dashboard/KPICard'
import { getAdminOverview } from '../../services/adminApi'

export default function AdminOverview() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    ;(async () => {
      setLoading(true)
      setError('')
      try {
        const overview = await getAdminOverview()
        if (!alive) return
        setData(overview)
      } catch (err) {
        if (!alive) return
        setError(err.message || 'Failed to load overview')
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
        {Array.from({ length: 6 }).map((_, index) => (
          <LoadingSkeleton key={index} className="h-28" />
        ))}
      </div>
    )
  }

  if (error) {
    return <EmptyState title="Unable to load admin overview" description={error} />
  }

  const chartData = [
    { name: 'Successful', value: data.successful_executions },
    { name: 'Failed', value: data.failed_executions },
  ]

  return (
    <div className="space-y-6">
      <section className="card flex flex-col gap-3 p-5 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-xl font-semibold">Platform overview</h2>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Live metrics from the compiler platform database. No fabricated health or revenue figures.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-sm">
          <Link className="text-[var(--accent)] hover:underline" to="/admin/developers">
            Manage developers
          </Link>
          <span className="text-[var(--muted)]">·</span>
          <Link className="text-[var(--accent)] hover:underline" to="/admin/infrastructure">
            Infrastructure
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <KPICard
          icon={Users}
          label="Developers"
          value={data.total_developers}
          description={`${data.active_developers} active · ${data.suspended_developers} suspended`}
        />
        <KPICard
          icon={AppWindow}
          label="Applications"
          value={data.active_applications}
          description={`${data.total_applications} total applications`}
        />
        <KPICard
          icon={KeyRound}
          label="Active API keys"
          value={data.active_api_keys}
          description={`${data.revoked_api_keys} revoked · ${data.total_api_keys} total`}
        />
        <KPICard
          icon={Activity}
          label="Executions (30d)"
          value={data.total_executions}
          description={`${data.successful_executions} successful`}
        />
        <KPICard
          icon={Gauge}
          label="Success rate"
          value={`${data.success_rate}%`}
          description={`${data.failed_executions} failed executions`}
        />
        <KPICard
          icon={Server}
          label="Service availability"
          value={data.health?.backend || 'unknown'}
          description={`Judge0: ${data.health?.judge0 || 'unknown'}`}
        />
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <div className="card p-5">
          <h3 className="mb-4 text-sm font-semibold">Execution outcomes (30 days)</h3>
          {data.total_executions === 0 ? (
            <EmptyState title="No executions yet" description="Platform-wide execution volume will appear here." />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                  <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      background: '#0f172a',
                      border: '1px solid rgba(148,163,184,0.3)',
                      borderRadius: 12,
                    }}
                  />
                  <Bar dataKey="value" fill="#2DD4BF" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card p-5">
          <h3 className="mb-4 text-sm font-semibold">Health snapshot</h3>
          <div className="space-y-3">
            {[
              ['Backend', data.health?.backend],
              ['Judge0', data.health?.judge0],
              ['Database', data.health?.database],
              ['Workers', data.health?.workers],
            ].map(([label, status]) => (
              <div
                key={label}
                className="flex items-center justify-between rounded-xl border border-[var(--border)] bg-[var(--panel-2)] px-3 py-2.5"
              >
                <span className="text-sm text-[var(--muted)]">{label}</span>
                <StatusBadge status={status || 'unknown'} />
              </div>
            ))}
            <p className="text-xs text-[var(--muted)]">
              Worker CPU/memory metrics are shown as unavailable until a dedicated monitoring endpoint exists.
            </p>
          </div>
        </div>
      </section>
    </div>
  )
}
