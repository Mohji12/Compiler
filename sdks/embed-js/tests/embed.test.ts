import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { BTCCodeEmbed } from '../src/index.ts'

describe('BTCCodeEmbed', () => {
  it('rejects long-lived API keys', () => {
    assert.throws(
      () =>
        new BTCCodeEmbed({
          studioOrigin: 'http://localhost:8080',
          publicId: 'emb_x',
          sessionToken: 'btc_live_should_not_work',
        }),
    )
  })

  it('accepts session-shaped tokens', () => {
    const client = new BTCCodeEmbed({
      studioOrigin: 'http://localhost:8080/',
      publicId: 'emb_x',
      sessionToken: 'embsess_test_token',
    })
    assert.equal(client.studioOrigin, 'http://localhost:8080')
  })
})
