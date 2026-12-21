# Embeddable Compiler Widget

White-label iframe / JS / React integration for btcCode Studio.

**Security rules**

- Long-lived `btc_live_` API keys stay on the **customer backend** only.
- Browsers receive short-lived `embsess_…` tokens via your backend.
- Prefer `#session=` fragment (not query) so tokens are not sent in Referer.
- Embedding is limited to allowlisted origins; session tokens are bound to one origin.
- Do not trust browser-reported execution results for grading or billing — verify with your own server-side records / studio APIs when authority is required.
- Public untrusted execution remains subject to Phase 15.23 sandbox readiness (NO-GO until approved).

## 1. Create an embed configuration

Dashboard: **Embed Manager** (`/dashboard/embeds`), or API:

```http
POST /api/v1/embed/clients/{client_id}/configurations
Authorization: Bearer <developer JWT>
```

```json
{
  "name": "LMS Lab",
  "title": "Campus Compiler",
  "theme": "dark",
  "accent_color": "#3b82f6",
  "default_language_id": 71,
  "allowed_language_ids": [71, 63, 62],
  "session_ttl_seconds": 900,
  "enable_intellisense": true,
  "enable_packages": false,
  "origins": [
    { "origin": "https://lms.university.edu" },
    { "origin": "http://localhost:5173" }
  ]
}
```

Origins must be exact (`scheme://host[:port]`). Localhost is flagged separately for development.

## 2. Generate a session (customer backend)

### FastAPI

```python
import httpx

async def mint_embed_session(api_key: str, public_id: str, origin: str):
    async with httpx.AsyncClient() as client:
        r = await client.post(
            "https://compiler.example/api/v1/embed/sessions",
            headers={"X-API-Key": api_key},
            json={"public_id": public_id, "origin": origin, "external_user_id": "u123"},
        )
        r.raise_for_status()
        return r.json()  # session_token, expires_at, iframe_url, frame_ancestors
```

### Node.js

```js
const res = await fetch(`${API}/embed/sessions`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', 'X-API-Key': process.env.BTCCODE_API_KEY },
  body: JSON.stringify({ public_id, origin: 'https://app.example' }),
})
const { session_token, iframe_url } = await res.json()
```

Refresh (rotates token): `POST /api/v1/embed/sessions/refresh` with `X-API-Key` + `X-Embed-Session`.  
Revoke: `POST /api/v1/embed/sessions/revoke` with `X-Embed-Session`.  
Status: `GET /api/v1/embed/sessions/me` with `X-Embed-Session`.

## 3. iframe integration

```html
<iframe
  id="btc"
  src="https://compiler.example/embed/emb_xxx#session=SESSION_TOKEN"
  width="100%"
  height="560"
  sandbox="allow-scripts allow-same-origin allow-forms"
  allow="clipboard-write"
></iframe>
<script>
  const STUDIO = 'https://compiler.example'
  window.addEventListener('message', (event) => {
    if (event.origin !== STUDIO) return
    if (event.data?.source !== 'btccode-embed') return
    console.log(event.data.type, event.data)
  })
  // Host -> embed (only after ready)
  function post(type, payload = {}) {
    document.getElementById('btc').contentWindow.postMessage(
      { source: 'btccode-host', type, ...payload },
      STUDIO,
    )
  }
</script>
```

### postMessage protocol

| Direction | `source` | Types |
|-----------|----------|--------|
| Embed → host | `btccode-embed` | `ready`, `codeChange`, `code`, `executionStart`, `executionComplete`, `executionError`, `languageChange`, `sessionExpired` |
| Host → embed | `btccode-host` | `setCode`, `getCode`, `setLanguage`, `setInput`, `run`, `reset` |

Never use `targetOrigin: '*'`. Validate sender origin and message schema.

Nginx serves `/embed` without `X-Frame-Options: SAMEORIGIN` and with a route-specific CSP. Tighten `frame-ancestors` at the edge to partner origins when possible; API session+origin binding remains primary authorization.

## 4. JavaScript SDK (`@btccode/embed`)

```bash
cd sdks/embed-js && npm i && npm run build
```

```js
import { BTCCodeEmbed } from '@btccode/embed'

const embed = new BTCCodeEmbed({
  studioOrigin: 'https://compiler.example',
  publicId: 'emb_xxx',
  sessionToken, // from your backend
}).initialize()

embed.on('executionComplete', (p) => console.log(p))
embed.mount('#editor')
embed.setCode('print(1)')
embed.run()
// embed.destroy()
```

Methods: `initialize`, `mount`, `setCode`, `getCode`, `setLanguage`, `setInput`, `run`, `reset`, `resize`, `destroy`, `on`, `off`.

## 5. React (`@btccode/embed-react`)

```tsx
import { BTCCodeEmbedFrame } from '@btccode/embed-react'

<BTCCodeEmbedFrame
  studioOrigin={STUDIO}
  publicId={publicId}
  getSessionToken={async () => {
    const r = await fetch('/api/embed-session', { method: 'POST' })
    const j = await r.json()
    return j.session_token
  }}
  height={560}
  onExecutionComplete={(r) => console.log(r)}
/>
```

Cleanup on unmount destroys the iframe and message listeners.

## 6. Customization

Dashboard fields: title, logo URL (https), accent color, theme, font size, default language/source, dimensions, read-only, language allowlist, feature toggles (stdin, output, packages, IntelliSense, branding, run button). HTML/script injection in branding fields is rejected by schema validation.

## 7. Widget APIs (session header)

All require `X-Embed-Session: embsess_…`.

| Method | Path | Notes |
|--------|------|--------|
| GET | `/embed/widget/config` | Public white-label config |
| GET | `/embed/widget/languages` | Filtered by allowlist |
| GET | `/embed/widget/runtimes` | Runtime profiles |
| GET | `/embed/widget/csp` | `frame_ancestors` hint |
| POST | `/embed/widget/execute` | Routes through existing developer execution |
| POST | `/embed/widget/intellisense/ticket` | Short-lived Pyright ticket (requires `enable_intellisense` + an owner Python project) |

## 8. Troubleshooting

| Symptom | Check |
|---------|--------|
| 403 Origin not authorized | Origin exact match on allowlist when minting session |
| Unauthorized in iframe | Missing/expired/revoked session token |
| postMessage silent | Wrong `targetOrigin` / studio origin mismatch |
| API key in browser | Move minting to backend immediately |
| Framing blocked | Confirm request hits `/embed` nginx location |

## 9. Samples

See `examples/embed-demos/README.md`, `examples/embed-lms`, `examples/embed-client`, `examples/embed-unauthorized`.
