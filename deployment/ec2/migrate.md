# Database migrations (EC2)

Use the Compose `migrate` profile. Do **not** run Alembic against production with casual `--force` flags.

## Staging

```bash
cd /opt/btccode
docker compose \
  -f compose.yaml \
  -f compose.staging.yaml \
  -f deployment/ec2/compose.ec2.staging.yaml \
  --env-file .env.ec2 \
  --profile migrate run --rm migrate
```

## Production-shaped (managed MySQL)

```bash
docker compose \
  -f compose.yaml \
  -f compose.production.yaml \
  -f deployment/ec2/compose.ec2.production.yaml \
  --env-file .env.ec2.production \
  --profile migrate run --rm migrate
```

## Notes

- Take a backup before migrating production (`backup-restore.md`)
- Migrate container uses `DB_HOST` from env — never point at an unintended database
- Do not delete Docker volumes during routine updates
