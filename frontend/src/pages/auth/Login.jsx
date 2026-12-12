import { Eye, EyeOff } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Button from '../../components/common/Button'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'

export default function Login() {
  const { login } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const onSubmit = async (event) => {
    event.preventDefault()
    setError('')
    if (!email.trim() || !password) {
      setError('Email and password are required.')
      return
    }
    setLoading(true)
    try {
      const profile = await login({ email: email.trim(), password, remember })
      toast.success('Welcome back to btcCode Studio')
      navigate(profile?.is_superuser ? '/admin' : '/dashboard')
    } catch (err) {
      setError(err.message || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <div className="mb-8 lg:hidden">
        <div className="text-lg font-semibold text-[var(--text)]">btcCode Studio</div>
        <div className="text-sm text-[var(--muted)]">Developer platform</div>
      </div>
      <h2 className="text-2xl font-semibold text-[var(--text)]">Sign in</h2>
      <p className="mt-2 text-sm text-[var(--muted)]">
        Access your applications, API keys, and execution analytics.
      </p>

      <form onSubmit={onSubmit} className="mt-8 space-y-4">
        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">Email</span>
          <input
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="h-11 w-full rounded-xl border border-[var(--border)] bg-[var(--card)] px-3 text-sm outline-none ring-[var(--accent)] focus:ring-2"
            placeholder="developer@example.com"
          />
        </label>

        <label className="block">
          <span className="mb-1.5 block text-sm font-medium">Password</span>
          <div className="relative">
            <input
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="h-11 w-full rounded-xl border border-[var(--border)] bg-[var(--card)] px-3 pr-10 text-sm outline-none ring-[var(--accent)] focus:ring-2"
              placeholder="••••••••"
            />
            <button
              type="button"
              onClick={() => setShowPassword((value) => !value)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-[var(--muted)]"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </label>

        <div className="flex items-center justify-between gap-3 text-sm">
          <label className="inline-flex items-center gap-2 text-[var(--muted)]">
            <input
              type="checkbox"
              checked={remember}
              onChange={(event) => setRemember(event.target.checked)}
              className="rounded border-[var(--border)]"
            />
            Remember me
          </label>
          <span
            className="cursor-not-allowed text-[var(--muted)] opacity-70"
            title="Password reset is not available yet"
          >
            Forgot password?
          </span>
        </div>

        {error && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
            {error}
          </div>
        )}

        <Button type="submit" loading={loading} className="w-full">
          Sign in
        </Button>
      </form>

      <p className="mt-6 text-sm text-[var(--muted)]">
        New here?{' '}
        <Link to="/register" className="font-medium text-[var(--accent)] hover:underline">
          Create an account
        </Link>
      </p>
      <p className="mt-3 text-xs text-[var(--muted)]">
        Session strategy: JWT bearer token stored in{' '}
        {remember ? 'localStorage' : 'sessionStorage'} because the backend does not
        yet issue HttpOnly cookies.
      </p>
    </div>
  )
}
