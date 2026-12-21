# @btccode/sdk

TypeScript/Node SDK for btcCode Studio. **Not published to npm.**

Supports Node.js backends, TypeScript apps, Express, and Next.js **server-side** usage (Node 18+ ESM).

## Install (local)

```bash
cd sdks/javascript
npm install
npm run build
```

From another app:

```bash
npm install ../path/to/compiler-backend/sdks/javascript
```

## Server-side usage

```ts
import { BTCCodeClient } from '@btccode/sdk'

const client = new BTCCodeClient({
  apiKey: process.env.BTCCODE_API_KEY!,
  baseUrl: process.env.BTCCODE_BASE_URL || 'http://127.0.0.1:8000',
})

const result = await client.run({
  language: 'python',
  sourceCode: 'print(1+1)',
  runtimeId: 'python-enhanced', // optional
})
console.log(result.status, (result as { output?: string }).output)

const runtimes = await client.runtimes()
const health = await client.health()
```

## Browser-safe usage

Do **not** put permanent `X-API-Key` values in frontend bundles.

Use a backend proxy and pass JWT/session headers:

```ts
const client = new BTCCodeClient({
  baseUrl: '/api/proxy', // your app's proxy
  getHeaders: async () => ({ Authorization: `Bearer ${await getSessionToken()}` }),
})
```

See `docs/SDK.md`, `docs/SDK_PUBLISHING.md`, and `examples/integrations/`.
