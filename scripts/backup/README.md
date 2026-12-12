# Backup and recovery

## Policy

- Timestamped filenames: `{db}_{YYYYMMDDTHHMMSSZ}.sql.gz`
- Store under `./backups/` (gitignored); mode `700` dir / `600` files
- Retention default: **14 days** (`BACKUP_RETENTION_DAYS`)
- Credentials via `MYSQL_PWD`, `MYSQL_DEFAULTS_FILE`, or Docker secrets — not CLI args
- **Never** auto-restore over the existing application database
- Test restores only into isolated DBs (e.g. `btccode_studio_restore_test`)

## Staging MySQL (Compose volume)

```bash
# Backup from running staging container
docker compose -f compose.yaml -f compose.staging.yaml exec -T mysql \
  sh -c 'mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction "$MYSQL_DATABASE"' \
  | gzip -c > "./backups/mysql/btccode_studio_staging_$(date -u +%Y%m%dT%H%M%SZ).sql.gz"
```

## Host / managed MySQL

```bash
export DB_HOST=... DB_USER=btccode DB_NAME=btccode_studio_staging
export MYSQL_PWD='...'   # or MYSQL_DEFAULTS_FILE
./scripts/backup/mysql_backup.sh
```

## Isolated restore verification

```bash
# Create empty test DB first, then:
export DB_NAME=btccode_studio_restore_test
export RESTORE_CONFIRM=YES_RESTORE_ISOLATED
./scripts/backup/mysql_restore.sh ./backups/mysql/btccode_studio_staging_....sql.gz
```

## Configuration backup

```bash
mkdir -p ./backups/config
tar -czf "./backups/config/compose_env_$(date -u +%Y%m%dT%H%M%SZ).tgz" \
  compose.yaml compose.staging.yaml compose.production.yaml \
  deployment/nginx .env.staging.example .env.production.example
# Do not archive real .env / .env.staging / secrets
```

## Volume backup (lsp workspaces / package cache)

```bash
docker run --rm -v btccode_lsp_workspaces:/data -v "$(pwd)/backups:/backups" alpine \
  tar -czf "/backups/lsp_workspaces_$(date -u +%Y%m%dT%H%M%SZ).tgz" -C /data .
```

## Pre-migration checklist

1. Confirm target `DB_HOST` / `DB_NAME`
2. Take a timestamped backup
3. Review `alembic history` / pending revisions
4. Run migrate profile once
5. Do **not** run `alembic downgrade` automatically

## Future AWS RDS

- Enable automated backups + PITR
- Snapshot before major schema changes
- Restore to a new instance for verification, never in-place overwrite of prod without change window
