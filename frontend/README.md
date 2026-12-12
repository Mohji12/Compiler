# btcCode Studio Frontend

Developer dashboard and Code Studio for the Compiler-as-a-Service platform.

## Prerequisites

- Node.js 20+
- FastAPI backend at `http://127.0.0.1:8000`
- MySQL database migrated (`alembic upgrade head`)

## Setup

```bash
cd frontend
npm install
```

## Environment

```env
VITE_API_BASE_URL=/api/v1
VITE_API_PROXY_TARGET=http://127.0.0.1:8000
```

Development uses the Vite proxy so browser calls go to `/api/v1/*` without CORS issues.

## Commands

```bash
npm run dev      # http://localhost:5173
npm run build
npm run preview
```

## Session strategy

The backend issues JWT bearer tokens. The frontend stores the token in:

- `sessionStorage` by default
- `localStorage` when **Remember me** is checked

HttpOnly cookie sessions are not available yet.

## Main routes

- `/login`, `/register`
- `/dashboard`
- `/dashboard/compiler`
- `/dashboard/applications`
- `/dashboard/api-keys`
- `/dashboard/usage`
- `/dashboard/executions`
- `/dashboard/documentation`
- `/dashboard/playground`
- `/dashboard/billing`
- `/dashboard/settings`
