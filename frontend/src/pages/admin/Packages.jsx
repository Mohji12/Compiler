import { useEffect, useState } from 'react'
import Button from '../../components/common/Button'
import EmptyState from '../../components/common/EmptyState'
import LoadingSkeleton from '../../components/common/LoadingSkeleton'
import StatusBadge from '../../components/common/StatusBadge'
import KPICard from '../../components/dashboard/KPICard'
import { useToast } from '../../context/ToastContext'
import {
  getAdminPackageCatalogue,
  getAdminPackageStats,
  listAdminInstallJobs,
  setAdminPackageApproval,
} from '../../services/packagesApi'
import { Package, ShieldAlert, ShieldCheck } from 'lucide-react'

export default function AdminPackages() {
  const toast = useToast()
  const [stats, setStats] = useState(null)
  const [catalogue, setCatalogue] = useState([])
  const [jobs, setJobs] = useState([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const [s, c, j] = await Promise.all([
        getAdminPackageStats(),
        getAdminPackageCatalogue(),
        listAdminInstallJobs({ page: 1, page_size: 20 }),
      ])
      setStats(s)
      setCatalogue(c.items || [])
      setJobs(j.items || [])
    } catch (err) {
      toast.error(err.message || 'Failed to load package admin data')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const onApproval = async (pkg, approval_status) => {
    try {
      await setAdminPackageApproval(pkg.id, approval_status)
      toast.success(`${pkg.name} → ${approval_status}`)
      await load()
    } catch (err) {
      toast.error(err.message)
    }
  }

  if (loading) {
    return (
      <div className="grid gap-4 md:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <LoadingSkeleton key={i} className="h-28" />
        ))}
      </div>
    )
  }

  if (!stats) {
    return <EmptyState title="Unable to load package stats" description="Try refreshing." />
  }

  return (
    <div className="space-y-6">
      <section className="card p-5">
        <h2 className="text-lg font-semibold">Package management</h2>
        <p className="mt-1 text-sm text-[var(--muted)]">
          Catalogue approvals and install jobs use live database data. Dependency service health and
          enhanced runtime remain unavailable until the isolated executor is deployed.
        </p>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KPICard icon={Package} label="Approved packages" value={stats.approved_packages} description={`${stats.total_packages} total`} />
        <KPICard icon={ShieldCheck} label="Approved versions" value={stats.approved_versions} description={`${stats.pending_versions} pending`} />
        <KPICard icon={ShieldAlert} label="Failed install jobs" value={stats.install_jobs_failed} description={`${stats.install_jobs_succeeded} succeeded`} />
        <KPICard
          icon={Package}
          label="Cache available"
          value={`${Math.round((stats.cache_bytes_available || 0) / 1024)} KB`}
          description={`Service: ${stats.dependency_service_health}`}
        />
      </section>

      <section className="card p-4 text-sm text-[var(--muted)]">
        Enhanced runtime enabled: <StatusBadge status={stats.enhanced_runtime_enabled ? 'Active' : 'Disabled'} />
        <span className="ml-3">Projects: {stats.total_projects}</span>
        <span className="ml-3">Locked deps: {stats.total_dependencies}</span>
      </section>

      <section className="card overflow-hidden">
        <div className="border-b border-[var(--border)] px-4 py-3 font-semibold">Approved catalogue</div>
        <div className="overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-[var(--panel-2)] text-xs uppercase text-[var(--muted)]">
              <tr>
                <th className="px-4 py-3">Package</th>
                <th className="px-4 py-3">Versions</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {catalogue.map((pkg) => (
                <tr key={pkg.id} className="border-t border-[var(--border)]">
                  <td className="px-4 py-3">
                    <div className="font-medium">{pkg.name}</div>
                    <div className="text-xs text-[var(--muted)]">{pkg.summary}</div>
                  </td>
                  <td className="px-4 py-3 text-[var(--muted)]">
                    {(pkg.versions || []).map((v) => v.version).join(', ') || '—'}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={pkg.approval_status} />
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-2">
                      <Button size="sm" variant="secondary" onClick={() => onApproval(pkg, 'approved')}>
                        Approve
                      </Button>
                      <Button size="sm" variant="danger" onClick={() => onApproval(pkg, 'blocked')}>
                        Block
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card overflow-hidden">
        <div className="border-b border-[var(--border)] px-4 py-3 font-semibold">Recent install jobs</div>
        {jobs.length === 0 ? (
          <div className="p-4">
            <EmptyState title="No install jobs" description="Jobs appear when developers lock packages." />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="bg-[var(--panel-2)] text-xs uppercase text-[var(--muted)]">
                <tr>
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Runtime ready</th>
                  <th className="px-4 py-3">Message</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((job) => (
                  <tr key={job.id} className="border-t border-[var(--border)]">
                    <td className="px-4 py-3">{job.id}</td>
                    <td className="px-4 py-3">{job.action}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={job.status} />
                    </td>
                    <td className="px-4 py-3">{job.runtime_ready ? 'yes' : 'no'}</td>
                    <td className="max-w-md truncate px-4 py-3 text-xs text-[var(--muted)]">
                      {job.message || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
