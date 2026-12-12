# Database Integrity Report

**Status:** Partial — schema/model review + Alembic consistency; **isolated `btccode_studio_test` DB not created** (pending operator setup to avoid touching production data).

## Verified

- Models registered: users, clients, members, API keys, submissions, execution logs, usage counters (incl. intellisense/package_ops/lsp_session), subscription plans, client subscriptions, audit logs, packages/versions/projects/deps/install jobs/cache, runtime environments.
- Alembic head includes `b4d82e1a9c10_feature_usage_counters`.
- Unique constraints present on API key hashes, client slugs, project owner+slug, package names, usage period keys.
- Quota reservation uses `SELECT … FOR UPDATE` for concurrency safety (unit/integration covered by developer tests).

## Not executed

- Dedicated MySQL database `btccode_studio_test` creation and migration apply.
- Orphan-record scan against live data.
- Full index EXPLAIN analysis under load.

## Recommendation

```sql
CREATE DATABASE btccode_studio_test CHARACTER SET utf8mb4;
```

Point a CI/test `.env` (never overwrite developer `.env`) to that DB and run `alembic upgrade head` + pytest.
