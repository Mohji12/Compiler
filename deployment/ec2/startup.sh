#!/usr/bin/env bash
# Start btcCode Studio on EC2 (staging | production).
# Usage: bash deployment/ec2/startup.sh [staging|production]
set -euo pipefail

PROFILE="${1:-staging}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${ROOT}"

if [[ "${PROFILE}" == "staging" ]]; then
  ENV_FILE="${ENV_FILE:-.env.ec2}"
  if [[ ! -f "${ENV_FILE}" ]]; then
    echo "Missing ${ENV_FILE}. Copy deployment/ec2/env.ec2.staging.example" >&2
    exit 1
  fi
  COMPOSE=(docker compose
    -f compose.yaml
    -f compose.staging.yaml
    -f deployment/ec2/compose.ec2.staging.yaml
    --env-file "${ENV_FILE}")
elif [[ "${PROFILE}" == "production" ]]; then
  ENV_FILE="${ENV_FILE:-.env.ec2.production}"
  if [[ ! -f "${ENV_FILE}" ]]; then
    echo "Missing ${ENV_FILE}. Copy deployment/ec2/env.ec2.production.example" >&2
    exit 1
  fi
  COMPOSE=(docker compose
    -f compose.yaml
    -f compose.production.yaml
    -f deployment/ec2/compose.ec2.production.yaml
    --env-file "${ENV_FILE}")
else
  echo "Usage: $0 [staging|production]" >&2
  exit 1
fi

echo "==> Building images (${PROFILE})"
"${COMPOSE[@]}" build

if [[ "${PROFILE}" == "staging" ]]; then
  echo "==> Starting data plane"
  "${COMPOSE[@]}" up -d mysql redis
  echo "==> Waiting for MySQL healthy"
  sleep 8
fi

echo "==> Running migrations"
"${COMPOSE[@]}" --profile migrate run --rm migrate

echo "==> Starting application stack"
"${COMPOSE[@]}" up -d

echo "==> Done. Run: bash deployment/ec2/health-check.sh"
"${COMPOSE[@]}" ps
