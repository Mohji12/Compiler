import apiClient, { toErrorMessage } from './apiClient'

async function wrap(promise, fallback) {
  try {
    const { data } = await promise
    return data
  } catch (error) {
    throw Object.assign(new Error(toErrorMessage(error, fallback)), {
      status: error?.response?.status,
    })
  }
}

export const getAdminOverview = () =>
  wrap(apiClient.get('/admin/overview'), 'Failed to load admin overview')

export const getAdminInfrastructure = () =>
  wrap(apiClient.get('/admin/infrastructure'), 'Failed to load infrastructure')

export const listAdminDevelopers = (params) =>
  wrap(apiClient.get('/admin/developers', { params }), 'Failed to load developers')

export const setDeveloperActive = (userId, isActive) =>
  wrap(
    apiClient.patch(`/admin/developers/${userId}/activation`, { is_active: isActive }),
    'Failed to update developer',
  )

export const listAdminApplications = (params) =>
  wrap(apiClient.get('/admin/applications', { params }), 'Failed to load applications')

export const setAdminApplicationActive = (clientId, isActive) =>
  wrap(
    apiClient.patch(`/admin/applications/${clientId}/activation`, { is_active: isActive }),
    'Failed to update application',
  )

export const updateAdminApplicationQuota = (clientId, payload) =>
  wrap(
    apiClient.patch(`/admin/applications/${clientId}/quota`, payload),
    'Failed to update quota',
  )

export const listAdminApiKeys = (params) =>
  wrap(apiClient.get('/admin/api-keys', { params }), 'Failed to load API keys')

export const revokeAdminApiKey = (apiKeyId) =>
  wrap(apiClient.post(`/admin/api-keys/${apiKeyId}/revoke`), 'Failed to revoke API key')

export const listAdminExecutions = (params) =>
  wrap(apiClient.get('/admin/executions', { params }), 'Failed to load executions')

export const listAdminPlans = () =>
  wrap(apiClient.get('/admin/plans'), 'Failed to load plans')

export const createAdminPlan = (payload) =>
  wrap(apiClient.post('/admin/plans', payload), 'Failed to create plan')

export const updateAdminPlan = (planId, payload) =>
  wrap(apiClient.patch(`/admin/plans/${planId}`, payload), 'Failed to update plan')

export const listAdminAuditLogs = (params) =>
  wrap(apiClient.get('/admin/audit-logs', { params }), 'Failed to load audit logs')
