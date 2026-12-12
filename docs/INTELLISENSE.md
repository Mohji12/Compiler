# Python IntelliSense (Pyright)

## What works

- Monaco editor talks to a **real Pyright** language server over an authenticated WebSocket gateway
- Completions, hover docs, signature help, and diagnostics come from static analysis
- Per-developer / per-project workspaces under `data/lsp-workspaces/`
- Short-lived LSP tickets (no JWT in WebSocket URLs for long-lived use)
- After Package Manager lock + **analysis refresh**, locked packages are installed into an isolated `.analysis-venv` for import resolution

## What does not work yet / limitations

- Judge0 execution still cannot import third-party packages (enhanced runtime disabled)
- Analysis package installs may take time / fail offline (pip needs network for first fetch)
- Full monaco-languageclient stack not used; a thin JSON-RPC client drives Monaco providers
- Go-to-definition across package sources is best-effort within the analysis workspace
- Type stub packages are whatever pip installs with the locked versions (no unapproved stubs)

## Setup

```bash
cd language-server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# API + frontend
cd ..
.\venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
cd frontend && npm run dev
```

## API

- `GET /api/v1/lsp/status`
- `POST /api/v1/lsp/ticket` `{ "project_id": 1 }`
- `POST /api/v1/lsp/projects/{id}/refresh` — pip-install locked deps into analysis venv
- `WS /api/v1/lsp/ws?ticket=...`

## Security

- Static analysis only (no execution of user code by Pyright gateway)
- Project ownership enforced on tickets
- Server-controlled workspace roots only
- Separate from Judge0 and FastAPI application site-packages
