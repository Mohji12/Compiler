# @btccode/react

Embeddable Monaco editor for btcCode Studio. **Not published to npm.**

## Security

Pass `getAuthHeaders` that returns **short-lived** credentials from your app (session JWT via a backend proxy).  
**Never** hardcode or ship permanent `X-API-Key` values in the browser bundle.

## Local install

```bash
cd sdks/javascript && npm install && npm run build
cd ../react && npm install && npm run build
```

## Usage

```tsx
import { BTCCodeEditor } from '@btccode/react'
import '@btccode/react/styles.css'

<BTCCodeEditor
  apiBaseUrl="https://your-app.example/proxy-to-btccode"
  projectId={12}
  getAuthHeaders={async () => ({
    Authorization: `Bearer ${await fetchSessionJwt()}`,
  })}
  enableIntelliSense
  enablePackageManager
  enableStdin
  enableOutputPanel
/>
```

Features enabled only when backed by working APIs: run (developer execute), packages list, REST IntelliSense.
