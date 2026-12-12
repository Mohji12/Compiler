# @btccode/sdk

TypeScript/Node SDK for btcCode Studio. **Not published to npm.**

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

const result = await client.execute({
  languageId: 71,
  sourceCode: 'print(1+1)',
})
console.log(result.output)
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

## WebSocket IntelliSense

```ts
import { BTCCodeClient, openIntelliSenseSocket } from '@btccode/sdk'

const client = new BTCCodeClient({ apiKey: process.env.BTCCODE_API_KEY! })
const { socket, close } = await openIntelliSenseSocket(client, projectId)
// send LSP JSON-RPC messages on socket; close() when done
```
