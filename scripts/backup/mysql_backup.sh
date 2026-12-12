#!/usr/bin/env bash
# MySQL logical backup — credentials via env / defaults file, not argv.
# Usage:
#   export MYSQL_PWD='...'   # or use ~/.my.cnf
#   ./scripts/backup/mysql_backup.sh
set -euo pipefail

BACKUP_ROOT="${BACKUP_ROOT:-./backups/mysql}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-3306}"
DB_USER="${DB_USER:-btccode}"
DB_NAME="${DB_NAME:-btccode_studio_staging}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"

mkdir -p "${BACKUP_ROOT}"
chmod 700 "${BACKUP_ROOT}"

OUT="${BACKUP_ROOT}/${DB_NAME}_${STAMP}.sql.gz"
echo "[backup] writing ${OUT}"

# Prefer defaults-extra-file if provided
EXTRA=()
if [[ -n "${MYSQL_DEFAULTS_FILE:-}" ]]; then
  EXTRA+=(--defaults-extra-file="${MYSQL_DEFAULTS_FILE}")
fi

mysqldump "${EXTRA[@]}" \
  -h "${DB_HOST}" -P "${DB_PORT}" -u "${DB_USER}" \
  --single-transaction --routines --triggers --hex-blob \
  --default-character-set=utf8mb4 \
  "${DB_NAME}" | gzip -c > "${OUT}"

chmod 600 "${OUT}"
echo "[backup] complete $(du -h "${OUT}" | awk '{print $1}')"

# Retention
find "${BACKUP_ROOT}" -type f -name "${DB_NAME}_*.sql.gz" -mtime "+${RETENTION_DAYS}" -delete || true
echo "[backup] retention applied (${RETENTION_DAYS} days)"
