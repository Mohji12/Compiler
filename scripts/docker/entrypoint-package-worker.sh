#!/bin/sh
set -eu

if [ "${APP_ENV:-}" = "production" ] || [ "${APP_ENV:-}" = "staging" ]; then
  if [ -z "${DB_PASSWORD:-}" ]; then
    echo "FATAL: DB_PASSWORD required for package worker" >&2
    exit 1
  fi
fi

# Guard against host .env leaking localhost into containers
if [ "${RUNNING_IN_DOCKER:-}" = "1" ]; then
  case "${DB_HOST:-}" in
    ""|localhost|127.0.0.1)
      echo "FATAL: DB_HOST=${DB_HOST:-unset} is invalid in Docker; expected Compose service name 'mysql'" >&2
      exit 1
      ;;
  esac
  echo "[package-worker] DB_HOST=${DB_HOST} REDIS_HOST=${REDIS_HOST:-} APP_ENV=${APP_ENV:-}"
fi

mkdir -p /tmp /var/cache/btccode/wheels

# Bounded MySQL readiness (also enforced in the Python worker)
python - <<'PY'
from app.db.wait import wait_for_database
wait_for_database(label="package_worker_entrypoint")
PY

exec "$@"
