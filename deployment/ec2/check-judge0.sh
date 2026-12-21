#!/usr/bin/env bash
# Verify Judge0 reachability for EC2 private staging.
# Usage: bash deployment/ec2/check-judge0.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${ROOT}"
ENV_FILE="${ENV_FILE:-.env.ec2}"
BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"
FAIL=0

echo "==> Host loopback Judge0"
if curl -sS -o /dev/null -w "%{http_code}" --max-time 5 http://127.0.0.1:2358/ | grep -Eq '^(200|401)$'; then
  echo "PASS host :2358 responds"
else
  echo "FAIL host :2358 (connection refused or unexpected). Start Judge0 CE — see deployment/ec2/judge0.md"
  FAIL=1
fi

echo "==> Judge0 containers"
if docker ps --format '{{.Names}}' | grep -qi judge0; then
  docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' | grep -i judge0 || true
  echo "PASS judge0 containers present"
else
  echo "FAIL no judge0 containers in docker ps"
  FAIL=1
fi

echo "==> Backend env (must not be localhost)"
if [[ -f "${ENV_FILE}" ]]; then
  COMPOSE=(docker compose -f compose.yaml -f compose.staging.yaml -f deployment/ec2/compose.ec2.staging.yaml --env-file "${ENV_FILE}")
else
  COMPOSE=(docker compose -f compose.yaml -f compose.staging.yaml)
fi
JURL="$("${COMPOSE[@]}" exec -T backend printenv JUDGE0_URL 2>/dev/null || true)"
echo "JUDGE0_URL=${JURL}"
if [[ -z "${JURL}" ]]; then
  echo "FAIL backend JUDGE0_URL empty / backend not running"
  FAIL=1
elif [[ "${JURL}" == *"localhost"* ]] || [[ "${JURL}" == *"127.0.0.1"* ]]; then
  echo "FAIL backend JUDGE0_URL uses loopback inside container — set JUDGE0_DOCKER_URL=http://host.docker.internal:2358"
  FAIL=1
else
  echo "PASS backend JUDGE0_URL looks container-reachable"
fi

echo "==> Studio health"
HEALTH="$(curl -sS --max-time 30 "${BASE_URL}/api/v1/health" || true)"
echo "${HEALTH}"
if echo "${HEALTH}" | grep -q '"judge0_status":"healthy"'; then
  echo "PASS judge0_status=healthy"
else
  echo "FAIL judge0_status not healthy (Enhanced Python may still work)"
  FAIL=1
fi

if [[ "${FAIL}" -ne 0 ]]; then
  echo "Judge0 check FAILED"
  exit 1
fi
echo "Judge0 check PASSED"
