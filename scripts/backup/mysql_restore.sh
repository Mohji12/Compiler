#!/usr/bin/env bash
# Restore into an ISOLATED test/staging database only.
# NEVER point this at the live application database without explicit approval.
set -euo pipefail

BACKUP_FILE="${1:?Usage: mysql_restore.sh <backup.sql.gz>}"
DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-3306}"
DB_USER="${DB_USER:-btccode}"
DB_NAME="${DB_NAME:?Set DB_NAME to an isolated restore target}"
CONFIRM="${RESTORE_CONFIRM:-}"

if [[ "${CONFIRM}" != "YES_RESTORE_ISOLATED" ]]; then
  echo "Refusing restore. Set RESTORE_CONFIRM=YES_RESTORE_ISOLATED and DB_NAME to an isolated database." >&2
  exit 1
fi

if [[ "${DB_NAME}" == "btccode_studio" ]]; then
  echo "Refusing to restore over the primary application database name btccode_studio." >&2
  exit 1
fi

EXTRA=()
if [[ -n "${MYSQL_DEFAULTS_FILE:-}" ]]; then
  EXTRA+=(--defaults-extra-file="${MYSQL_DEFAULTS_FILE}")
fi

echo "[restore] target ${DB_USER}@${DB_HOST}:${DB_PORT}/${DB_NAME}"
gunzip -c "${BACKUP_FILE}" | mysql "${EXTRA[@]}" -h "${DB_HOST}" -P "${DB_PORT}" -u "${DB_USER}" "${DB_NAME}"
echo "[restore] complete — verify with application readiness checks before cutover"
