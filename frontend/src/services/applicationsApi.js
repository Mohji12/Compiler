import apiClient, { toErrorMessage } from './apiClient'

export async function listApplications() {
  const { data } = await apiClient.get('/clients')
  return data
}

export async function createApplication({ name, description, slug }) {
  try {
    const { data } = await apiClient.post('/clients', { name, description, slug })
    return data
  } catch (error) {
    throw Object.assign(new Error(toErrorMessage(error, 'Failed to create application')), {
      status: error?.response?.status,
    })
  }
}

export async function getApplication(clientId) {
  const { data } = await apiClient.get(`/clients/${clientId}`)
  return data
}

export async function updateApplication(clientId, payload) {
  const { data } = await apiClient.patch(`/clients/${clientId}`, payload)
  return data
}

export async function setApplicationActive(clientId, isActive) {
  const { data } = await apiClient.patch(
    `/clients/${clientId}/activation`,
    null,
    { params: { is_active: isActive } },
  )
  return data
}
