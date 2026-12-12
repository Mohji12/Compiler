import { BTCCodeClient } from '@btccode/sdk'
import type { AuthHeaders } from '../types.js'

/** Create an SDK client that uses browser-safe proxy auth headers. */
export function createProxyClient(
  apiBaseUrl: string,
  getAuthHeaders: () => Promise<AuthHeaders> | AuthHeaders,
) {
  return new BTCCodeClient({
    baseUrl: apiBaseUrl,
    getHeaders: async () => getAuthHeaders(),
  })
}
