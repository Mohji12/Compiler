import {
  Activity,
  AppWindow,
  Clock3,
  Gauge,
  KeyRound,
  Play,
  Plus,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import StatusBadge from '../../components/common/StatusBadge'
import KPICard from '../../components/dashboard/KPICard'
import { useAuth } from '../../context/AuthContext'
import { getOverview } from '../../services/dashboardApi'

const COLORS = ['#2DD4BF', '#3B82F6', '#F59E0B', '#A78BFA', '#F472B6', '#94A3B8']

export default function Overview() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [range, setRange] = useState(30)

  useEffect(() => {
    let alive = true
    ;(async () => {
      setLoading(true)
      setError('')
      try {
        const overview = await getOverview()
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
    return <EmptyState title="Unable to load overview" description={error} />
  }

  const kpis = data.kpis
  const activity = (data.activity || []).slice(-(range === 7 ? 7 : range === 90 ? 90 : 30))
  const today = new Date().toLocaleDateString(undefined, {
    weekday: 'long',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  })

  return (
    <div className="space-y-6">
      <section className="card flex flex-col gap-4 p-5 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-xl font-semibold">
            Welcome back, {user?.full_name || user?.email || 'Developer'}
          </h2>
          <p className="mt-1 text-sm text-[var(--muted)]">{today}</p>
          <p className="mt-2 max-w-2xl text-sm text-[var(--muted)]">
            Monitor executions, manage applications, and issue API keys for your
            Compiler-as-a-Service integrations.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/dashboard/compiler">
            <Button>
              <Play className="h-4 w-4" />
              Open Code Studio
            </Button>
          </Link>
          <Link to="/dashboard/api-keys">
            <Button variant="secondary">
              <Plus className="h-4 w-4" />
              Create API Key
            </Button>
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <KPICard icon={Activity} label="Total executions" value={kpis.total_executions} description="Last 30 days" />
        <KPICard icon={KeyRound} label="Active API keys" value={kpis.active_api_keys} description={`${kpis.total_api_keys} total keys`} />
        <KPICard icon={AppWindow} label="Applications" value={kpis.applications_count} description="Registered clients" />
        <KPICard icon={Gauge} label="Remaining quota" value={kpis.monthly_remaining} description={`${kpis.monthly_used}/${kpis.monthly_limit} monthly`} />
        <KPICard icon={Activity} label="Success rate" value={`${kpis.success_rate}%`} description={`${kpis.successful_executions} successful`} />
        <KPICard
          icon={Clock3}
          label="Avg execution time"
          value={kpis.average_execution_time != null ? `${kpis.average_execution_time.toFixed(3)}s` : '—'}
          description="Across recorded executions"
        />
      </section>

      <section className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
        <div className="card p-4">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h3 className="font-semibold">Execution activity</h3>
            <div className="flex gap-1 rounded-lg border border-[var(--border)] p-1">
              {[7, 30, 90].map((days) => (
                <button
                  key={days}
                  type="button"
                  onClick={() => setRange(days)}
                  className={`rounded-md px-2.5 py-1 text-xs ${
                    range === days
                      ? 'bg-[var(--accent-soft)] text-[var(--accent)]'
                      : 'text-[var(--muted)]'
                  }`}
                >
                  {days}d
                </button>
              ))}
            </div>
          </div>
          {activity.every((point) => point.total === 0) ? (
            <EmptyState
              title="No executions yet"
              description="Run code in Code Studio or call the developer API to populate this chart."
            />
          ) : (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={activity}>
                  <defs>
                    <linearGradient id="execFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#2DD4BF" stopOpacity={0.35} />
                      <stop offset="100%" stopColor="#2DD4BF" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                  <XAxis dataKey="date" tick={{ fill: 'var(--muted)', fontSize: 11 }} />
                  <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      background: 'var(--card)',
                      border: '1px solid var(--border)',
                      borderRadius: 12,
                    }}
                  />
                  <Area type="monotone" dataKey="total" stroke="#2DD4BF" fill="url(#execFill)" name="Total" />
                  <Area type="monotone" dataKey="successful" stroke="#22C55E" fillOpacity={0} name="Successful" />
                  <Area type="monotone" dataKey="failed" stroke="#EF4444" fillOpacity={0} name="Failed" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card p-4">
          <h3 className="mb-4 font-semibold">Language distribution</h3>
          {(data.languages || []).length === 0 ? (
            <EmptyState title="No language data" description="Executions will appear here by language ID." />
          ) : (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={data.languages} dataKey="count" nameKey="language_name" innerRadius={55} outerRadius={90}>
                    {data.languages.map((entry, index) => (
                      <Cell key={entry.language_id} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      background: 'var(--card)',
                      border: '1px solid var(--border)',
                      borderRadius: 12,
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
        <div className="card p-4">
          <h3 className="mb-3 font-semibold">Monthly quota</h3>
          <div className="mb-2 flex items-end justify-between">
            <div>
              <div className="text-2xl font-semibold">
                {kpis.monthly_used}
                <span className="text-base text-[var(--muted)]"> / {kpis.monthly_limit}</span>
              </div>
              <div className="text-xs text-[var(--muted)]">Executions consumed this month</div>
            </div>
            <div className="text-sm font-medium text-[var(--accent)]">
              {kpis.monthly_limit
                ? Math.min(Math.round((kpis.monthly_used / kpis.monthly_limit) * 100), 100)
                : 0}
              %
            </div>
          </div>
          <div className="mb-3 h-2 overflow-hidden rounded-full bg-[var(--panel-2)]">
            <div
              className="h-full rounded-full bg-[var(--accent)]"
              style={{
                width: `${
                  kpis.monthly_limit
                    ? Math.min((kpis.monthly_used / kpis.monthly_limit) * 100, 100)
                    : 0
                }%`,
              }}
            />
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-xl bg-[var(--panel-2)] p-3">
              <div className="text-xs text-[var(--muted)]">Daily remaining</div>
              <div className="font-semibold">{kpis.daily_remaining}</div>
            </div>
            <div className="rounded-xl bg-[var(--panel-2)] p-3">
              <div className="text-xs text-[var(--muted)]">Rate limit</div>
              <div className="font-semibold">{kpis.rate_limit_per_minute}/min</div>
            </div>
          </div>
          {kpis.monthly_limit && kpis.monthly_used / kpis.monthly_limit >= 0.8 && (
            <p className="mt-3 text-xs text-amber-300">
              Warning: you are approaching your monthly execution limit.
            </p>
          )}
        </div>

        <div className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3">
            <h3 className="font-semibold">Recent executions</h3>
            <Link to="/dashboard/executions" className="text-sm text-[var(--accent)] hover:underline">
              View all
            </Link>
          </div>
          {(data.recent_executions || []).length === 0 ? (
            <div className="p-4">
              <EmptyState title="No recent executions" description="Developer API or Code Studio runs will show up here." />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-[var(--panel-2)] text-xs uppercase tracking-wide text-[var(--muted)]">
                  <tr>
                    <th className="px-4 py-3">ID</th>
                    <th className="px-4 py-3">App</th>
                    <th className="px-4 py-3">Lang</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Time</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent_executions.map((row) => (
                    <tr key={row.id} className="border-t border-[var(--border)]">
                      <td className="px-4 py-3 font-mono text-xs">{row.submission_id || row.id}</td>
                      <td className="px-4 py-3">{row.client_name || row.client_id}</td>
                      <td className="px-4 py-3">{row.language_id}</td>
                      <td className="px-4 py-3">
                        <StatusBadge status={row.status} />
                      </td>
                      <td className="px-4 py-3">
                        {row.execution_time != null ? `${row.execution_time}s` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>

      <section className="card p-4">
        <h3 className="mb-3 font-semibold">System health</h3>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ['FastAPI backend', data.health?.backend],
            ['Judge0 compiler', data.health?.judge0],
            ['Application database', data.health?.database],
            ['Execution workers', data.health?.workers],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
              <div className="mb-2 text-xs text-[var(--muted)]">{label}</div>
              <StatusBadge status={value || 'unknown'} />
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
