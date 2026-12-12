import { useState } from 'react'
import Button from '../../components/common/Button'
import ConfirmDialog from '../../components/common/ConfirmDialog'
import { useAuth } from '../../context/AuthContext'
import { useTheme } from '../../context/ThemeContext'
import { useToast } from '../../context/ToastContext'
import { setAccountActive } from '../../services/authApi'
import { loadFontSize, saveFontSize } from '../../utils/storage'

const TABS = ['Profile', 'Security', 'Preferences', 'Account']

export default function Settings() {
  const { user, refreshUser, logout } = useAuth()
  const { theme, setTheme } = useTheme()
  const toast = useToast()
  const [tab, setTab] = useState('Profile')
  const [fontSize, setFontSize] = useState(() => loadFontSize())
  const [confirmDeactivate, setConfirmDeactivate] = useState(false)
  const [busy, setBusy] = useState(false)

  const onSavePreferences = () => {
    saveFontSize(fontSize)
    toast.success('Preferences saved locally')
  }

  const onDeactivate = async () => {
    setBusy(true)
    try {
      await setAccountActive(false)
      toast.success('Account deactivated')
      setConfirmDeactivate(false)
      logout()
    } catch (err) {
      toast.error(err.message || 'Failed to deactivate account')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold">Settings</h2>
        <p className="text-sm text-[var(--muted)]">
          Manage profile preferences. Only actions backed by real APIs are enabled.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {TABS.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setTab(item)}
            className={`rounded-lg px-3 py-2 text-sm ${
              tab === item
                ? 'bg-[var(--accent-soft)] text-[var(--accent)]'
                : 'bg-[var(--card)] text-[var(--muted)] border border-[var(--border)]'
            }`}
          >
            {item}
          </button>
        ))}
      </div>

      <div className="card p-5">
        {tab === 'Profile' && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name" value={user?.full_name || '—'} />
            <Field label="Email" value={user?.email || '—'} />
            <Field
              label="Account created"
              value={user?.created_at ? new Date(user.created_at).toLocaleString() : '—'}
            />
            <Field label="Status" value={user?.is_active ? 'Active' : 'Inactive'} />
            <p className="sm:col-span-2 text-xs text-[var(--muted)]">
              Profile update and avatar upload endpoints are not available yet.
            </p>
          </div>
        )}

        {tab === 'Security' && (
          <div className="space-y-3 text-sm text-[var(--muted)]">
            <p>Change password is unavailable because the backend has no password-change endpoint.</p>
            <p>Active session listing and logout-all-devices are also not implemented yet.</p>
            <Button
              variant="secondary"
              onClick={() => {
                logout()
                toast.info('Signed out of this browser session')
              }}
            >
              Logout this session
            </Button>
          </div>
        )}

        {tab === 'Preferences' && (
          <div className="space-y-4">
            <label className="block text-sm">
              <span className="mb-1.5 block font-medium">Theme</span>
              <select
                value={theme}
                onChange={(event) => setTheme(event.target.value)}
                className="h-10 rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3"
              >
                <option value="dark">Dark</option>
                <option value="light">Light</option>
              </select>
            </label>
            <label className="block text-sm">
              <span className="mb-1.5 block font-medium">Editor font size</span>
              <input
                type="range"
                min="12"
                max="22"
                value={fontSize}
                onChange={(event) => setFontSize(Number(event.target.value))}
                className="w-full accent-[var(--accent)]"
              />
              <div className="mt-1 text-xs text-[var(--muted)]">{fontSize}px</div>
            </label>
            <Button onClick={onSavePreferences}>Save preferences</Button>
          </div>
        )}

        {tab === 'Account' && (
          <div className="space-y-4">
            <p className="text-sm text-[var(--muted)]">
              You can deactivate your account through the existing activation endpoint.
              Account deletion is not supported yet.
            </p>
            <Button variant="danger" onClick={() => setConfirmDeactivate(true)}>
              Deactivate account
            </Button>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={confirmDeactivate}
        title="Deactivate account?"
        message="You will be signed out and will no longer be able to log in until an administrator reactivates the account."
        confirmLabel="Deactivate"
        loading={busy}
        onClose={() => setConfirmDeactivate(false)}
        onConfirm={onDeactivate}
      />
    </div>
  )
}

function Field({ label, value }) {
  return (
    <div>
      <div className="mb-1 text-xs text-[var(--muted)]">{label}</div>
      <div className="rounded-lg border border-[var(--border)] bg-[var(--panel-2)] px-3 py-2 text-sm">
        {value}
      </div>
    </div>
  )
}
