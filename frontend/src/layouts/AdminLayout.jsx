import { useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import AdminSidebar from '../components/admin/AdminSidebar'
import { useAuth } from '../context/AuthContext'

const TITLE_MAP = {
  '/admin': ['Admin', 'Overview'],
  '/admin/developers': ['Admin', 'Developers'],
  '/admin/applications': ['Admin', 'Applications'],
  '/admin/api-keys': ['Admin', 'API Keys'],
  '/admin/packages': ['Admin', 'Packages'],
  '/admin/executions': ['Admin', 'Executions'],
  '/admin/subscriptions': ['Admin', 'Subscriptions'],
  '/admin/infrastructure': ['Admin', 'Infrastructure'],
  '/admin/audit-logs': ['Admin', 'Audit Logs'],
  '/admin/settings': ['Admin', 'Settings'],
}

export default function AdminLayout() {
  const { logout, user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [collapsed, setCollapsed] = useState(false)

  const crumbs = TITLE_MAP[location.pathname] || ['Admin']
  const title = crumbs[crumbs.length - 1]

  return (
    <div className="flex h-full min-h-0 bg-[var(--bg)] text-[var(--text)]">
      <AdminSidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed((value) => !value)}
        onLogout={() => {
          logout()
          navigate('/login')
        }}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-[var(--border)] bg-[var(--panel)] px-4 sm:px-6">
          <div>
            <div className="text-[11px] uppercase tracking-[0.14em] text-[var(--muted)]">
              {crumbs.join(' / ')}
            </div>
            <h1 className="text-base font-semibold">{title}</h1>
          </div>
          <div className="text-right text-sm">
            <div className="font-medium">{user?.full_name || user?.email}</div>
            <div className="text-xs text-[var(--muted)]">Super Admin</div>
          </div>
        </header>
        <main className="min-h-0 flex-1 overflow-auto p-4 sm:p-6">
          <div className="page-enter mx-auto max-w-[1400px]">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
