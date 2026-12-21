import apiClient from './apiClient'

export async function listEmbedConfigs(clientId) {
  const { data } = await apiClient.get(`/embed/clients/${clientId}/configurations`)
  return data
}

export async function createEmbedConfig(clientId, body) {
  const { data } = await apiClient.post(`/embed/clients/${clientId}/configurations`, body)
  return data
}

export async function updateEmbedConfig(configId, body) {
  const { data } = await apiClient.patch(`/embed/configurations/${configId}`, body)
  return data
}

export async function addEmbedOrigin(configId, origin) {
  const { data } = await apiClient.post(`/embed/configurations/${configId}/origins`, { origin })
  return data
}

export async function setEmbedOriginActive(configId, originId, isActive) {
  const { data } = await apiClient.patch(
    `/embed/configurations/${configId}/origins/${originId}`,
    null,
    { params: { is_active: isActive } },
  )
  return data
}
