import { useEffect, useMemo, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import Navbar from '../components/dashboard/Navbar'
import Sidebar from '../components/dashboard/Sidebar'
import { useAuth } from '../context/AuthContext'
import { listApplications } from '../services/applicationsApi'
import { getOverview } from '../services/dashboardApi'

const TITLE_MAP = {
  '/dashboard': ['Dashboard', 'Overview'],
  '/dashboard/compiler': ['Dashboard', 'Code Studio'],
  '/dashboard/applications': ['Dashboard', 'Applications'],
  '/dashboard/api-keys': ['Dashboard', 'API Keys'],
  '/dashboard/usage': ['Dashboard', 'Usage Analytics'],
  '/dashboard/executions': ['Dashboard', 'Execution Logs'],
  '/dashboard/documentation': ['Dashboard', 'API Documentation'],
  '/dashboard/sdks': ['Dashboard', 'SDKs & Integrations'],
  '/dashboard/embeds': ['Dashboard', 'Embed Manager'],
  '/dashboard/assessments': ['Dashboard', 'Assessments'],
  '/dashboard/integrations': ['Dashboard', 'SDKs & Integrations'],
  '/dashboard/playground': ['Dashboard', 'API Playground'],
  '/dashboard/billing': ['Dashboard', 'Billing & Plans'],
  '/dashboard/settings': ['Dashboard', 'Settings'],
}

export default function DeveloperLayout() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [collapsed, setCollapsed] = useState(false)
  const [applications, setApplications] = useState([])
  const [selectedAppId, setSelectedAppId] = useState(null)
  const [quota, setQuota] = useState(null)

  useEffect(() => {
    let alive = true
    ;(async () => {
      try {
        const [apps, overview] = await Promise.all([
          listApplications(),
          getOverview(),
        ])
        if (!alive) return
        setApplications(apps)
        setQuota(overview.kpis)
      } catch {
        if (!alive) return
        setApplications([])
      }
    })()
    return () => {
      alive = false
    }
  }, [location.pathname])

  const crumbs = TITLE_MAP[location.pathname] || ['Dashboard']
  const title = crumbs[crumbs.length - 1]
  const isCompiler = location.pathname === '/dashboard/compiler'

  const outletContext = useMemo(
    () => ({
      applications,
      selectedAppId,
      setSelectedAppId,
      refreshApplications: async () => {
        const apps = await listApplications()
        setApplications(apps)
        return apps
      },
    }),
    [applications, selectedAppId],
  )

  return (
    <div className="flex h-full min-h-0 bg-[var(--bg)] text-[var(--text)]">
      <Sidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed((value) => !value)}
        quota={quota}
        onLogout={() => {
          logout()
          navigate('/login')
        }}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <Navbar
          title={title}
          crumbs={crumbs}
          applications={applications}
          selectedAppId={selectedAppId}
          onSelectApp={setSelectedAppId}
        />
        <main
          className={`min-h-0 flex-1 ${
            isCompiler
              ? 'overflow-hidden p-3 sm:p-4'
              : 'overflow-auto p-4 sm:p-6'
          }`}
        >
          <div
            className={`page-enter mx-auto ${
              isCompiler ? 'flex h-full min-h-0 max-w-none flex-col' : 'max-w-[1400px]'
            }`}
          >
            <Outlet context={outletContext} />
          </div>
        </main>
      </div>
    </div>
  )
}
