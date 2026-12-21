#!/usr/bin/env bash
# MySQL backup helper (Phase 16). Run on host with Docker MySQL or against RDS via mysqldump.
# Never expose backup credentials to Judge0 / Enhanced Python containers.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT_DIR="${BACKUP_DIR:-${ROOT}/backups/mysql}"
mkdir -p "${OUT_DIR}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
FILE="${OUT_DIR}/btccode-${STAMP}.sql.gz"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"

if [[ -n "${MYSQL_CONTAINER:-}" ]]; then
  docker exec "${MYSQL_CONTAINER}" \
    mysqldump -uroot -p"${MYSQL_ROOT_PASSWORD:?}" --single-transaction --routines --triggers "${DB_NAME:?}" \
    | gzip > "${FILE}"
elif [[ -n "${DB_HOST:-}" ]]; then
  mysqldump -h"${DB_HOST}" -P"${DB_PORT:-3306}" -u"${DB_USER:?}" -p"${DB_PASSWORD:?}" \
    --single-transaction --routines --triggers "${DB_NAME:?}" \
    | gzip > "${FILE}"
else
  echo "Set MYSQL_CONTAINER=... or DB_HOST/DB_USER/DB_PASSWORD/DB_NAME" >&2
  exit 2
fi

echo "Wrote ${FILE}"

# Optional S3 (credentials must not be mounted into compiler containers)
if [[ -n "${BACKUP_S3_URI:-}" ]]; then
  aws s3 cp "${FILE}" "${BACKUP_S3_URI%/}/$(basename "${FILE}")" --sse AES256
  echo "Uploaded to ${BACKUP_S3_URI}"
fi

# Retention (local)
find "${OUT_DIR}" -name 'btccode-*.sql.gz' -mtime "+${RETENTION_DAYS}" -delete || true

echo "Restore example:"
echo "  gunzip -c ${FILE} | docker exec -i \$MYSQL_CONTAINER mysql -uroot -p\$MYSQL_ROOT_PASSWORD \$DB_NAME"
