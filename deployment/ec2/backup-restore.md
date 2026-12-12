# Database backup and restore (EC2)

Also see `scripts/backup/README.md`.

## Staging MySQL (Compose)

```bash
mkdir -p /opt/btccode/backups/mysql
chmod 700 /opt/btccode/backups/mysql

docker compose \
  -f compose.yaml -f compose.staging.yaml \
  -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.ec2 \
  exec -T mysql \
  sh -c 'mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction --routines --triggers "$MYSQL_DATABASE"' \
  | gzip -c > "/opt/btccode/backups/mysql/btccode_studio_staging_$(date -u +%Y%m%dT%H%M%SZ).sql.gz"

chmod 600 /opt/btccode/backups/mysql/*.sql.gz
```

## Managed MySQL / RDS

```bash
export DB_HOST=... DB_USER=btccode_app DB_NAME=btccode_studio
export MYSQL_PWD='...'   # prefer ~/.my.cnf with 600 perms
./scripts/backup/mysql_backup.sh
```

Enable RDS automated backups + PITR in AWS console / IaC (Phase 15).

## Isolated restore verification

Never restore over the live application database without an explicit maintenance window.

```bash
# Create empty verification database first, then:
export DB_NAME=btccode_studio_restore_test
export RESTORE_CONFIRM=YES_RESTORE_ISOLATED
./scripts/backup/mysql_restore.sh /opt/btccode/backups/mysql/<file>.sql.gz
```

## Retention

- Keep ≥ 14 days of compressed dumps for staging
- Store off-instance copies (S3 with encryption) for production
