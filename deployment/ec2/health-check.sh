#!/usr/bin/env bash
# Health verification for private EC2 staging/production entrypoint.
# Usage: BASE_URL=http://127.0.0.1:8080 bash deployment/ec2/health-check.sh
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"
FAIL=0

check() {
  local name="$1" url="$2" expect="${3:-200}"
  code="$(curl -sS -o /tmp/btccode_hc_body -w '%{http_code}' --max-time 15 "${url}" || true)"
  if [[ "${code}" == "${expect}" ]]; then
    echo "PASS ${name} HTTP ${code}"
  else
    echo "FAIL ${name} HTTP ${code} (expected ${expect})"
    head -c 200 /tmp/btccode_hc_body || true
    echo
    FAIL=1
  fi
}

check "frontend" "${BASE_URL}/"
check "live" "${BASE_URL}/api/v1/health/live"
check "ready" "${BASE_URL}/api/v1/health/ready"

echo "==> Judge0 dependency (multi-language / Python Standard)"
HEALTH_JSON="$(curl -sS --max-time 30 "${BASE_URL}/api/v1/health" || true)"
echo "${HEALTH_JSON}"
if echo "${HEALTH_JSON}" | grep -q '"judge0_status":"healthy"'; then
  echo "PASS judge0_status=healthy"
else
  echo "FAIL judge0_status not healthy — Enhanced Python may work; C/Java/JS will not. See deployment/ec2/judge0.md"
  FAIL=1
fi

echo "==> Compose status"
docker compose ps 2>/dev/null || docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

# Internal services must NOT be published publicly
for port in 3306 6379 2358 8090 3001 8000; do
  if ss -lnt 2>/dev/null | grep -qE "0\\.0\\.0\\.0:${port}|\\*:${port}"; then
    echo "FAIL public listen on :${port} detected"
    FAIL=1
  else
    echo "PASS no public bind on :${port} (or ss unavailable)"
  fi
done

if [[ "${FAIL}" -ne 0 ]]; then
  echo "Health check FAILED"
  exit 1
fi
echo "Health check PASSED"
