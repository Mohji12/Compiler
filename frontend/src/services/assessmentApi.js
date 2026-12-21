import apiClient from './apiClient'

const API = import.meta.env.VITE_API_BASE_URL || '/api/v1'

export async function getAssessmentStats(clientId) {
  const { data } = await apiClient.get(`/assessments/clients/${clientId}/stats`)
  return data
}

export async function listQuestions(clientId) {
  const { data } = await apiClient.get(`/assessments/clients/${clientId}/questions`)
  return data
}

export async function createQuestion(clientId, body) {
  const { data } = await apiClient.post(`/assessments/clients/${clientId}/questions`, body)
  return data
}

export async function listAssessments(clientId) {
  const { data } = await apiClient.get(`/assessments/clients/${clientId}/list`)
  return data
}

export async function createAssessment(clientId, body) {
  const { data } = await apiClient.post(`/assessments/clients/${clientId}`, body)
  return data
}

export async function publishAssessment(assessmentId) {
  const { data } = await apiClient.post(`/assessments/${assessmentId}/publish`)
  return data
}

export async function assignCandidates(assessmentId, candidates) {
  const { data } = await apiClient.post(`/assessments/${assessmentId}/assignments`, { candidates })
  return data
}

export async function examFetch(path, sessionToken, options = {}) {
  const res = await fetch(`${API}/assessments/exam${path}`, {
    ...options,
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-Assessment-Session': sessionToken,
      ...(options.headers || {}),
    },
  })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(body.detail || `HTTP ${res.status}`)
  return body
}
