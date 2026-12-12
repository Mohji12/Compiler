#!/usr/bin/env bash
# Update / rollback helpers for EC2 Compose deployments.
# Usage:
#   bash deployment/ec2/update-rollback.sh update staging
#   bash deployment/ec2/update-rollback.sh rollback staging <image-tag>
set -euo pipefail

ACTION="${1:-}"
PROFILE="${2:-staging}"
TAG="${3:-}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${ROOT}"

if [[ "${PROFILE}" == "staging" ]]; then
  ENV_FILE="${ENV_FILE:-.env.ec2}"
  COMPOSE=(docker compose -f compose.yaml -f compose.staging.yaml -f deployment/ec2/compose.ec2.staging.yaml --env-file "${ENV_FILE}")
else
  ENV_FILE="${ENV_FILE:-.env.ec2.production}"
  COMPOSE=(docker compose -f compose.yaml -f compose.production.yaml -f deployment/ec2/compose.ec2.production.yaml --env-file "${ENV_FILE}")
fi

case "${ACTION}" in
  update)
    echo "==> Recording current image digests"
    mkdir -p backups/deploy
    docker images --digests 'btccode/*' > "backups/deploy/images_$(date -u +%Y%m%dT%H%M%SZ).txt" || true
    echo "==> Pull/build + rolling recreate (volumes preserved)"
    "${COMPOSE[@]}" build
    "${COMPOSE[@]}" --profile migrate run --rm migrate
    "${COMPOSE[@]}" up -d
    bash deployment/ec2/health-check.sh
    ;;
  rollback)
    if [[ -z "${TAG}" ]]; then
      echo "Usage: $0 rollback ${PROFILE} <tag e.g. 0.1.0>" >&2
      exit 1
    fi
    echo "==> Retagging known good images to active tags (example)"
    echo "Manually ensure images exist, then:"
    echo "  docker tag btccode/backend:${TAG} btccode/backend:0.1.0"
    echo "  docker tag btccode/frontend:${TAG} btccode/frontend:0.1.0"
    echo "  docker tag btccode/enhanced-python:${TAG} btccode/enhanced-python:0.1.0"
    echo "  docker tag btccode/language-server:${TAG} btccode/language-server:0.1.0"
    echo "  docker tag btccode/package-worker:${TAG} btccode/package-worker:0.1.0"
    echo "  docker tag btccode/proxy:${TAG} btccode/proxy:0.1.0"
    "${COMPOSE[@]}" up -d
    bash deployment/ec2/health-check.sh
    ;;
  *)
    echo "Usage: $0 {update|rollback} [staging|production] [tag]" >&2
    exit 1
    ;;
esac
