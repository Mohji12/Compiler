import { Navigate, Outlet, useLocation } from 'react-router-dom'
import LoadingSkeleton from '../components/common/LoadingSkeleton'
import { useAuth } from '../context/AuthContext'

export default function AdminRoute() {
  const { isAuthenticated, loading, user } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center p-8">
        <div className="w-full max-w-md space-y-3">
          <LoadingSkeleton className="h-10 w-full" />
          <LoadingSkeleton className="h-32 w-full" />
        </div>
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }

  if (!user?.is_superuser) {
    return <Navigate to="/dashboard" replace />
  }

  return <Outlet />
}
