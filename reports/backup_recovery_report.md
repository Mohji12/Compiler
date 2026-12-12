# Backup and Recovery Report (Phase 14)

## Scope

Staging Compose MySQL volume and documented host/managed MySQL procedures. Existing host application database is **out of scope for automated restore**.

## Artifacts

| Item | Location |
|------|----------|
| Backup script | `scripts/backup/mysql_backup.sh` |
| Restore script | `scripts/backup/mysql_restore.sh` (isolated targets only) |
| Operator notes | `scripts/backup/README.md` |
| Staging volume | `btccode_mysql_staging_data` |
| LSP workspaces volume | `btccode_lsp_workspaces` |
| Package cache volume | `btccode_package_cache` |

## Retention

- Default **14 days** (`BACKUP_RETENTION_DAYS`)
- Backup directory mode `700`, files `600`
- Credentials via env / defaults file — not command-line arguments

## Restore safeguards

- Requires `RESTORE_CONFIRM=YES_RESTORE_ISOLATED`
- Refuses database name `btccode_studio` (primary app DB name)
- Never auto-restores over the existing development database

## Future AWS RDS

- Enable automated backups + point-in-time recovery
- Snapshot before major Alembic upgrades
- Verify restore onto a new instance before cutover

## Verification status

Automated restore drill against an isolated staging database should be run after the staging stack is healthy (see staging integration report).
