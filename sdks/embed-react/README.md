# @btccode/embed-react

React wrapper around `@btccode/embed`. Obtain session tokens from **your backend** only.

```tsx
import { BTCCodeEmbedFrame } from '@btccode/embed-react'

<BTCCodeEmbedFrame
  studioOrigin="https://compiler.xzintix.com"
  publicId="emb_..."
  getSessionToken={() => fetch('/api/embed-session').then((r) => r.json()).then((j) => j.session_token)}
  height={560}
  onExecutionComplete={(result) => console.log(result)}
/>
```
