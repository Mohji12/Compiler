# Backup and disaster recovery (Phase 15.23)

Do **not** delete database volumes. Test restores in a **separate** environment.

## Objectives (targets — tune after measured drills)

| Metric | Target (initial) |
|--------|------------------|
| RPO | ≤ 24h (daily backup) for staging; ≤ 1h for production with binlog/PITR |
| RTO | ≤ 4h for app stack restore; longer if Judge0 host rebuild required |

## MySQL (Docker staging)

```bash
# Backup
docker exec "$(docker ps -qf name=mysql)" \
  mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction --routines --triggers "$DB_NAME" \
  | gzip > "backup-${DB_NAME}-$(date -u +%Y%m%dT%H%M%SZ).sql.gz"

# Encrypt at rest before off-host storage (example)
# gpg --symmetric backup-....sql.gz
```

## MySQL (RDS production)

- Enable automated backups + PITR
- Encrypt storage (KMS)
- Restrict SG to app subnets only
- Use least-privilege DB user (not root) in application `DB_USER`

## Configuration backups

```bash
# Capture compose + env templates only (never commit live secrets)
tar czf config-backup-$(date -u +%Y%m%d).tgz \
  compose.yaml compose.staging.yaml compose.production.yaml \
  deployment/ nginx/ .env.example .env.production.example
```

## Application rollback

```bash
cd /opt/btccode   # or deploy path
git fetch origin
git checkout <previous-good-sha>
docker compose -f compose.yaml -f compose.staging.yaml -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.staging up -d --build backend
# Do not recreate/remove named volumes unless intentionally restoring DB
```

## Database restore (separate env)

```bash
gunzip -c backup-....sql.gz | docker exec -i "$(docker ps -qf name=mysql)" \
  mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$DB_NAME"
```

## User / LSP workspace recovery

- `lsp_workspaces` volume: back up separately if package analysis venvs must survive
- Enhanced Python has no persistent user state (tmpfs)

## Judge0

- Treat as replaceable compute; restore from documented CE install (`deployment/ec2/judge0.md`)
- Do not bind Judge0 to public interfaces

## Drill checklist

1. Restore dump into empty staging DB  
2. Start app compose  
3. Login + developer execute smoke  
4. Record actual RTO/RPO  
