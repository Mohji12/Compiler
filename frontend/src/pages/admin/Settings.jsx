import { Shield } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'

export default function AdminSettings() {
  const { user } = useAuth()

  return (
    <div className="space-y-4">
      <div className="card p-5">
        <div className="mb-4 flex items-center gap-3">
          <div className="rounded-lg bg-[var(--accent-soft)] p-2 text-[var(--accent)]">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold">Admin settings</h2>
            <p className="text-sm text-[var(--muted)]">
              Platform configuration that is available without payment or cloud integrations.
            </p>
          </div>
        </div>

        <dl className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
            <dt className="text-xs uppercase tracking-wide text-[var(--muted)]">Signed in as</dt>
            <dd className="mt-1 text-sm font-medium">{user?.email}</dd>
          </div>
          <div className="rounded-xl border border-[var(--border)] bg-[var(--panel-2)] p-3">
            <dt className="text-xs uppercase tracking-wide text-[var(--muted)]">Role</dt>
            <dd className="mt-1 text-sm font-medium">Super Admin</dd>
          </div>
        </dl>
      </div>

      <div className="card space-y-3 p-5">
        <h3 className="text-sm font-semibold">Operational notes</h3>
        <ul className="list-disc space-y-2 pl-5 text-sm text-[var(--muted)]">
          <li>
            Bootstrap additional Super Admins with{' '}
            <code className="rounded bg-[var(--panel-2)] px-1.5 py-0.5 text-xs">
              python scripts/create_superadmin.py
            </code>
            . Credentials are never hardcoded.
          </li>
          <li>Public registration cannot assign administrator roles.</li>
          <li>Payment gateways and AWS deployment are intentionally not configured yet.</li>
          <li>
            Developer dashboard remains at{' '}
            <Link to="/dashboard" className="text-[var(--accent)] hover:underline">
              /dashboard
            </Link>
            .
          </li>
        </ul>
      </div>
    </div>
  )
}
