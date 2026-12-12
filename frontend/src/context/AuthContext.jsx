import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react'
import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
} from '../services/authApi'
import { getStoredToken } from '../services/apiClient'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const refreshUser = useCallback(async () => {
    const token = getStoredToken()
    if (!token) {
      setUser(null)
      setLoading(false)
      return null
    }
    try {
      const profile = await fetchCurrentUser()
      setUser(profile)
      setError('')
      return profile
    } catch (err) {
      setUser(null)
      setError(err.message || 'Session expired')
      logoutUser()
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshUser()
    const onUnauthorized = () => {
      setUser(null)
    }
    window.addEventListener('btccode:unauthorized', onUnauthorized)
    return () => window.removeEventListener('btccode:unauthorized', onUnauthorized)
  }, [refreshUser])

  const login = useCallback(async ({ email, password, remember }) => {
    await loginUser({ email, password, remember })
    return refreshUser()
  }, [refreshUser])

  const register = useCallback(async ({ email, password, fullName }) => {
    await registerUser({ email, password, fullName })
  }, [])

  const logout = useCallback(() => {
    logoutUser()
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({
      user,
      loading,
      error,
      isAuthenticated: Boolean(user),
      login,
      register,
      logout,
      refreshUser,
    }),
    [user, loading, error, login, register, logout, refreshUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
