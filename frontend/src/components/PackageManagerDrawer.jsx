import {
  AlertTriangle,
  CheckCircle2,
  Download,
  LoaderCircle,
  Package,
  RefreshCw,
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
import { refreshAnalysisEnv } from '../services/lspClient'
import {
  changePackageVersion,
  createProject,
  exportRequirements,
  getPackageVersions,
  getProject,
  getRuntimeCompat,
  installPackage,
  listProjects,
  removePackage,
  searchPackages,
  updateProject,
} from '../services/packagesApi'

function installationLabel(status) {
  switch (status) {
    case 'available_for_execution':
      return 'Execution ready'
    case 'available_for_analysis':
      return 'Analysis ready'
    case 'prepared':
      return 'Lockfile only'
    case 'failed':
      return 'Installation failed'
    case 'conflict':
      return 'Dependency conflict'
    default:
      return status || 'Unknown'
  }
}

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
  const [depVersions, setDepVersions] = useState({})

  const isPython = /python/i.test(languageName || '')

  const preinstalled = useMemo(
    () => runtime?.preinstalled_packages || [],
    [runtime],
  )

  const bakedMap = useMemo(() => {
    const map = {}
    for (const item of preinstalled) {
      map[item.name] = item.version
      map[item.normalized_name] = item.version
    }
    return map
  }, [preinstalled])

  const analysisReady = project?.lockfile_json?.analysis_ready === true
  const analysisStale = project?.lockfile_json?.analysis_ready === false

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
        versions[pkg.name] = pkg.baked_version || pkg.versions?.[0]?.version || ''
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

  useEffect(() => {
    if (!open || tab !== 'project' || !project?.dependencies?.length) return undefined
    let cancelled = false
    ;(async () => {
      const next = { ...depVersions }
      for (const dep of project.dependencies) {
        if (next[dep.package_name]) continue
        try {
          const data = await getPackageVersions(dep.package_name)
          if (!cancelled) next[dep.package_name] = data.versions || []
        } catch {
          if (!cancelled) next[dep.package_name] = []
        }
      }
      if (!cancelled) setDepVersions(next)
    })()
    return () => {
      cancelled = true
    }
  }, [open, tab, project?.id, project?.dependency_count])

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

  const afterMutation = async (refreshed) => {
    setProject(refreshed)
    onProjectChange?.(refreshed)
    await onPackagesChanged?.(refreshed)
  }

  const onInstall = async (pkg) => {
    if (!project) return
    const version = selectedVersions[pkg.name] || pkg.baked_version || pkg.versions?.[0]?.version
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
      await afterMutation(await getProject(project.id))
    } catch (err) {
      toast.error(err.message)
      setJobMessage(err.message)
    } finally {
      setBusyKey('')
    }
  }

  const onRemove = async (dep) => {
    if (!project) return
    const baked = bakedMap[dep.package_name]
    if (baked && baked === dep.locked_version) {
      // Removing only drops the lockfile row — never uninstalls the Enhanced bake.
      setJobMessage(
        `${dep.package_name} stays preinstalled on Python Enhanced; removing the project lock only.`,
      )
    }
    setBusyKey(`remove:${dep.package_name}`)
    try {
      const refreshed = await removePackage(project.id, dep.package_name)
      await afterMutation(refreshed)
      toast.success(
        baked
          ? `Removed ${dep.package_name} from project lock (runtime package unchanged)`
          : `Removed ${dep.package_name}`,
      )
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
    const baked = bakedMap[dep.package_name]
    if (baked && version !== baked) {
      toast.error(
        `${dep.package_name} is preinstalled at ${baked}. Choose that version or remove the project lock.`,
      )
      return
    }
    setBusyKey(`version:${dep.package_name}`)
    try {
      const job = await changePackageVersion(project.id, dep.package_name, version)
      setJobMessage(job.message || job.status)
      if (job.status === 'failed' || job.status === 'blocked' || job.status === 'conflict') {
        toast.error(job.message || 'Version change rejected')
      } else {
        toast.success(job.message || 'Version updated')
      }
      await afterMutation(await getProject(project.id))
    } catch (err) {
      toast.error(err.message)
    } finally {
      setBusyKey('')
    }
  }

  const onRetryAnalysis = async () => {
    if (!project?.id) return
    setBusyKey('retry-analysis')
    setJobMessage('Refreshing analysis environment…')
    try {
      const result = await refreshAnalysisEnv(project.id)
      setJobMessage(result.message || (result.ok ? 'Analysis ready' : 'Refresh failed'))
      if (!result.ok) {
        toast.error(result.message || 'Analysis refresh failed')
      } else {
        toast.success(result.message || 'Analysis environment refreshed')
        window.dispatchEvent(
          new CustomEvent('btccode:packages-changed', {
            detail: { projectId: project.id, reconnect: true, ok: true },
          }),
        )
      }
      await afterMutation(await getProject(project.id))
    } catch (err) {
      toast.error(err.message)
      setJobMessage(err.message)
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
                {project ? `${project.dependency_count} locked` : 'Loading…'} ·{' '}
                {preinstalled.length} preinstalled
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
                    Use <strong>Python Enhanced</strong> to execute approved packages. Preinstalled
                    packages already have IntelliSense — locking them is optional.
                  </>
                ) : (
                  <>
                    Packages update the project lockfile and analysis environment. Enhanced
                    execution is currently <strong>disabled</strong>.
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
                    placeholder="Search approved packages (e.g. sklearn)"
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
              <div className="flex flex-wrap gap-2 text-sm">
                <button
                  type="button"
                  onClick={() => setTab('available')}
                  className={`rounded-lg px-3 py-1.5 ${tab === 'available' ? 'bg-[var(--accent-soft)] text-[var(--accent)]' : 'text-[var(--muted)]'}`}
                >
                  Available
                </button>
                <button
                  type="button"
                  onClick={() => setTab('preinstalled')}
                  className={`rounded-lg px-3 py-1.5 ${tab === 'preinstalled' ? 'bg-[var(--accent-soft)] text-[var(--accent)]' : 'text-[var(--muted)]'}`}
                >
                  Preinstalled ({preinstalled.length})
                </button>
                <button
                  type="button"
                  onClick={() => setTab('project')}
                  className={`rounded-lg px-3 py-1.5 ${tab === 'project' ? 'bg-[var(--accent-soft)] text-[var(--accent)]' : 'text-[var(--muted)]'}`}
                >
                  Project ({project?.dependency_count || 0})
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
                      const badge = pkg.runtime_preinstalled
                        ? 'Preinstalled'
                        : installed
                          ? 'Locked'
                          : 'Approved'
                      return (
                        <div key={pkg.id} className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
                          <div className="flex items-start justify-between gap-3">
                            <div>
                              <div className="font-medium">{pkg.name}</div>
                              <p className="mt-1 text-xs text-[var(--muted)]">{pkg.summary}</p>
                              <p className="mt-1 text-[11px] text-[var(--muted)]">
                                Import: <code>{pkg.import_name || pkg.name}</code>
                                {pkg.baked_version ? ` · baked ${pkg.baked_version}` : ''}
                              </p>
                              <p className="mt-1 text-[11px] text-[var(--muted)]">
                                Analysis: {pkg.analysis_available ? 'ready' : 'lock / overlay'} ·
                                Execution:{' '}
                                {pkg.execution_available ? 'ready (Enhanced)' : 'not executable'}
                              </p>
                            </div>
                            <StatusBadge status={badge} />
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
                                  {pkg.baked_version === v.version ? ' (preinstalled)' : ''}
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
                              {installed ? 'Update lock' : pkg.runtime_preinstalled ? 'Lock (optional)' : 'Install'}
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
              ) : tab === 'preinstalled' ? (
                preinstalled.length === 0 ? (
                  <EmptyState
                    title="No preinstalled packages"
                    description="Enhanced runtime pins are not available on this host."
                  />
                ) : (
                  <div className="space-y-3">
                    <p className="text-xs text-[var(--muted)]">
                      These packages are baked into Python Enhanced. They cannot be uninstalled from
                      the runtime. IntelliSense works without adding them to the project lockfile.
                    </p>
                    {preinstalled.map((pkg) => (
                      <div key={pkg.name} className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
                        <div className="flex items-start justify-between gap-3">
                          <div>
                            <div className="font-medium">{pkg.name}</div>
                            <p className="mt-1 text-xs text-[var(--muted)]">{pkg.summary}</p>
                            <p className="mt-1 text-[11px] text-[var(--muted)]">
                              v{pkg.version} · import <code>{pkg.import_name}</code>
                            </p>
                            <p className="mt-1 text-[11px] text-[var(--muted)]">
                              Analysis:{' '}
                              {pkg.analysis_available
                                ? pkg.analysis_verified_on_disk === false
                                  ? 'configured (disk not verified here)'
                                  : 'ready'
                                : 'not ready'}{' '}
                              · Execution:{' '}
                              {pkg.execution_available ? 'ready (Enhanced)' : 'not available'}
                            </p>
                          </div>
                          <StatusBadge status="Preinstalled" />
                        </div>
                      </div>
                    ))}
                  </div>
                )
              ) : (
                <>
                  {analysisStale && (
                    <div className="mb-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-100">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span>Analysis environment is not ready for this lockfile.</span>
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={Boolean(busyKey)}
                          loading={busyKey === 'retry-analysis'}
                          onClick={onRetryAnalysis}
                        >
                          <RefreshCw className="h-3.5 w-3.5" /> Retry analysis
                        </Button>
                      </div>
                    </div>
                  )}
                  {analysisReady && (
                    <p className="mb-3 text-xs text-emerald-300">Analysis environment ready for this project.</p>
                  )}
                  {(project?.dependencies || []).length === 0 ? (
                    <EmptyState
                      title="No project dependencies"
                      description="Preinstalled Enhanced packages already work in IntelliSense. Lock optional packages from Available."
                    />
                  ) : (
                    <div className="space-y-3">
                      {project.dependencies.map((dep) => {
                        const baked = bakedMap[dep.package_name]
                        const isBakedPin = Boolean(baked && baked === dep.locked_version)
                        const versions =
                          depVersions[dep.package_name] ||
                          catalogue.find((p) => p.name === dep.package_name)?.versions ||
                          []
                        return (
                          <div key={dep.id} className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
                            <div className="flex items-start justify-between gap-3">
                              <div>
                                <div className="font-medium">{dep.package_name}</div>
                                <p className="mt-1 text-xs text-[var(--muted)]">{dep.summary || '—'}</p>
                                <p className="mt-1 text-[11px] text-[var(--muted)]">
                                  {installationLabel(dep.installation_status)} · v{dep.locked_version}
                                  {dep.import_name ? (
                                    <>
                                      {' '}
                                      · import <code>{dep.import_name}</code>
                                    </>
                                  ) : null}
                                </p>
                                <p className="mt-1 text-[11px] text-[var(--muted)]">
                                  Analysis: {dep.analysis_available ? 'ready' : 'not ready'} · Execution:{' '}
                                  {dep.execution_available ? 'ready (Enhanced)' : 'not available'}
                                </p>
                                {isBakedPin && (
                                  <p className="mt-1 text-[11px] text-[var(--muted)]">
                                    Preinstalled on Enhanced — remove only clears the project lock.
                                  </p>
                                )}
                                {dep.compatibility && (
                                  <p className="mt-1 text-[11px] text-amber-200/90">{dep.compatibility}</p>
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
                                {versions
                                  .filter((v) => v.version !== dep.locked_version)
                                  .map((v) => (
                                    <option key={v.id || v.version} value={v.version}>
                                      {v.version}
                                      {baked === v.version ? ' (preinstalled)' : ''}
                                    </option>
                                  ))}
                              </select>
                              <Button
                                size="sm"
                                variant="secondary"
                                disabled={Boolean(busyKey) || isBakedPin}
                                loading={busyKey === `version:${dep.package_name}`}
                                onClick={() => onChangeVersion(dep)}
                                title={
                                  isBakedPin
                                    ? 'Baked Enhanced pins cannot change version'
                                    : 'Change locked version'
                                }
                              >
                                Change version
                              </Button>
                              <Button
                                size="sm"
                                variant="danger"
                                disabled={Boolean(busyKey)}
                                loading={busyKey === `remove:${dep.package_name}`}
                                onClick={() => onRemove(dep)}
                                title={
                                  isBakedPin
                                    ? 'Removes project lock only; Enhanced bake stays installed'
                                    : 'Remove project dependency'
                                }
                              >
                                <Trash2 className="h-3.5 w-3.5" />{' '}
                                {isBakedPin ? 'Remove lock' : 'Remove'}
                              </Button>
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  )}
                </>
              )}
            </div>
          </>
        )}
      </aside>
    </div>
  )
}
