# @btccode/embed

Browser-safe iframe SDK. **Never pass long-lived `btc_live_` API keys.**

1. Your backend: `POST /api/v1/embed/sessions` with `X-API-Key`  
2. Browser: mount iframe with the returned `session_token`

```js
import { BTCCodeEmbed } from '@btccode/embed'

const embed = new BTCCodeEmbed({
  studioOrigin: 'https://compiler.xzintix.com',
  publicId: 'emb_...',
  sessionToken: sessionFromYourBackend,
}).initialize()

embed.on('executionComplete', (payload) => console.log(payload))
embed.mount('#editor')
```

See `docs/EMBED.md` and `examples/embed-*`.
