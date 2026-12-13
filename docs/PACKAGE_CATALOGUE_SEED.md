# Approved package catalogue seed (idempotent)

Code Studio Package Manager lists packages from the **approved catalogue** in MySQL
(`packages` / `package_versions`). An empty EC2 staging DB shows “No packages found”
until this seed is applied.

## What this does / does not do

- **Does:** insert curated, approved package + version metadata (numpy, pandas, …).
- **Does not:** download wheels into Judge0, enable arbitrary versions, or change execution isolation.
- **Analysis vs execution:** locking a package updates the project lockfile and analysis
  venv (IntelliSense). **Execution** of third-party imports requires **Python Enhanced**
  with a matching **baked** pin — not Judge0 Standard.

## Safe command (Docker Compose on EC2)

From the compose project directory (`/opt/btccode/compiler-backend`):

```bash
docker compose -f compose.yaml -f compose.staging.yaml --env-file .env.staging \
  exec -w /app backend python scripts/seed_package_catalogue.py
```

The script is idempotent (safe to re-run). It also ensures default runtime rows exist.

**Approval safety:** re-running the seed does **not** re-approve packages or versions an
administrator previously set to `blocked`. New catalogue entries are still inserted as
approved; existing blocked rows keep their status.

## Verify

```bash
# After login, Package Manager search should return approved hits, e.g. numpy
curl -sS -H "Authorization: Bearer $TOKEN" \
  'http://127.0.0.1:8080/api/v1/packages/search?q=numpy' | head
```
