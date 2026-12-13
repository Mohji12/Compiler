import apiClient, { getApiBaseUrl, toErrorMessage } from './apiClient'

export async function getHealth() {
  const { data } = await apiClient.get('/health')
  return data
}

export async function getLanguages() {
  const { data } = await apiClient.get('/languages')
  return data
}

export async function getStatuses() {
  const { data } = await apiClient.get('/statuses')
  return data
}

export async function getRuntimes() {
  const { data } = await apiClient.get('/runtimes')
  return data
}

export async function executeCode({
  languageId,
  sourceCode,
  stdin = '',
  runtimeId = null,
  projectId = null,
}) {
  try {
    const body = {
      language_id: languageId,
      source_code: sourceCode,
      stdin: stdin ?? '',
    }
    // Always send an explicit runtime for Python paths — never silently omit
    // and fall back to server default (python-standard / Judge0).
    if (runtimeId != null && runtimeId !== '') {
      body.runtime_id = runtimeId
    }
    if (projectId != null) body.project_id = projectId
    const { data } = await apiClient.post('/execute', body)
    return data
  } catch (error) {
    const message = toErrorMessage(error, 'Failed to execute code')
    const wrapped = new Error(message)
    wrapped.status = error?.response?.status
    wrapped.cause = error
    throw wrapped
  }
}

export async function createSubmission({ languageId, sourceCode, stdin = '' }) {
  const { data } = await apiClient.post('/submissions', {
    language_id: languageId,
    source_code: sourceCode,
    stdin,
  })
  return data
}

export async function getSubmission(token) {
  const { data } = await apiClient.get(`/submissions/${token}`)
  return data
}

export { getApiBaseUrl }
export default apiClient
