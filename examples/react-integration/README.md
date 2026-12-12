# React integration example (coding assessment sketch)

Embed `@btccode/react` behind the Node.js proxy in `examples/nodejs-integration`.

```tsx
import { BTCCodeEditor } from '@btccode/react'
import '@btccode/react/styles.css'

export default function Assessment() {
  return (
    <div style={{ background: '#10141D', minHeight: '100vh', padding: 24 }}>
      <h1 style={{ color: '#F8FAFC' }}>Sum two numbers</h1>
      <p style={{ color: '#94A3B8' }}>Sample input: 2 3 · Expected output: 5</p>
      <BTCCodeEditor
        apiBaseUrl="http://127.0.0.1:8790"
        language="python"
        languageId={71}
        theme="dark"
        height="600px"
        enableIntelliSense={false}
        enablePackages={false}
        enableStdin
        enableOutput
        getAuthHeaders={async () => ({})}
        // Proxy attaches X-API-Key server-side for allow-listed /api/v1 routes.
      />
    </div>
  )
}
```

Notes:

- Do not put `BTCCODE_API_KEY` in Vite env for the browser.
- Start `examples/nodejs-integration/server.mjs` first.
- IntelliSense/packages require a proxy that forwards those `/api/v1` routes with auth.
