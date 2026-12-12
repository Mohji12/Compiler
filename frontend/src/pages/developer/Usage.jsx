import { useEffect, useState } from 'react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import KPICard from '../../components/dashboard/KPICard'
import { getAnalytics, getOverview } from '../../services/dashboardApi'

const COLORS = ['#2DD4BF', '#3B82F6', '#F59E0B', '#A78BFA', '#F472B6', '#94A3B8', '#22C55E']

export default function Usage() {
  const [days, setDays] = useState(30)
  const [overview, setOverview] = useState(null)
  const [analytics, setAnalytics] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    ;(async () => {
      setLoading(true)
      setError('')
      try {
        const [ov, an] = await Promise.all([getOverview(), getAnalytics(days)])
        if (!alive) return
        setOverview(ov)
        setAnalytics(an)
      } catch (err) {
        if (!alive) return
        setError(err.message || 'Failed to load analytics')
      } finally {
        if (alive) setLoading(false)
      }
    })()
    return () => {
      alive = false
    }
  }, [days])

  if (loading) {
    return (
      <div className="grid gap-4 md:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <LoadingSkeleton key={i} className="h-28" />
        ))}
      </div>
    )
  }

  if (error) {
    return <EmptyState title="Unable to load usage analytics" description={error} />
  }

  const kpis = overview.kpis
  const empty = (analytics.activity || []).every((point) => point.total === 0)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">Usage Analytics</h2>
          <p className="text-sm text-[var(--muted)]">
            Metrics are aggregated from your authorized execution logs. Memory values are
            Judge0 kilobytes summed across executions.
          </p>
        </div>
        <select
          value={days}
          onChange={(event) => setDays(Number(event.target.value))}
          className="h-10 rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 text-sm"
        >
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <KPICard label="Total executions" value={kpis.total_executions} />
        <KPICard label="Successful" value={kpis.successful_executions} />
        <KPICard label="Failed" value={kpis.failed_executions} />
        <KPICard
          label="Avg execution time"
          value={kpis.average_execution_time != null ? `${kpis.average_execution_time.toFixed(3)}s` : '—'}
        />
        <KPICard
          label="Total memory"
          value={kpis.total_memory_kb != null ? `${kpis.total_memory_kb} KB` : '—'}
          description="Sum of reported memory_kb"
        />
        <KPICard label="Remaining quota" value={kpis.monthly_remaining} description="Monthly remaining" />
      </div>

      {empty ? (
        <EmptyState
          title="No execution data yet"
          description="Execute code through the developer API or Code Studio to populate analytics."
        />
      ) : (
        <>
          <div className="grid gap-4 xl:grid-cols-2">
            <div className="card p-4">
              <h3 className="mb-3 font-semibold">Daily execution activity</h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={analytics.activity}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                    <XAxis dataKey="date" tick={{ fill: 'var(--muted)', fontSize: 11 }} />
                    <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} allowDecimals={false} />
                    <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)' }} />
                    <Area type="monotone" dataKey="total" stroke="#2DD4BF" fill="#2DD4BF33" name="Total" />
                    <Area type="monotone" dataKey="successful" stroke="#22C55E" fillOpacity={0} name="Successful" />
                    <Area type="monotone" dataKey="failed" stroke="#EF4444" fillOpacity={0} name="Failed" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-4">
              <h3 className="mb-3 font-semibold">Language distribution</h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={analytics.languages} dataKey="count" nameKey="language_name" outerRadius={95}>
                      {analytics.languages.map((entry, index) => (
                        <Cell key={entry.language_id} fill={COLORS[index % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)' }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <div className="card p-4">
              <h3 className="mb-3 font-semibold">Application consumption</h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.by_application}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                    <XAxis dataKey="client_name" tick={{ fill: 'var(--muted)', fontSize: 11 }} />
                    <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} allowDecimals={false} />
                    <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)' }} />
                    <Bar dataKey="executions" fill="#3B82F6" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-4">
              <h3 className="mb-3 font-semibold">API key usage</h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.by_api_key}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                    <XAxis dataKey="key_name" tick={{ fill: 'var(--muted)', fontSize: 11 }} />
                    <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} allowDecimals={false} />
                    <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)' }} />
                    <Bar dataKey="executions" fill="#A78BFA" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <div className="card p-4">
              <h3 className="mb-3 font-semibold">Status distribution</h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={analytics.status_distribution} dataKey="count" nameKey="status" outerRadius={95}>
                      {analytics.status_distribution.map((entry, index) => (
                        <Cell key={entry.status} fill={COLORS[index % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)' }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card p-4">
              <h3 className="mb-3 font-semibold">Average execution time trend</h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={analytics.average_execution_time_trend}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                    <XAxis dataKey="date" tick={{ fill: 'var(--muted)', fontSize: 11 }} />
                    <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} />
                    <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)' }} />
                    <Area
                      type="monotone"
                      dataKey="average_execution_time"
                      stroke="#F59E0B"
                      fill="#F59E0B33"
                      name="Avg seconds"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}

      <p className="text-xs text-[var(--muted)]">
        CSV export is not available yet because the backend does not expose an export endpoint.
      </p>
    </div>
  )
}
