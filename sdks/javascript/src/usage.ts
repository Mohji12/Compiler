import type { BTCCodeClient } from './client.js'

export class UsageResource {
  constructor(private readonly client: BTCCodeClient) {}

  get(signal?: AbortSignal) {
    return this.client.usage(signal)
  }

  quota(signal?: AbortSignal) {
    return this.client.quota(signal)
  }
}
