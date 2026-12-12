import {
  Activity,
  AppWindow,
  ChevronLeft,
  ChevronRight,
  FileText,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Server,
  Settings,
  Shield,
  CreditCard,
  Package,
  Users,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'
import Button from '../common/Button'

const SECTIONS = [
  {
    label: 'Platform',
    items: [
      { to: '/admin', label: 'Overview', icon: LayoutDashboard, end: true },
      { to: '/admin/developers', label: 'Developers', icon: Users },
      { to: '/admin/applications', label: 'Applications', icon: AppWindow },
      { to: '/admin/api-keys', label: 'API Keys', icon: KeyRound },
      { to: '/admin/packages', label: 'Packages', icon: Package },
    ],
  },
  {
    label: 'Operations',
    items: [
      { to: '/admin/executions', label: 'Executions', icon: Activity },
      { to: '/admin/subscriptions', label: 'Subscriptions', icon: CreditCard },
      { to: '/admin/infrastructure', label: 'Infrastructure', icon: Server },
      { to: '/admin/audit-logs', label: 'Audit Logs', icon: FileText },
    ],
  },
  {
    label: 'System',
    items: [{ to: '/admin/settings', label: 'Settings', icon: Settings }],
  },
]

export default function AdminSidebar({ collapsed, onToggle, onLogout }) {
  return (
    <aside
      className={`flex h-full flex-col border-r border-[var(--border)] bg-[var(--sidebar)] transition-all ${
        collapsed ? 'w-[76px]' : 'w-[260px]'
      }`}
    >
      <div className="flex h-16 items-center justify-between gap-2 border-b border-[var(--border)] px-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent)]">
            <Shield className="h-5 w-5" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold">btcCode Studio</div>
              <div className="truncate text-[11px] text-[var(--muted)]">Super Admin</div>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={onToggle}
          className="rounded-lg p-1.5 text-[var(--muted)] hover:bg-[var(--panel-2)] hover:text-[var(--text)]"
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-4">
        {SECTIONS.map((section) => (
          <div key={section.label} className="mb-5">
            {!collapsed && (
              <div className="mb-2 px-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-[var(--muted)]">
                {section.label}
              </div>
            )}
            <div className="space-y-1">
              {section.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  title={item.label}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm transition ${
                      isActive
                        ? 'bg-[var(--accent-soft)] text-[var(--accent)]'
                        : 'text-[var(--muted)] hover:bg-[var(--panel-2)] hover:text-[var(--text)]'
                    } ${collapsed ? 'justify-center' : ''}`
                  }
                >
                  <item.icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-[var(--border)] p-3">
        <Button
          variant="ghost"
          size="sm"
          onClick={onLogout}
          className={collapsed ? 'w-full px-0' : 'w-full justify-start'}
          title="Logout"
        >
          <LogOut className="h-4 w-4" />
          {!collapsed && 'Logout'}
        </Button>
      </div>
    </aside>
  )
}
