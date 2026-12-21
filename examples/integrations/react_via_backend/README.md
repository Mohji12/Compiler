# React frontend via authorized customer backend

Never put `BTCCODE_API_KEY` in the browser bundle.

1. Run one of the server examples (`fastapi_backend`, `flask_backend`, or `express_backend`).
2. Point the React app at that backend (`/api/run`, `/api/languages`).
3. Collect language, source, stdin in the UI; POST to your backend; render `output` / `error` / `compile_output`.

Minimal fetch:

```js
const res = await fetch('/api/run', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    language: 'python',
    source_code: 'print(1+1)',
    stdin: '',
  }),
})
const result = await res.json()
```

See also `examples/external-client/` and `examples/react-embed/`.
