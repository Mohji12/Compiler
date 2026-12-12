import apiClient from './apiClient'

export async function getOverview() {
  const { data } = await apiClient.get('/dashboard/overview')
  return data
}

export async function getAnalytics(days = 30) {
  const { data } = await apiClient.get('/dashboard/analytics', { params: { days } })
  return data
}

export async function getExecutions(params = {}) {
  const { data } = await apiClient.get('/dashboard/executions', { params })
  return data
}

export async function getPlans() {
  const { data } = await apiClient.get('/plans')
  return data
}

export async function getHealth() {
  const { data } = await apiClient.get('/health')
  return data
}
