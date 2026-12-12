import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { BTCCodeClient, UnauthorizedError, QuotaExhaustedError } from '../src/index.ts'

function mockFetch(sequence: Array<{ status: number; body: unknown; headers?: Record<string, string> }>) {
  const calls: Array<{ url: string; init?: RequestInit }> = []
  const fetchImpl: typeof fetch = async (input, init) => {
    calls.push({ url: String(input), init })
    const next = sequence.shift()
    if (!next) throw new Error('Unexpected fetch')
    return new Response(JSON.stringify(next.body), {
      status: next.status,
      headers: { 'Content-Type': 'application/json', ...(next.headers || {}) },
    })
  }
  return { fetchImpl, calls }
}

describe('BTCCodeClient', () => {
  it('requires apiKey or getHeaders', () => {
    assert.throws(() => new BTCCodeClient({ baseUrl: 'http://x' }))
  })

  it('sends X-API-Key and parses execute', async () => {
    const { fetchImpl, calls } = mockFetch([
      {
        status: 200,
        body: { id: '1', status_id: 3, status: 'Accepted', output: '2\n' },
      },
    ])
    const client = new BTCCodeClient({
      apiKey: 'btc_live_test',
      baseUrl: 'http://example.test',
      fetchImpl,
    })
    const result = await client.execute({ languageId: 71, sourceCode: 'print(2)' })
    assert.equal(result.output, '2\n')
    const headers = calls[0].init?.headers as Record<string, string>
    assert.equal(headers['X-API-Key'], 'btc_live_test')
  })

  it('maps 401', async () => {
    const { fetchImpl } = mockFetch([{ status: 401, body: { detail: 'Invalid API key' } }])
    const client = new BTCCodeClient({ apiKey: 'bad', baseUrl: 'http://example.test', fetchImpl })
    await assert.rejects(() => client.languages(), UnauthorizedError)
  })

  it('maps quota exhaustion', async () => {
    const { fetchImpl } = mockFetch([
      { status: 429, body: { detail: 'Daily execution quota exceeded (10)' } },
    ])
    const client = new BTCCodeClient({ apiKey: 'k', baseUrl: 'http://example.test', fetchImpl })
    await assert.rejects(() => client.usage(), QuotaExhaustedError)
  })
})
