import { useMemo } from 'react'
import { BTCCodeClient } from '@btccode/sdk'
import type { AuthHeaders } from '../types.js'

export function useProxyClient(
  apiBaseUrl: string,
  getAuthHeaders: () => Promise<AuthHeaders> | AuthHeaders,
) {
  return useMemo(
    () =>
      new BTCCodeClient({
        baseUrl: apiBaseUrl,
        getHeaders: async () => getAuthHeaders(),
      }),
    [apiBaseUrl, getAuthHeaders],
  )
}
