import { Bell, ChevronDown, LogOut, Moon, Settings, Shield, Sun, UserRound } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { useTheme } from '../../context/ThemeContext'

export default function Navbar({ title, crumbs = [], applications = [], selectedAppId, onSelectApp }) {
  const { user, logout } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const [open, setOpen] = useState(false)
  const menuRef = useRef(null)

  useEffect(() => {
    const onClick = (event) => {
      if (menuRef.current && !menuRef.current.contains(event.target)) setOpen(false)
    }
    window.addEventListener('mousedown', onClick)
    return () => window.removeEventListener('mousedown', onClick)
  }, [])

  const initials = (user?.full_name || user?.email || 'D')
    .split(' ')
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  return (
    <header className="flex h-16 shrink-0 items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--card)] px-4 sm:px-6">
      <div className="min-w-0">
        <div className="mb-0.5 flex flex-wrap items-center gap-1 text-xs text-[var(--muted)]">
          {crumbs.map((crumb, index) => (
            <span key={crumb} className="flex items-center gap-1">
              {index > 0 && <span>/</span>}
              <span>{crumb}</span>
            </span>
          ))}
        </div>
        <h1 className="truncate text-base font-semibold text-[var(--text)] sm:text-lg">{title}</h1>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        {applications.length > 0 && (
          <select
            value={selectedAppId || ''}
            onChange={(event) => onSelectApp?.(event.target.value ? Number(event.target.value) : null)}
            className="hidden h-9 max-w-[180px] rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-2 text-xs text-[var(--text)] md:block"
          >
            <option value="">All applications</option>
            {applications.map((app) => (
              <option key={app.id} value={app.id}>
                {app.name}
              </option>
            ))}
          </select>
        )}

        <button
          type="button"
          onClick={toggleTheme}
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--panel-2)] text-[var(--text)]"
          title="Toggle theme"
        >
          {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>

        <button
          type="button"
          className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--panel-2)] text-[var(--muted)]"
          title="Notifications"
        >
          <Bell className="h-4 w-4" />
        </button>

        <div className="relative" ref={menuRef}>
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-2 py-1.5"
          >
            <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[var(--accent-soft)] text-xs font-semibold text-[var(--accent)]">
              {initials}
            </span>
            <span className="hidden max-w-[120px] truncate text-left text-xs sm:block">
              <span className="block font-medium text-[var(--text)]">{user?.full_name || 'Developer'}</span>
              <span className="block text-[var(--muted)]">{user?.email}</span>
            </span>
            <ChevronDown className="h-3.5 w-3.5 text-[var(--muted)]" />
          </button>

          {open && (
            <div className="absolute right-0 z-40 mt-2 w-56 overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-xl">
              <div className="border-b border-[var(--border)] px-3 py-3">
                <div className="text-sm font-medium text-[var(--text)]">{user?.full_name || 'Developer'}</div>
                <div className="truncate text-xs text-[var(--muted)]">{user?.email}</div>
              </div>
              {user?.is_superuser && (
                <Link
                  to="/admin"
                  onClick={() => setOpen(false)}
                  className="flex items-center gap-2 px-3 py-2.5 text-sm text-[var(--accent)] hover:bg-[var(--panel-2)]"
                >
                  <Shield className="h-4 w-4" />
                  Super Admin
                </Link>
              )}
              <Link
                to="/dashboard/settings"
                onClick={() => setOpen(false)}
                className="flex items-center gap-2 px-3 py-2.5 text-sm text-[var(--muted)] hover:bg-[var(--panel-2)] hover:text-[var(--text)]"
              >
                <Settings className="h-4 w-4" />
                Account settings
              </Link>
              <div className="flex items-center gap-2 px-3 py-2.5 text-sm text-[var(--muted)] opacity-60">
                <UserRound className="h-4 w-4" />
                Change password (unavailable)
              </div>
              <button
                type="button"
                onClick={() => {
                  setOpen(false)
                  logout()
                }}
                className="flex w-full items-center gap-2 border-t border-[var(--border)] px-3 py-2.5 text-sm text-rose-300 hover:bg-rose-500/10"
              >
                <LogOut className="h-4 w-4" />
                Logout
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
