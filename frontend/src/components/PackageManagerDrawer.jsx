import {
  AlertTriangle,
  CheckCircle2,
  Download,
  LoaderCircle,
  Package,
  Search,
  Trash2,
  X,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import Button from './common/Button'
import EmptyState from './common/EmptyState'
import LoadingSkeleton from './common/LoadingSkeleton'
import StatusBadge from './common/StatusBadge'
import { useToast } from '../context/ToastContext'
import {
  changePackageVersion,
  createProject,
  exportRequirements,
  getProject,
  getRuntimeCompat,
  installPackage,
  listProjects,
  removePackage,
  searchPackages,
  updateProject,
} from '../services/packagesApi'

export default function PackageManagerDrawer({
  open,
  onClose,
  sourceCode,
  languageName,
  projectId: externalProjectId = null,
  onProjectChange,
  onPackagesChanged,
}) {
  const toast = useToast()
  const [tab, setTab] = useState('available')
  const [query, setQuery] = useState('')
  const [catalogue, setCatalogue] = useState([])
  const [project, setProject] = useState(null)
  const [runtime, setRuntime] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busyKey, setBusyKey] = useState('')
  const [jobMessage, setJobMessage] = useState('')
  const [selectedVersions, setSelectedVersions] = useState({})

  const isPython = /python/i.test(languageName || '')

  const load = async () => {
    setLoading(true)
    try {
      const [compat, search, projects] = await Promise.all([
        getRuntimeCompat(),
        searchPackages(query.trim() || undefined),
        listProjects(),
      ])
      setRuntime(compat)
      setCatalogue(search.items || [])

      let current = null
      if (externalProjectId) {
        current = await getProject(externalProjectId)
      } else {
        current = projects.items?.[0] || null
      }
      if (!current) {
        current = await createProject({
          name: 'Code Studio Project',
          description: 'Auto-created for package management',
          source_code: sourceCode || null,
        })
      } else if (sourceCode != null) {
        current = await updateProject(current.id, { source_code: sourceCode })
      } else {
        current = await getProject(current.id)
      }
      setProject(current)
      onProjectChange?.(current)

      const versions = {}
      for (const pkg of search.items || []) {
        versions[pkg.name] = pkg.versions?.[0]?.version || ''
      }
      for (const dep of current.dependencies || []) {
        versions[dep.package_name] = dep.locked_version
      }
      setSelectedVersions(versions)
    } catch (err) {
      toast.error(err.message || 'Failed to load packages')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (open && isPython) load()
  }, [open, isPython])

  const installedNames = useMemo(
    () => new Set((project?.dependencies || []).map((d) => d.package_name)),
    [project],
  )

  const onSearch = async () => {
    setLoading(true)
    try {
      const search = await searchPackages(query.trim() || undefined)
      setCatalogue(search.items || [])
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  const onInstall = async (pkg) => {
    if (!project) return
    const version = selectedVersions[pkg.name] || pkg.versions?.[0]?.version
    setBusyKey(`install:${pkg.name}`)
    setJobMessage(`Validating ${pkg.name}…`)
    try {
      const job = await installPackage(project.id, {
        package_name: pkg.name,
        version: version || null,
      })
      setJobMessage(job.message || job.status)
      if (job.status === 'failed' || job.status === 'blocked') {
        toast.error(job.message || 'Install failed')
      } else if (job.status === 'conflict') {
        toast.error(job.message || 'Dependency warnings')
      } else {
        toast.success(job.message || 'Package locked in project')
      }
      const refreshed = await getProject(project.id)
      setProject(refreshed)
      onProjectChange?.(refreshed)
      await onPackagesChanged?.(refreshed)
    } catch (err) {
      toast.error(err.message)
      setJobMessage(err.message)
    } finally {
      setBusyKey('')
    }
  }

  const onRemove = async (dep) => {
    if (!project) return
    setBusyKey(`remove:${dep.package_name}`)
    try {
      const refreshed = await removePackage(project.id, dep.package_name)
      setProject(refreshed)
      onProjectChange?.(refreshed)
      await onPackagesChanged?.(refreshed)
      toast.success(`Removed ${dep.package_name}`)
      setJobMessage(`Removed ${dep.package_name} from lockfile`)
    } catch (err) {
      toast.error(err.message)
    } finally {
      setBusyKey('')
    }
  }

  const onChangeVersion = async (dep) => {
    if (!project) return
    const version = selectedVersions[dep.package_name]
    if (!version) return
    setBusyKey(`version:${dep.package_name}`)
    try {
      const job = await changePackageVersion(project.id, dep.package_name, version)
      setJobMessage(job.message || job.status)
      toast.success(job.message || 'Version updated')
      const refreshed = await getProject(project.id)
      setProject(refreshed)
      onProjectChange?.(refreshed)
      await onPackagesChanged?.(refreshed)
    } catch (err) {
      toast.error(err.message)
    } finally {
      setBusyKey('')
    }
  }

  const onExport = async () => {
    if (!project) return
    try {
      const data = await exportRequirements(project.id)
      const blob = new Blob([data.content], { type: 'text/plain;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${project.slug}-requirements.txt`
      a.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      toast.error(err.message)
    }
  }

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/40">
      <button type="button" className="flex-1 cursor-default" aria-label="Close overlay" onClick={onClose} />
      <aside className="flex h-full w-full max-w-xl flex-col border-l border-[var(--border)] bg-[var(--card)] shadow-2xl">
        <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3">
          <div className="flex items-center gap-2">
            <div className="rounded-lg bg-[var(--accent-soft)] p-2 text-[var(--accent)]">
              <Package className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm font-semibold">Package Manager</h2>
              <p className="text-xs text-[var(--muted)]">
                {project ? `${project.dependency_count} locked` : 'Loading…'} · Python catalogue
              </p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-2 text-[var(--muted)] hover:bg-[var(--panel-2)]">
            <X className="h-4 w-4" />
          </button>
        </div>

        {!isPython ? (
          <div className="p-6">
            <EmptyState
              title="Python only"
              description="Package management is available when a Python language is selected."
            />
          </div>
        ) : (
          <>
            <div className="space-y-3 border-b border-[var(--border)] px-4 py-3">
              <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                {runtime?.enhanced_execution_enabled ? (
                  <>
                    Use the Studio <strong>Python Enhanced</strong> runtime to execute approved
                    packages. Python Standard (Judge0) still has no third-party libraries.
                  </>
                ) : (
                  <>
                    Packages update the project lockfile and analysis environment.
                    Enhanced execution is currently <strong>disabled</strong>.
                  </>
                )}
              </div>
              <div className="flex gap-2">
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--muted)]" />
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && onSearch()}
                    placeholder="Search approved packages"
                    className="h-10 w-full rounded-xl border border-[var(--border)] bg-[var(--panel-2)] pl-9 pr-3 text-sm outline-none ring-[var(--accent)] focus:ring-2"
                  />
                </div>
                <Button variant="secondary" onClick={onSearch}>
                  Search
                </Button>
                <Button variant="secondary" onClick={onExport} title="Export requirements.txt">
                  <Download className="h-4 w-4" />
                </Button>
              </div>
              <div className="flex gap-2 text-sm">
                <button
                  type="button"
                  onClick={() => setTab('available')}
                  className={`rounded-lg px-3 py-1.5 ${tab === 'available' ? 'bg-[var(--accent-soft)] text-[var(--accent)]' : 'text-[var(--muted)]'}`}
                >
                  Available
                </button>
                <button
                  type="button"
                  onClick={() => setTab('installed')}
                  className={`rounded-lg px-3 py-1.5 ${tab === 'installed' ? 'bg-[var(--accent-soft)] text-[var(--accent)]' : 'text-[var(--muted)]'}`}
                >
                  Installed ({project?.dependency_count || 0})
                </button>
              </div>
              {jobMessage && (
                <div className="rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3 py-2 text-xs text-[var(--muted)]">
                  {busyKey ? <LoaderCircle className="mr-2 inline h-3.5 w-3.5 spin-slow" /> : null}
                  {jobMessage}
                </div>
              )}
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto p-4">
              {loading ? (
                <div className="space-y-3">
                  <LoadingSkeleton className="h-24" />
                  <LoadingSkeleton className="h-24" />
                </div>
              ) : tab === 'available' ? (
                catalogue.length === 0 ? (
                  <EmptyState title="No packages found" description="Try another search term." />
                ) : (
                  <div className="space-y-3">
                    {catalogue.map((pkg) => {
                      const installed = installedNames.has(pkg.name)
                      return (
                        <div key={pkg.id} className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
                          <div className="flex items-start justify-between gap-3">
                            <div>
                              <div className="font-medium">{pkg.name}</div>
                              <p className="mt-1 text-xs text-[var(--muted)]">{pkg.summary}</p>
                            </div>
                            <StatusBadge status={installed ? 'Locked' : 'Approved'} />
                          </div>
                          <div className="mt-3 flex flex-wrap items-center gap-2">
                            <select
                              value={selectedVersions[pkg.name] || ''}
                              onChange={(e) =>
                                setSelectedVersions((prev) => ({ ...prev, [pkg.name]: e.target.value }))
                              }
                              className="h-9 rounded-lg border border-[var(--border)] bg-[var(--card)] px-2 text-xs"
                            >
                              {(pkg.versions || []).map((v) => (
                                <option key={v.id} value={v.version}>
                                  {v.version}
                                  {v.requires_python ? ` (${v.requires_python})` : ''}
                                </option>
                              ))}
                            </select>
                            <Button
                              size="sm"
                              disabled={Boolean(busyKey)}
                              loading={busyKey === `install:${pkg.name}`}
                              onClick={() => onInstall(pkg)}
                            >
                              {installed ? 'Update lock' : 'Install'}
                            </Button>
                          </div>
                          {(pkg.versions?.[0]?.dependencies_json?.requires || []).length > 0 && (
                            <p className="mt-2 text-[11px] text-[var(--muted)]">
                              Declares: {(pkg.versions[0].dependencies_json.requires || []).join(', ')}
                            </p>
                          )}
                        </div>
                      )
                    })}
                  </div>
                )
              ) : (project?.dependencies || []).length === 0 ? (
                <EmptyState
                  title="No locked packages"
                  description="Install from the Available tab, then run with Python Enhanced for imports."
                />
              ) : (
                <div className="space-y-3">
                  {project.dependencies.map((dep) => (
                    <div key={dep.id} className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <div className="font-medium">{dep.package_name}</div>
                          <p className="mt-1 text-xs text-[var(--muted)]">{dep.summary || '—'}</p>
                          <p className="mt-1 text-[11px] text-[var(--muted)]">
                            Status: {dep.installation_status || dep.status} · v{dep.locked_version}
                          </p>
                          <p className="mt-1 text-[11px] text-[var(--muted)]">
                            Analysis: {dep.analysis_available ? 'available' : 'not ready'} · Execution:{' '}
                            {dep.execution_available ? 'available (Enhanced)' : 'not available'}
                          </p>
                          {dep.compatibility && (
                            <p className="mt-1 text-[11px] text-amber-200/90">{dep.compatibility}</p>
                          )}
                          {dep.analysis_available && !dep.execution_available && (
                            <p className="mt-1 text-[11px] text-amber-300">
                              IntelliSense only — execution not supported for this pin on the active runtime.
                            </p>
                          )}
                        </div>
                        {dep.execution_available ? (
                          <span className="inline-flex items-center gap-1 text-xs text-emerald-300">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Executable
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-xs text-amber-300">
                            <AlertTriangle className="h-3.5 w-3.5" /> Analysis / lock
                          </span>
                        )}
                      </div>
                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        <select
                          value={selectedVersions[dep.package_name] || dep.locked_version}
                          onChange={(e) =>
                            setSelectedVersions((prev) => ({
                              ...prev,
                              [dep.package_name]: e.target.value,
                            }))
                          }
                          className="h-9 rounded-lg border border-[var(--border)] bg-[var(--card)] px-2 text-xs"
                        >
                          <option value={dep.locked_version}>{dep.locked_version}</option>
                          {(catalogue.find((p) => p.name === dep.package_name)?.versions || [])
                            .filter((v) => v.version !== dep.locked_version)
                            .map((v) => (
                              <option key={v.id} value={v.version}>
                                {v.version}
                              </option>
                            ))}
                        </select>
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={Boolean(busyKey)}
                          loading={busyKey === `version:${dep.package_name}`}
                          onClick={() => onChangeVersion(dep)}
                        >
                          Change version
                        </Button>
                        <Button
                          size="sm"
                          variant="danger"
                          disabled={Boolean(busyKey)}
                          loading={busyKey === `remove:${dep.package_name}`}
                          onClick={() => onRemove(dep)}
                        >
                          <Trash2 className="h-3.5 w-3.5" /> Remove
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </aside>
    </div>
  )
}
