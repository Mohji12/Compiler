#!/usr/bin/env bash
# btcCode Studio developer API — curl examples (no secrets committed).
#   export BTCCODE_API_BASE=http://127.0.0.1:8080
#   export BTCCODE_API_KEY=btc_live_...
set -euo pipefail

BASE="${BTCCODE_API_BASE:-http://127.0.0.1:8080}"
KEY="${BTCCODE_API_KEY:?Set BTCCODE_API_KEY}"

echo "== languages =="
curl -sS -H "X-API-Key: $KEY" "$BASE/api/v1/developer/languages" | head -c 400
echo

echo "== runtimes =="
curl -sS -H "X-API-Key: $KEY" "$BASE/api/v1/developer/runtimes"
echo

echo "== sync execute =="
curl -sS -X POST -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"language_id":71,"source_code":"print(10+20)\n","stdin":"","runtime_id":"python-standard"}' \
  "$BASE/api/v1/developer/execute"
echo

echo "== async submit =="
SUB=$(curl -sS -X POST -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"language_id":71,"source_code":"print(\"async-ok\")\n"}' \
  "$BASE/api/v1/developer/submissions")
echo "$SUB"
SID=$(python -c "import json,sys; print(json.load(sys.stdin)['id'])" <<<"$SUB")

echo "== poll =="
for i in 1 2 3 4 5 6 7 8 9 10; do
  RES=$(curl -sS -H "X-API-Key: $KEY" "$BASE/api/v1/developer/submissions/$SID")
  echo "$RES"
  echo "$RES" | grep -q '"status_id": 3' && break
  sleep 1
done

echo "== usage =="
curl -sS -H "X-API-Key: $KEY" "$BASE/api/v1/developer/usage"
echo

echo "== missing auth (expect 401) =="
curl -sS -o /dev/null -w "%{http_code}\n" "$BASE/api/v1/developer/languages"

echo "== rate limit tip =="
echo "Burst POST /developer/execute carefully; default RPM is often 10. Expect HTTP 429."
