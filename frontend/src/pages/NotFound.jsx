import { Link } from 'react-router-dom'
import Button from '../components/common/Button'

export default function NotFound() {
  return (
    <div className="flex h-full items-center justify-center p-6">
      <div className="card max-w-md p-8 text-center">
        <div className="text-4xl font-semibold text-[var(--accent)]">404</div>
        <h1 className="mt-3 text-xl font-semibold">Page not found</h1>
        <p className="mt-2 text-sm text-[var(--muted)]">
          The page you requested does not exist in btcCode Studio.
        </p>
        <Link to="/dashboard" className="mt-6 inline-block">
          <Button>Back to dashboard</Button>
        </Link>
      </div>
    </div>
  )
}
