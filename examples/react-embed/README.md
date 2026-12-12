# React embed example

Minimal learning-app style host that embeds `BTCCodeEditor` through a **backend proxy**.

## Architecture

```
Browser BTCCodeEditor
   -> your app /proxy/* (adds session auth / short-lived credentials)
      -> btcCode Studio /api/v1/*
```

Do not put permanent API keys in the Vite env for the browser bundle.

## Run (conceptual)

1. Build SDKs:
   ```bash
   cd sdks/javascript && npm i && npm run build
   cd ../react && npm i && npm run build
   ```
2. Point a proxy (Express/FastAPI) that forwards to `http://127.0.0.1:8000` with either:
   - developer `X-API-Key` kept only on the proxy, or
   - user JWT accepted by studio package/intellisense dual-auth routes
3. Render:

```tsx
import { BTCCodeEditor } from '@btccode/react'
import '@btccode/react/styles.css'

export function AssessmentPage() {
  return (
    <BTCCodeEditor
      apiBaseUrl="/proxy"
      projectId={Number(import.meta.env.VITE_PROJECT_ID)}
      getAuthHeaders={async () => ({
        Authorization: `Bearer ${await getAppSessionToken()}`,
      })}
      enableIntelliSense
      enablePackageManager
      enableStdin
      enableOutputPanel
    />
  )
}
```

See `proxy.example.mjs` for a tiny Node proxy sketch.
