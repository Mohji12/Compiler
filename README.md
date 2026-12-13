# Compiler Backend

A modular Python FastAPI backend for a multi-language online compiler using the Judge0 API.

## Features

- Multi-language code execution (Python, Java, C, C++, JavaScript, TypeScript, Go, Rust, PHP, and more)
- Automatic Base64 encoding/decoding for source code and output
- Asynchronous HTTP requests using HTTPX
- Configurable polling for submission status
- Comprehensive error handling (compilation errors, runtime errors, timeouts, etc.)
- Structured logging with sensitive data filtering
- CORS support for frontend integration
- Swagger/OpenAPI documentation with examples
- Automated tests with pytest

## Technology Stack

- Python 3.11+
- FastAPI
- Uvicorn
- HTTPX (async HTTP client)
- Pydantic (data validation)
- Pydantic Settings (configuration management)
- python-dotenv (environment variables)
- pytest (testing)

## Prerequisites

- Python 3.11 or higher
- Judge0 API running locally or remotely
- Docker Desktop with WSL2 (for local Judge0 deployment)

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd compiler-backend
```

2. Create a virtual environment:
```bash
python -m venv venv
```

3. Activate the virtual environment:

**Windows:**
```bash
venv\Scripts\activate
```

**Linux/Mac:**
```bash
source venv/bin/activate
```

4. Install dependencies:
```bash
pip install -r requirements.txt
```

5. Configure environment variables:
```bash
cp .env.example .env
```

Edit `.env` and set your Judge0 API credentials:
```
JUDGE0_URL=http://localhost:2358
JUDGE0_API_KEY=your_api_key_here
```

## Running the Application

Start the development server:
```bash
python run.py
```

The server will start at `http://127.0.0.1:8000`

### Database migrations

```bash
alembic upgrade head
```

### Developer dashboard frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` — register/login, then use `/dashboard`.

### Compiler-as-a-Service notes

- Studio IDE uses JWT-authenticated `/api/v1/execute` (enforces studio-client quotas).
- External integrations use `/api/v1/developer/*` with `X-API-Key: btc_live_...`.
- Packages, projects, and IntelliSense accept JWT **or** `X-API-Key` (`/api/v1/packages/*`, `/api/v1/projects/*`, `/api/v1/intellisense/*`).
- Dashboard analytics use JWT-authenticated `/api/v1/dashboard/*` endpoints.
- SDKs (local, unpublished): `sdks/python` (`btccode`), `sdks/javascript` (`@btccode/sdk`), `sdks/react` (`@btccode/react`). Docs: `docs/SDK.md`, `docs/DEVELOPER_API.md`.
- Super Admin UI lives at `/admin/*` (requires `is_superuser`).
- JWT tokens are stored in browser session/local storage until HttpOnly cookies are added.

### Python package management

- Code Studio **Packages** button (Python languages) manages an approved catalogue + project lockfiles.
- Install jobs **do not** run `pip` inside FastAPI or Judge0. They validate and lock manifests only.
- Current Judge0 Python **3.8.1** has **no** third-party libraries (`numpy` etc. are missing).
- Enhanced `python-with-libs` execution is **disabled** until an isolated executor is deployed.
- Seed catalogue: `.\venv\Scripts\python.exe scripts\seed_package_catalogue.py`
- Compatibility report: `docs/PYTHON_RUNTIME_COMPATIBILITY.md`
- Isolated worker scaffold: `dependency_service/README.md`

### Python IntelliSense (Pyright)

- Monaco uses a real Pyright language server via authenticated WebSocket (`/api/v1/lsp/ws`).
- External REST IntelliSense: `/api/v1/intellisense/completions|hover|signature|diagnostics|definition` + `/api/v1/intellisense/ws`.
- Setup language server: see `language-server/README.md` and `docs/INTELLISENSE.md`.
- After locking packages, analysis env refresh installs them into an isolated project `.analysis-venv` for completions (not Judge0).
- Status appears in the Code Studio status bar (Connecting / Ready / Analyzing / Unavailable).

### Bootstrap Super Admin (CLI)

Public registration never assigns administrator roles. Create the first Super Admin interactively:

```bash
.\venv\Scripts\python.exe scripts\create_superadmin.py
```

Optional: `--email admin@example.com --full-name "Platform Admin"` (password is always prompted).

## API Documentation

Once the server is running, access the interactive API documentation:

- Swagger UI: http://127.0.0.1:8000/docs (same-origin assets under `/docs-assets/`; no CDN)
- ReDoc: http://127.0.0.1:8000/redoc (`ENABLE_API_DOCS=false` disables both)

## API Endpoints

### Health Check
```
GET /api/v1/health
```
Returns the health status of the backend and Judge0 service.

### Get Languages
```
GET /api/v1/languages
```
Returns a list of supported programming languages with their IDs.

### Get Statuses
```
GET /api/v1/statuses
```
Returns a list of execution statuses.

### Execute Code (Synchronous, JWT required)
```
POST /api/v1/execute
Authorization: Bearer <access_token>
```
Authenticated IDE execution. Enforces the caller's studio-client daily/monthly/RPM quotas.

**Request Body:**
```json
{
    "language_id": 71,
    "source_code": "print(10 + 20)",
    "stdin": ""
}
```

**Response:**
```json
{
    "token": "submission-token",
    "status_id": 3,
    "status": "Accepted",
    "output": "30\n",
    "error": null,
    "compile_output": null,
    "execution_time": 0.154,
    "memory_kb": 3512
}
```

### Submit Code (Asynchronous)
```
POST /api/v1/submissions
```
Submits code asynchronously and returns a submission token for later retrieval.

**Request Body:**
```json
{
    "language_id": 71,
    "source_code": "print(10 + 20)",
    "stdin": ""
}
```

**Response:**
```json
{
    "token": "submission-token"
}
```

### Get Submission Result
```
GET /api/v1/submissions/{token}
```
Retrieves the status and result of an asynchronously submitted code.

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `JUDGE0_URL` | Base URL for the Judge0 API | `http://localhost:2358` |
| `JUDGE0_API_KEY` | API key for Judge0 authentication | `""` |
| `CORS_ORIGINS` | Allowed CORS origins (comma-separated) | `http://localhost:5173,http://localhost:3000` |
| `POLLING_TIMEOUT` | Maximum time in seconds to wait for submission completion | `30` |
| `POLLING_INTERVAL` | Time in seconds between polling attempts | `1.0` |
| `APP_TITLE` | Application title | `Compiler Backend API` |
| `APP_VERSION` | Application version | `1.0.0` |
| `LOG_LEVEL` | Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL) | `INFO` |

## Common Language IDs

| Language | ID |
|----------|----|
| Python (3.11.0) | 71 |
| C (GCC 9.4.0) | 60 |
| C++ (GCC 9.4.0) | 54 |
| Java (OpenJDK 17.0.1) | 62 |
| JavaScript (Node.js 18.16.0) | 63 |
| TypeScript (5.0.3) | 64 |
| Go (1.20.1) | 70 |
| Rust (1.68.0) | 73 |
| PHP (8.2.8) | 92 |

Use `GET /api/v1/languages` to get the full list of supported languages.

## Running Tests

Run all tests:
```bash
python -m pytest tests/
```

Run specific test file:
```bash
python -m pytest tests/test_base64.py
```

Run with coverage:
```bash
python -m pytest tests/ --cov=app --cov-report=html
```

## Project Structure

```
compiler-backend/
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI application entry point
│   ├── config.py              # Pydantic Settings for configuration
│   ├── logger.py              # Structured logging configuration
│   ├── api/
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       └── router.py      # API v1 routes
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── execute.py         # Execution request/response schemas
│   │   ├── health.py          # Health check schemas
│   │   └── judge0.py          # Judge0 API schemas
│   ├── services/
│   │   ├── __init__.py
│   │   └── judge0_service.py  # Judge0 API client service
│   └── utils/
│       ├── __init__.py
│       └── base64.py          # Base64 encoding/decoding utilities
├── tests/
│   ├── __init__.py
│   ├── conftest.py            # Pytest fixtures
│   ├── test_execute.py        # Execute endpoint tests
│   ├── test_base64.py         # Base64 utility tests
│   └── test_judge0_service.py # Judge0 service tests
├── .env                       # Environment variables (not in git)
├── .env.example               # Environment variables template
├── .gitignore
├── requirements.txt
├── README.md
└── run.py                     # Application entry point
```

## Security Notes

**IMPORTANT:** This is currently a trusted local development environment. Production deployment requires:

1. **Authentication**: Implement user authentication and authorization
2. **Rate Limiting**: Add rate limiting to prevent abuse
3. **Submission Ownership**: Verify users can only access their own submissions
4. **Sandbox Isolation**: Ensure stronger sandbox isolation for code execution
5. **Input Validation**: Validate all user inputs thoroughly
6. **HTTPS**: Use HTTPS in production
7. **Secrets Management**: Use a secure secrets manager for API keys
8. **Resource Limits**: Configure Judge0 with appropriate CPU/memory limits
9. **Monitoring**: Add logging and monitoring for security events
10. **Audit Logging**: Log all code execution attempts for compliance

The current implementation:
- Never exposes Judge0 credentials in API responses or logs
- Filters sensitive data from logs (API keys, source code)
- Does not allow users to override sandbox security settings
- Uses Base64 encoding to prevent encoding issues

## Common Language IDs

| Language | ID |
|----------|----|
| Python (3.11.0) | 71 |
| C (GCC 9.4.0) | 60 |
| C++ (GCC 9.4.0) | 54 |
| Java (OpenJDK 17.0.1) | 62 |
| JavaScript (Node.js 18.16.0) | 63 |
| TypeScript (5.0.3) | 64 |
| Go (1.20.1) | 70 |
| Rust (1.68.0) | 73 |
| PHP (8.2.8) | 92 |

Use `GET /api/v1/languages` to get the full list of supported languages.

## Error Handling

The API handles the following error types:

- **Compilation Error**: Code fails to compile (status_id: 6)
- **Runtime Error**: Code fails during execution (status_id: 7)
- **Time Limit Exceeded**: Code execution exceeds time limit (status_id: 5)
- **Out of Memory**: Code exceeds memory limit (status_id: 12)
- **Invalid Language ID**: Unsupported language (HTTP 400)
- **Queue Limit Exceeded**: Judge0 queue is full (HTTP 429)
- **Service Unavailable**: Judge0 service is down (HTTP 503)
- **Connection Error**: Failed to connect to Judge0 (HTTP 503)

## Super Admin API (JWT + `is_superuser`)

All endpoints require `Authorization: Bearer <token>` from a Super Admin account.
Developers receive HTTP 403. Responses never include passwords, password hashes, API key hashes, or full live API keys.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/admin/overview` | Platform KPIs + health snapshot |
| GET | `/api/v1/admin/infrastructure` | Backend / Judge0 / DB / workers status |
| GET | `/api/v1/admin/developers` | Paginated developers (`search`, `is_active`) |
| PATCH | `/api/v1/admin/developers/{id}/activation` | Suspend / reactivate |
| GET | `/api/v1/admin/applications` | Platform applications |
| PATCH | `/api/v1/admin/applications/{id}/activation` | Activate / suspend app |
| PATCH | `/api/v1/admin/applications/{id}/quota` | Override daily/monthly/RPM limits |
| GET | `/api/v1/admin/api-keys` | Masked API keys |
| POST | `/api/v1/admin/api-keys/{id}/revoke` | Revoke key |
| GET | `/api/v1/admin/executions` | Platform execution history |
| GET/POST/PATCH | `/api/v1/admin/plans` | Subscription plan CRUD |
| GET | `/api/v1/admin/audit-logs` | Administrative audit trail |

Frontend routes: `/admin`, `/admin/developers`, `/admin/applications`, `/admin/api-keys`, `/admin/executions`, `/admin/subscriptions`, `/admin/infrastructure`, `/admin/audit-logs`, `/admin/settings`.

## Startup commands

```bash
# 1) Backend (from project root)
.\venv\Scripts\activate
alembic upgrade head
python run.py

# 2) Frontend
cd frontend
npm install
npm run dev

# 3) First Super Admin (separate terminal)
.\venv\Scripts\python.exe scripts\create_superadmin.py
```

## Testing checklist

- [ ] `alembic upgrade head` completes without deleting data
- [ ] `python -m pytest tests/` passes
- [ ] `cd frontend && npm run build` succeeds
- [ ] Register / login / `/api/v1/auth/me` work for developers
- [ ] Create application + API key; execute via `X-API-Key` on `/api/v1/developer/execute`
- [ ] Studio `/api/v1/execute` rejects unauthenticated calls (401)
- [ ] Developer JWT cannot call `/api/v1/admin/*` (403)
- [ ] Super Admin can suspend a developer (login blocked) and reactivate
- [ ] Super Admin can revoke an API key (developer execute returns 401)
- [ ] Admin overview KPIs match database counts
- [ ] Infrastructure page shows `unknown`/`unavailable` when workers metrics are missing (no fabricated CPU/memory/revenue)

## Future Enhancements

- Payment gateway integration
- AWS deployment with infrastructure as code
- HttpOnly cookie sessions
- WebSocket support for real-time updates
- Multi-file compilation support

## License

This project is provided as-is for educational and development purposes.
