import {
  Activity,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Code2,
  CreditCard,
  FileText,
  HelpCircle,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Settings,
  TerminalSquare,
  FlaskConical,
  AppWindow,
  Frame,
  ClipboardList,
  Blocks,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'
import Button from '../common/Button'

const SECTIONS = [
  {
    label: 'Workspace',
    items: [
      { to: '/dashboard', label: 'Overview', icon: LayoutDashboard, end: true },
      { to: '/dashboard/compiler', label: 'Code Studio', icon: Code2 },
      { to: '/dashboard/applications', label: 'Applications', icon: AppWindow },
      { to: '/dashboard/api-keys', label: 'API Keys', icon: KeyRound },
    ],
  },
  {
    label: 'Monitoring',
    items: [
      { to: '/dashboard/usage', label: 'Usage Analytics', icon: Activity },
      { to: '/dashboard/executions', label: 'Execution Logs', icon: FileText },
    ],
  },
  {
    label: 'Developer Tools',
    items: [
      { to: '/dashboard/documentation', label: 'API Documentation', icon: BookOpen },
      { to: '/dashboard/embeds', label: 'Embed Manager', icon: Frame },
      { to: '/dashboard/assessments', label: 'Assessments', icon: ClipboardList },
      { to: '/dashboard/integrations', label: 'SDKs & Integrations', icon: Blocks },
      { to: '/dashboard/playground', label: 'API Playground', icon: FlaskConical },
    ],
  },
  {
    label: 'Account',
    items: [
      { to: '/dashboard/billing', label: 'Billing & Plans', icon: CreditCard },
      { to: '/dashboard/settings', label: 'Settings', icon: Settings },
    ],
  },
]

export default function Sidebar({
  collapsed,
  onToggle,
  quota,
  onLogout,
}) {
  const used = quota?.monthly_used ?? 0
  const limit = quota?.monthly_limit ?? 0
  const pct = limit ? Math.min(Math.round((used / limit) * 100), 100) : 0

  return (
    <aside
      className={`flex h-full flex-col border-r border-[var(--border)] bg-[var(--sidebar)] transition-all ${
        collapsed ? 'w-[76px]' : 'w-[260px]'
      }`}
    >
      <div className="flex h-16 items-center justify-between gap-2 border-b border-[var(--border)] px-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent)]">
            <TerminalSquare className="h-5 w-5" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold">btcCode Studio</div>
              <div className="truncate text-[11px] text-[var(--muted)]">Developer Platform</div>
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
        {!collapsed && (
          <div className="mb-3 rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
            <div className="mb-1 flex items-center justify-between text-xs">
              <span className="text-[var(--muted)]">Monthly quota</span>
              <span className="font-medium text-[var(--text)]">{pct}%</span>
            </div>
            <div className="mb-2 h-1.5 overflow-hidden rounded-full bg-[var(--card)]">
              <div
                className="h-full rounded-full bg-[var(--accent)]"
                style={{ width: `${pct}%` }}
              />
            </div>
            <div className="text-[11px] text-[var(--muted)]">
              {used} / {limit || '—'} executions
            </div>
          </div>
        )}
        <div className={`flex ${collapsed ? 'flex-col' : 'items-center'} gap-2`}>
          <a
            href="mailto:support@btccode.local"
            className={`inline-flex items-center gap-2 rounded-lg px-2.5 py-2 text-sm text-[var(--muted)] hover:bg-[var(--panel-2)] hover:text-[var(--text)] ${
              collapsed ? 'justify-center' : 'flex-1'
            }`}
            title="Help & support"
          >
            <HelpCircle className="h-4 w-4" />
            {!collapsed && 'Help'}
          </a>
          <Button
            variant="ghost"
            size="sm"
            onClick={onLogout}
            className={collapsed ? 'w-full px-0' : ''}
            title="Logout"
          >
            <LogOut className="h-4 w-4" />
            {!collapsed && 'Logout'}
          </Button>
        </div>
      </div>
    </aside>
  )
}
