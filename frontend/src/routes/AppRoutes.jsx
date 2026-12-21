import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import LoadingSkeleton from '../components/common/LoadingSkeleton'
import AdminLayout from '../layouts/AdminLayout'
import AuthLayout from '../layouts/AuthLayout'
import DeveloperLayout from '../layouts/DeveloperLayout'
import AdminRoute from './AdminRoute'
import ProtectedRoute from './ProtectedRoute'
import PublicRoute from './PublicRoute'

const Login = lazy(() => import('../pages/auth/Login'))
const Register = lazy(() => import('../pages/auth/Register'))
const Overview = lazy(() => import('../pages/developer/Overview'))
const Applications = lazy(() => import('../pages/developer/Applications'))
const APIKeys = lazy(() => import('../pages/developer/APIKeys'))
const Usage = lazy(() => import('../pages/developer/Usage'))
const ExecutionLogs = lazy(() => import('../pages/developer/ExecutionLogs'))
const Documentation = lazy(() => import('../pages/developer/Documentation'))
const Sdks = lazy(() => import('../pages/developer/Sdks'))
const EmbedManager = lazy(() => import('../pages/developer/EmbedManager'))
const Assessments = lazy(() => import('../pages/developer/Assessments'))
const Embed = lazy(() => import('../pages/Embed'))
const Exam = lazy(() => import('../pages/Exam'))
const Playground = lazy(() => import('../pages/developer/Playground'))
const Billing = lazy(() => import('../pages/developer/Billing'))
const Settings = lazy(() => import('../pages/developer/Settings'))
const Compiler = lazy(() => import('../pages/Compiler'))
const NotFound = lazy(() => import('../pages/NotFound'))
const AdminOverview = lazy(() => import('../pages/admin/Overview'))
const AdminDevelopers = lazy(() => import('../pages/admin/Developers'))
const AdminApplications = lazy(() => import('../pages/admin/Applications'))
const AdminApiKeys = lazy(() => import('../pages/admin/ApiKeys'))
const AdminPackages = lazy(() => import('../pages/admin/Packages'))
const AdminExecutions = lazy(() => import('../pages/admin/Executions'))
const AdminSubscriptions = lazy(() => import('../pages/admin/Subscriptions'))
const AdminInfrastructure = lazy(() => import('../pages/admin/Infrastructure'))
const AdminAuditLogs = lazy(() => import('../pages/admin/AuditLogs'))
const AdminSettings = lazy(() => import('../pages/admin/Settings'))

function LazyPage({ children }) {
  return (
    <Suspense
      fallback={
        <div className="space-y-3 p-2">
          <LoadingSkeleton className="h-10 w-1/3" />
          <LoadingSkeleton className="h-40 w-full" />
        </div>
      }
    >
      {children}
    </Suspense>
  )
}

export default function AppRoutes() {
  return (
    <Routes>
      <Route
        path="/embed/:publicId"
        element={
          <LazyPage>
            <Embed />
          </LazyPage>
        }
      />
      <Route
        path="/exam/:attemptPublicId"
        element={
          <LazyPage>
            <Exam />
          </LazyPage>
        }
      />

      <Route element={<PublicRoute />}>
        <Route element={<AuthLayout />}>
          <Route
            path="/login"
            element={
              <LazyPage>
                <Login />
              </LazyPage>
            }
          />
          <Route
            path="/register"
            element={
              <LazyPage>
                <Register />
              </LazyPage>
            }
          />
        </Route>
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<DeveloperLayout />}>
          <Route
            path="/dashboard"
            element={
              <LazyPage>
                <Overview />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/compiler"
            element={
              <LazyPage>
                <Compiler embedded />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/applications"
            element={
              <LazyPage>
                <Applications />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/api-keys"
            element={
              <LazyPage>
                <APIKeys />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/usage"
            element={
              <LazyPage>
                <Usage />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/executions"
            element={
              <LazyPage>
                <ExecutionLogs />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/documentation"
            element={
              <LazyPage>
                <Documentation />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/sdks"
            element={
              <LazyPage>
                <Sdks />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/embeds"
            element={
              <LazyPage>
                <EmbedManager />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/assessments"
            element={
              <LazyPage>
                <Assessments />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/integrations"
            element={
              <LazyPage>
                <Sdks />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/playground"
            element={
              <LazyPage>
                <Playground />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/billing"
            element={
              <LazyPage>
                <Billing />
              </LazyPage>
            }
          />
          <Route
            path="/dashboard/settings"
            element={
              <LazyPage>
                <Settings />
              </LazyPage>
            }
          />
        </Route>
      </Route>

      <Route element={<AdminRoute />}>
        <Route element={<AdminLayout />}>
          <Route
            path="/admin"
            element={
              <LazyPage>
                <AdminOverview />
              </LazyPage>
            }
          />
          <Route
            path="/admin/developers"
            element={
              <LazyPage>
                <AdminDevelopers />
              </LazyPage>
            }
          />
          <Route
            path="/admin/applications"
            element={
              <LazyPage>
                <AdminApplications />
              </LazyPage>
            }
          />
          <Route
            path="/admin/api-keys"
            element={
              <LazyPage>
                <AdminApiKeys />
              </LazyPage>
            }
          />
          <Route
            path="/admin/packages"
            element={
              <LazyPage>
                <AdminPackages />
              </LazyPage>
            }
          />
          <Route
            path="/admin/executions"
            element={
              <LazyPage>
                <AdminExecutions />
              </LazyPage>
            }
          />
          <Route
            path="/admin/subscriptions"
            element={
              <LazyPage>
                <AdminSubscriptions />
              </LazyPage>
            }
          />
          <Route
            path="/admin/infrastructure"
            element={
              <LazyPage>
                <AdminInfrastructure />
              </LazyPage>
            }
          />
          <Route
            path="/admin/audit-logs"
            element={
              <LazyPage>
                <AdminAuditLogs />
              </LazyPage>
            }
          />
          <Route
            path="/admin/settings"
            element={
              <LazyPage>
                <AdminSettings />
              </LazyPage>
            }
          />
        </Route>
      </Route>

      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route
        path="*"
        element={
          <LazyPage>
            <NotFound />
          </LazyPage>
        }
      />
    </Routes>
  )
}
