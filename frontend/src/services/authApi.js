import apiClient, { storeToken, clearToken, toErrorMessage } from './apiClient'

export async function registerUser({ email, password, fullName }) {
  try {
    const { data } = await apiClient.post('/auth/register', {
      email,
      password,
      full_name: fullName || null,
    })
    return data
  } catch (error) {
    throw Object.assign(new Error(toErrorMessage(error, 'Registration failed')), {
      status: error?.response?.status,
    })
  }
}

export async function loginUser({ email, password, remember = false }) {
  try {
    const { data } = await apiClient.post('/auth/login', { email, password })
    storeToken(data.access_token, { remember })
    return data
  } catch (error) {
    throw Object.assign(new Error(toErrorMessage(error, 'Login failed')), {
      status: error?.response?.status,
    })
  }
}

export async function fetchCurrentUser() {
  const { data } = await apiClient.get('/auth/me')
  return data
}

export async function setAccountActive(isActive) {
  const { data } = await apiClient.patch('/auth/me/activation', { is_active: isActive })
  return data
}

export function logoutUser() {
  clearToken()
}
