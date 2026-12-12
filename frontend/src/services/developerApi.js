import axios from 'axios'
import { getApiBaseUrl, toErrorMessage } from './apiClient'

function developerClient(apiKey) {
  return axios.create({
    baseURL: getApiBaseUrl(),
    timeout: 45000,
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      'X-API-Key': apiKey,
    },
  })
}

export async function developerExecute(apiKey, payload) {
  try {
    const { data } = await developerClient(apiKey).post('/developer/execute', payload)
    return data
  } catch (error) {
    throw Object.assign(new Error(toErrorMessage(error, 'Developer execute failed')), {
      status: error?.response?.status,
      data: error?.response?.data,
      headers: error?.response?.headers,
    })
  }
}

export async function developerLanguages(apiKey) {
  const { data } = await developerClient(apiKey).get('/developer/languages')
  return data
}

export async function developerUsage(apiKey) {
  const { data } = await developerClient(apiKey).get('/developer/usage')
  return data
}

export async function developerQuota(apiKey) {
  const { data } = await developerClient(apiKey).get('/developer/quota')
  return data
}

export async function developerRawRequest({
  apiKey,
  method,
  path,
  body,
}) {
  const started = performance.now()
  try {
    const response = await developerClient(apiKey).request({
      method,
      url: path,
      data: body,
      validateStatus: () => true,
    })
    return {
      status: response.status,
      data: response.data,
      headers: response.headers,
      durationMs: Math.round(performance.now() - started),
      size: JSON.stringify(response.data || {}).length,
    }
  } catch (error) {
    throw Object.assign(new Error(toErrorMessage(error, 'Request failed')), {
      status: error?.response?.status,
    })
  }
}
