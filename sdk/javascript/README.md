# btcCode Studio JavaScript SDK

```js
import { BtcCodeClient } from '@btccode/studio-sdk'

const client = new BtcCodeClient({
  baseUrl: 'http://127.0.0.1:8000',
  apiKey: process.env.BTCCODE_API_KEY,
})

const result = await client.execute({
  languageId: 71,
  sourceCode: 'print(1+1)',
})
console.log(result)
```

Requires Node.js 18+ (native `fetch`). Never commit API keys.
