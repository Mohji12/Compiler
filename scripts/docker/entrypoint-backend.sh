#!/bin/sh
set -eu

WORKERS="${UVICORN_WORKERS:-1}"
TIMEOUT_KEEP_ALIVE="${UVICORN_TIMEOUT_KEEP_ALIVE:-5}"
GRACEFUL_TIMEOUT="${UVICORN_GRACEFUL_TIMEOUT:-30}"
LOG_LEVEL="${LOG_LEVEL:-INFO}"

# Production guard: refuse insecure defaults.
if [ "${APP_ENV:-}" = "production" ] || [ "${APP_ENV:-}" = "staging" ]; then
  if [ -z "${JWT_SECRET_KEY:-}" ] || [ "${JWT_SECRET_KEY}" = "change-me-in-production" ] || [ "${JWT_SECRET_KEY}" = "replace-with-a-long-random-secret" ]; then
    echo "FATAL: JWT_SECRET_KEY must be set to a strong non-default value when APP_ENV=${APP_ENV}" >&2
    exit 1
  fi
  if [ -z "${DB_PASSWORD:-}" ]; then
    echo "FATAL: DB_PASSWORD is required when APP_ENV=${APP_ENV}" >&2
    exit 1
  fi
fi

if [ "${RUNNING_IN_DOCKER:-}" = "1" ]; then
  case "${DB_HOST:-}" in
    ""|localhost|127.0.0.1)
      echo "FATAL: DB_HOST=${DB_HOST:-unset} is invalid in Docker; expected Compose service name 'mysql'" >&2
      exit 1
      ;;
  esac
  echo "[backend] DB_HOST=${DB_HOST} REDIS_HOST=${REDIS_HOST:-} APP_ENV=${APP_ENV:-}"
fi

# Bounded MySQL readiness before accepting traffic
python - <<'PY'
from app.db.wait import wait_for_database
wait_for_database(label="backend")
PY

# If CMD is the default uvicorn list, inject worker / timeout flags from env.
if [ "$1" = "uvicorn" ]; then
  shift
  exec uvicorn "$@" \
    --workers "${WORKERS}" \
    --timeout-keep-alive "${TIMEOUT_KEEP_ALIVE}" \
    --timeout-graceful-shutdown "${GRACEFUL_TIMEOUT}" \
    --log-level "$(echo "${LOG_LEVEL}" | tr '[:upper:]' '[:lower:]')" \
    --no-access-log
fi

exec "$@"
