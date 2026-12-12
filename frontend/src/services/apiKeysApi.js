import apiClient, { toErrorMessage } from './apiClient'

export async function listApiKeys(clientId) {
  const { data } = await apiClient.get(`/clients/${clientId}/api-keys`)
  return data
}

export async function createApiKey(clientId, { name, expiresAt }) {
  try {
    const { data } = await apiClient.post(`/clients/${clientId}/api-keys`, {
      name,
      expires_at: expiresAt || null,
    })
    return data
  } catch (error) {
    throw Object.assign(new Error(toErrorMessage(error, 'Failed to create API key')), {
      status: error?.response?.status,
    })
  }
}

export async function revokeApiKey(clientId, apiKeyId) {
  const { data } = await apiClient.post(`/clients/${clientId}/api-keys/${apiKeyId}/revoke`)
  return data
}

export async function rotateApiKey(clientId, apiKeyId, payload = {}) {
  const { data } = await apiClient.post(
    `/clients/${clientId}/api-keys/${apiKeyId}/rotate`,
    {
      name: payload.name || null,
      expires_at: payload.expiresAt || null,
    },
  )
  return data
}
