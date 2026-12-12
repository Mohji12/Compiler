# btcCode Studio — Python Language Server

Isolated Pyright-based static analysis service used by Monaco IntelliSense.

## Setup

```bash
cd language-server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Architecture

- FastAPI WebSocket gateway (`/api/v1/lsp/ws`) authenticates a short-lived ticket
- Gateway spawns `pyright-langserver --stdio` from this venv
- Per-project workspaces live under `data/lsp-workspaces/`
- Locked packages are installed into the project analysis venv for import resolution
- Analysis does **not** execute user code and is separate from Judge0

## Security

- No arbitrary interpreter / extraPaths from the browser
- Project ownership checked on ticket issue
- Workspaces are server-controlled paths only
