#!/bin/sh
set -eu

echo "[migrate] waiting for database ${DB_HOST}:${DB_PORT}..."
python - <<'PY'
import os, sys, time
import pymysql

host = os.environ["DB_HOST"]
port = int(os.environ.get("DB_PORT", "3306"))
user = os.environ["DB_USER"]
password = os.environ["DB_PASSWORD"]
db = os.environ["DB_NAME"]
deadline = time.time() + int(os.environ.get("DB_WAIT_SECONDS", "90"))
last = None
while time.time() < deadline:
    try:
        conn = pymysql.connect(
            host=host, port=port, user=user, password=password, database=db,
            connect_timeout=5, charset="utf8mb4",
        )
        conn.close()
        print("[migrate] database connectivity verified")
        sys.exit(0)
    except Exception as exc:
        last = exc
        time.sleep(2)
print(f"[migrate] FATAL: database not ready: {last}", file=sys.stderr)
sys.exit(1)
PY

echo "[migrate] current revision:"
alembic current || true

echo "[migrate] upgrading to head (run only one migrate job at a time)..."
alembic upgrade head
echo "[migrate] complete"
