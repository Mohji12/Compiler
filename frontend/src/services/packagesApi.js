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

export const getRuntimeCompat = () =>
  wrap(apiClient.get('/packages/runtime'), 'Failed to load runtime info')

export const searchPackages = (q) =>
  wrap(apiClient.get('/packages/search', { params: q ? { q } : {} }), 'Failed to search packages')

export const getPackage = (packageName) =>
  wrap(
    apiClient.get(`/packages/${encodeURIComponent(packageName)}`),
    'Failed to load package',
  )

export const getPackageVersions = (packageName) =>
  wrap(
    apiClient.get(`/packages/${encodeURIComponent(packageName)}/versions`),
    'Failed to load package versions',
  )

export const listProjects = () =>
  wrap(apiClient.get('/projects'), 'Failed to load projects')

export const createProject = (payload) =>
  wrap(apiClient.post('/projects', payload), 'Failed to create project')

export const getProject = (projectId) =>
  wrap(apiClient.get(`/projects/${projectId}`), 'Failed to load project')

export const updateProject = (projectId, payload) =>
  wrap(apiClient.patch(`/projects/${projectId}`, payload), 'Failed to update project')

export const installPackage = (projectId, payload) =>
  wrap(
    apiClient.post(`/projects/${projectId}/dependencies/install`, payload),
    'Failed to install package',
  )

export const changePackageVersion = (projectId, packageName, version) =>
  wrap(
    apiClient.post(`/projects/${projectId}/dependencies/${encodeURIComponent(packageName)}/version`, {
      version,
    }),
    'Failed to change version',
  )

export const removePackage = (projectId, packageName) =>
  wrap(
    apiClient.delete(`/projects/${projectId}/dependencies/${encodeURIComponent(packageName)}`),
    'Failed to remove package',
  )

export const getInstallJob = (projectId, jobId) =>
  wrap(
    apiClient.get(`/projects/${projectId}/install-jobs/${jobId}`),
    'Failed to load install job',
  )

export const exportRequirements = (projectId) =>
  wrap(apiClient.get(`/projects/${projectId}/requirements`), 'Failed to export requirements')

export const getAdminPackageStats = () =>
  wrap(apiClient.get('/admin/packages/stats'), 'Failed to load package stats')

export const getAdminPackageCatalogue = (q) =>
  wrap(
    apiClient.get('/admin/packages/catalogue', { params: q ? { q } : {} }),
    'Failed to load catalogue',
  )

export const setAdminPackageApproval = (packageId, approval_status) =>
  wrap(
    apiClient.patch(`/admin/packages/${packageId}/approval`, { approval_status }),
    'Failed to update package approval',
  )

export const listAdminInstallJobs = (params) =>
  wrap(apiClient.get('/admin/packages/install-jobs', { params }), 'Failed to load install jobs')
