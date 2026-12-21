#!/usr/bin/env bash
# Safe EC2 deployment helper for btcCode Studio (Phase 16).
#
# Usage (from repo root on the instance, typically /opt/btccode/compiler-backend):
#   bash deployment/ec2/deploy.sh staging
#   CONFIRM_PRODUCTION=yes bash deployment/ec2/deploy.sh production
#
# Never deletes volumes. Never force-resets git. Never overwrites .env* files.
set -euo pipefail

PROFILE="${1:-staging}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${ROOT}"

EXPECTED_HINT="/opt/btccode/compiler-backend"
echo "==> Deploy root: ${ROOT}"
if [[ "${ROOT}" != *"/compiler-backend"* ]]; then
  echo "WARN: unexpected path (expected under .../compiler-backend). Continuing carefully." >&2
fi

if [[ ! -f compose.yaml ]]; then
  echo "FAIL: compose.yaml missing — wrong directory?" >&2
  exit 2
fi

# Reject unexpected local modifications (tracked files only)
if [[ -n "$(git status --porcelain --untracked-files=no 2>/dev/null || true)" ]]; then
  echo "FAIL: tracked working tree has modifications. Commit/stash on a workstation; do not deploy dirty." >&2
  git status --short --untracked-files=no || true
  exit 3
fi

PREV_SHA="$(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
echo "==> Current commit: ${PREV_SHA}"

if [[ "${PROFILE}" == "production" ]]; then
  if [[ "${CONFIRM_PRODUCTION:-}" != "yes" ]]; then
    echo "FAIL: production deploy requires CONFIRM_PRODUCTION=yes" >&2
    exit 4
  fi
  ENV_FILE="${ENV_FILE:-.env.ec2.production}"
  COMPOSE=(docker compose -f compose.yaml -f compose.production.yaml -f deployment/ec2/compose.ec2.production.yaml --env-file "${ENV_FILE}")
else
  ENV_FILE="${ENV_FILE:-.env.ec2}"
  if [[ ! -f "${ENV_FILE}" && -f .env.staging ]]; then
    ENV_FILE=".env.staging"
  fi
  COMPOSE=(docker compose -f compose.yaml -f compose.staging.yaml -f deployment/ec2/compose.ec2.staging.yaml --env-file "${ENV_FILE}")
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "FAIL: env file ${ENV_FILE} not found (will not create or overwrite secrets)." >&2
  exit 5
fi

# Optional: fetch approved revision (operator sets DEPLOY_SHA)
if [[ -n "${DEPLOY_SHA:-}" ]]; then
  echo "==> Checking out approved revision ${DEPLOY_SHA} (no hard reset of unrelated files)"
  git fetch origin --tags --prune
  git checkout "${DEPLOY_SHA}"
fi

ACTIVE_SHA="$(git rev-parse --short HEAD)"
echo "==> Deploying commit: ${ACTIVE_SHA}"

mkdir -p backups/deploy
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
echo "${PREV_SHA} -> ${ACTIVE_SHA} profile=${PROFILE}" > "backups/deploy/deploy_${STAMP}.txt"
docker images --digests 'btccode/*' > "backups/deploy/images_${STAMP}.txt" || true

# Optional backup gate
if [[ "${REQUIRE_DB_BACKUP:-}" == "1" ]]; then
  if [[ ! -d backups/mysql ]] || [[ -z "$(ls -A backups/mysql 2>/dev/null || true)" ]]; then
    echo "FAIL: REQUIRE_DB_BACKUP=1 but backups/mysql is empty. Run backup first." >&2
    exit 6
  fi
fi

echo "==> Validating Compose config"
"${COMPOSE[@]}" config >/dev/null

echo "==> Building images (volumes preserved)"
"${COMPOSE[@]}" build

echo "==> Applying migrations (profile migrate)"
"${COMPOSE[@]}" --profile migrate run --rm migrate

echo "==> Recreating services"
"${COMPOSE[@]}" up -d

echo "==> Health checks"
BASE_URL="${BASE_URL:-http://127.0.0.1:8080}" bash deployment/ec2/health-check.sh

echo "==> Smoke (optional)"
if [[ -n "${BTCCODE_API_KEY:-}" ]]; then
  BTCCODE_BASE_URL="${BASE_URL:-http://127.0.0.1:8080}" python scripts/production_smoke.py --quick || {
    echo "WARN: smoke reported failures — investigate before promoting traffic" >&2
  }
else
  echo "SKIP smoke: set BTCCODE_API_KEY for developer API checks"
fi

echo "==> Deploy complete"
echo "Rollback hint: CONFIRM_PRODUCTION=yes DEPLOY_SHA=${PREV_SHA} bash deployment/ec2/deploy.sh ${PROFILE}"
echo "Or: bash deployment/ec2/update-rollback.sh rollback ${PROFILE} <image-tag>"
