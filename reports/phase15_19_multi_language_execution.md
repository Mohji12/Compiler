# Phase 15.19 — Multi-Language Execution Testing

**Date:** 2026-12-20 (local staging)  
**API under test:** `http://127.0.0.1:8080`  
**Git tip (this phase):** `b9d3cf8` on `main` (pushed)  
**Stable IntelliSense checkpoint:** `v0.2.0-intellisense-stable`

## 1. Architecture assessment

| Path | Engine | Used for |
|------|--------|----------|
| `runtime_id=python-standard` or omitted | Judge0 CE (`JUDGE0_URL`) | All languages including Python 3.8.1 (id 71) |
| `runtime_id=python-enhanced` | `enhanced-python` Compose service | Python 70/71 only; NumPy/Pandas/SciPy/sklearn pins |
| `POST /api/v1/submissions` | Judge0 only | Async poll lifecycle (no Enhanced) |

Authoritative language list: **`GET /api/v1/languages`** (live Judge0 catalog; degraded fallback when Judge0 down).  
Runtime profiles: **`GET /api/v1/runtimes`** (JWT).  
Sync execution: **`POST /api/v1/execute`** (JWT).

### Connectivity fix applied

Host developer `.env` had `JUDGE0_URL=http://localhost:2358`. Compose interpolated that into the **backend container**, so Judge0 appeared unhealthy (`Connection refused` to the backend’s own localhost).

**Fix:** `compose.yaml` + `compose.staging.yaml` now set  
`JUDGE0_URL: ${JUDGE0_DOCKER_URL:-http://host.docker.internal:2358}`  
so in-container routing no longer follows host loopback.

## 2. Supported language matrix (this run)

Judge0 healthy: **47** languages. Smoke mapped requested families to live catalog entries dynamically (no hardcoded IDs).

| Family | Live Judge0 language used | Hello/arith | Stdin / errors | Notes |
|--------|---------------------------|-------------|----------------|-------|
| Python Standard | Python (3.8.1) id 71 | Pass | Pass (syntax→11, runtime→11, TLE→5) | Full suite |
| Python Enhanced | same lang id + enhanced runtime | Pass | Pass | NumPy 1.24.4, Pandas 2.0.3, SciPy 1.10.1, sklearn OK |
| C | C (Clang 7.0.1) | Pass | Pass | |
| C++ | C++ (Clang 7.0.1) | Pass | Pass | |
| Java | Java (OpenJDK 13.0.1) | Hello **fail** (compile time limit) | Other cases pass | Judge0 resource |
| JavaScript | Node.js 12.14.0 | Pass | runtime_error status 11 (accepted after fix) | |
| TypeScript | TypeScript 3.7.4 | **Fail** compile time limit | empty pass | Judge0 resource |
| C# | Mono 6.6.0.161 | Pass | Pass | |
| Go | Go 1.13.5 | Hello/arith **fail** (compile/link limits) | compile_error/empty pass | Judge0 resource |
| Rust | Rust 1.40.0 | Hello/arith **fail** (compile/link) | compile_error/empty pass | Judge0 resource |
| PHP | PHP 7.4.1 | Pass | Pass | |
| Ruby | Ruby 2.7.0 | Pass | Pass | |
| Kotlin | Kotlin 1.3.70 | Hello/arith **fail** (compile time limit) | empty pass | Judge0 resource |
| Swift | Swift 5.2.3 | Pass | Pass | |
| Bash | Bash 5.0.0 | Pass | Pass | |
| R | R 4.0.0 | **Fail** (open files limit too low) | empty pass | Judge0 sandbox |
| SQL | SQLite 3.27.2 | Pass | Pass | |

## 3. Runtime mapping

| Request | Expected engine | Verified |
|---------|-----------------|----------|
| Python + `python-standard` | Judge0 | Yes (`runtime_id` in response path) |
| Python + `python-enhanced` | Enhanced executor | Yes — packages import |
| Non-Python | Judge0 | Yes |
| Unknown `runtime_id` | HTTP 400 | Pass |
| Invalid language id | HTTP 4xx | Pass |
| Unauthenticated `/execute` | 401/403 | Pass |
| Judge0 down | App stays up; languages marked unavailable | Previously verified; this run Judge0 up |

## 4. Actual automated smoke results

Command:

```bash
# Judge0 CE local
cd E:\judge0-local\judge0-v1.13.1 && docker compose up -d

# Studio staging
cd E:\compiler-backend
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d

# Smoke (pace respects studio 10 exec/min quota)
set BTCCODE_API_BASE=http://127.0.0.1:8080
python scripts/multi_language_execution_smoke.py --base http://127.0.0.1:8080 --pace 6.5
```

**Summary (paced run, report `reports/phase15_19_execution_smoke_latest.json`):**

```json
{
  "passed": 75,
  "failed": 12,
  "skipped": 0,
  "unsupported": 0,
  "blocked": 0
}
```

- **Exit code:** 1 (required failures present — Judge0 compile-resource cases).  
- **Never claimed unexecuted tests as passed.**  
- First unpaced run hit HTTP **429** (10/min) — documented; script now paces + retries 429.

### Enhanced Python regression (executed)

| Case | Result | Output excerpt |
|------|--------|----------------|
| hello / arithmetic / stdin / loops / functions | passed | |
| syntax / runtime / empty / timeout | passed | TLE status 5 |
| numpy | passed | `1.24.4` + sum `6` |
| pandas | passed | `2.0.3` + shape `2` |
| scipy | passed | `1.10.1` + `ok` |
| sklearn LinearRegression | passed | `1` |

Pins unchanged.

### API negatives (executed)

invalid_language, invalid_runtime, invalid_submission_token, execute_requires_auth — **all passed**.

### Async submission poll (Python Standard)

Passed in paced suite (token → terminal Accepted).

## 5. Helper unit tests

```text
tests/test_multi_language_smoke_helpers.py — 3 passed
```

## 6. Frontend / IntelliSense

- Studio UI reachable at `http://127.0.0.1:8080` (login / Code Studio).  
- Language dropdown uses `GET /languages` with `available=false` disabled (existing).  
- IntelliSense live check during this overloaded window **timed out** on auth (backend busy after long smoke). Prior Phase 15.17 verification on the same stack: math/NumPy/Pandas/sklearn completions passed — **not re-claimed as passed in this overloaded window**.

## 7. Known limitations / blockers

1. **Judge0 Docker Desktop resource limits** — several compiled languages fail with `Compilation time limit exceeded`, linker `file too large`, or R `open files is too low`. These are **engine sandbox limits**, not Studio routing bugs. Mitigate by tuning Judge0 CE `judge0.conf` CPU/file limits on the host (out of Studio scope; do not weaken isolation carelessly).
2. **Studio rate limit** — 10 executions/minute per studio client; smoke must `--pace 6.5` (or raise staging quota intentionally).
3. **`POST /submissions` has no Enhanced path** — async Enhanced not supported by design.
4. **Empty source** — API currently accepts empty source (no 4xx); smoke treats empty Accepted as pass with note.
5. **Per-request memory_limit** — Studio `/execute` does not expose custom Judge0 memory_limit overrides; enforcement uses engine defaults.
6. **Stale backend image vs git** — local `btccode/backend:0.1.0` may lag git; smoke validates live behavior of the running image + Judge0 URL fix from compose.

## 8. Modified files

- `scripts/multi_language_execution_smoke.py` *(new)*
- `tests/test_multi_language_smoke_helpers.py` *(new)*
- `compose.yaml` — `JUDGE0_DOCKER_URL` in-container default
- `compose.staging.yaml` — same
- `.env.staging.example` — document `JUDGE0_DOCKER_URL`
- `reports/phase15_19_multi_language_execution.md` *(this file)*
- `reports/phase15_19_execution_smoke_latest.json` / `.md` *(generated evidence)*

## 9. Local testing instructions

```bash
# 1) Start Judge0 CE (existing install)
cd E:\judge0-local\judge0-v1.13.1
docker compose up -d

# 2) Start Studio staging (do not delete volumes)
cd E:\compiler-backend
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d

# 3) Confirm engines
curl http://127.0.0.1:8080/api/v1/health
# expect judge0_status=healthy, languages_count>0

# 4) Smoke
python scripts/multi_language_execution_smoke.py --base http://127.0.0.1:8080 --pace 6.5
# optional: BTCCODE_EMAIL / BTCCODE_PASSWORD for fixed account
```

## 10. EC2 staging testing instructions

```bash
cd /opt/btccode/compiler-backend
git pull --ff-only
# Ensure Judge0 is running and reachable from backend via JUDGE0_DOCKER_URL / host gateway
docker compose -f compose.yaml -f deployment/ec2/compose.ec2.staging.yaml --env-file .env.staging up -d backend proxy
export BTCCODE_API_BASE=http://127.0.0.1:8080   # or SSH tunnel
python scripts/multi_language_execution_smoke.py --base "$BTCCODE_API_BASE" --pace 6.5
```

Do **not** expose Judge0 publicly. Do **not** delete MySQL/Redis volumes.

## 11. GitHub update / Docker deploy

```bash
git add scripts/multi_language_execution_smoke.py tests/test_multi_language_smoke_helpers.py \
  compose.yaml compose.staging.yaml .env.staging.example \
  reports/phase15_19_multi_language_execution.md \
  reports/phase15_19_execution_smoke_latest.md \
  reports/phase15_19_execution_smoke_latest.json
git commit -m "Add Phase 15.19 multi-language execution smoke and Judge0 Docker URL fix."
git push origin main
```

Rebuild only if image code must change; **compose Judge0 URL fix applies on recreate** without image rebuild:

```bash
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d --force-recreate backend
```

## 12. Rollback

```bash
git checkout v0.2.0-intellisense-stable -- compose.yaml compose.staging.yaml
# or revert the phase commit
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging up -d --force-recreate backend
```

Volumes untouched. Python pins untouched. LSP config untouched.

## 13. Remaining blockers

- **Partial:** Heavy compiled languages (Java hello, TypeScript, Go/Rust/Kotlin hello-arith, R) fail under **local Judge0 resource ceilings** — must be re-validated on EC2 Judge0 with adequate cgroup/file limits before claiming full matrix green.
- Studio remains operational when Judge0 is unhealthy (Enhanced Python path); multi-language requires healthy Judge0.
