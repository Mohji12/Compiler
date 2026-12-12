import { Navigate, Outlet } from 'react-router-dom'
import LoadingSkeleton from '../components/common/LoadingSkeleton'
import { useAuth } from '../context/AuthContext'

export default function PublicRoute() {
  const { isAuthenticated, loading } = useAuth()

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center p-8">
        <LoadingSkeleton className="h-40 w-full max-w-md" />
      </div>
    )
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />
  }

  return <Outlet />
}
