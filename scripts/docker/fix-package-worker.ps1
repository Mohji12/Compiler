# Recreate package-worker + backend with correct MySQL hostname (no volume deletes).
# Run AFTER Docker Desktop is healthy: docker version should return quickly.
# Usage:
#   cd E:\compiler-backend
#   powershell -ExecutionPolicy Bypass -File .\scripts\docker\fix-package-worker.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..\..

$compose = @(
  "-f", "compose.yaml",
  "-f", "compose.staging.yaml",
  "--env-file", ".env.staging"
)

Write-Host "== docker version =="
docker version
if ($LASTEXITCODE -ne 0) { throw "Docker is not healthy. Quit Docker Desktop from the tray, reopen, then retry." }

Write-Host "== current status =="
docker compose @compose ps -a

Write-Host "== rebuild affected images =="
docker compose @compose build package-worker backend

Write-Host "== recreate package-worker + backend only (volumes preserved) =="
docker compose @compose up -d --no-deps --force-recreate package-worker backend

Write-Host "== ensure mysql/redis healthy deps ordering for worker =="
docker compose @compose up -d mysql redis
Start-Sleep -Seconds 5
docker compose @compose up -d package-worker backend

Write-Host "== bring up remaining app stack if needed =="
docker compose @compose up -d

Write-Host "== wait for health =="
$deadline = (Get-Date).AddMinutes(3)
do {
  Start-Sleep -Seconds 5
  $w = docker inspect btccode-package-worker-1 --format "{{.State.Health.Status}}|{{.RestartCount}}|{{.State.Status}}"
  $b = docker inspect btccode-backend-1 --format "{{.State.Health.Status}}|{{.State.Status}}" 2>$null
  Write-Host "worker=$w backend=$b"
  if ($w -match "^healthy\|") { break }
} while ((Get-Date) -lt $deadline)

Write-Host "== env check (must show DB_HOST=mysql) =="
docker inspect btccode-package-worker-1 --format "{{range .Config.Env}}{{println .}}{{end}}" |
  Select-String -Pattern "DB_HOST|REDIS_HOST|RUNNING_IN_DOCKER"

Write-Host "== DB SELECT 1 via temporary container on btccode_data =="
# Password from compose env file substitution — use container env of mysql
docker compose @compose exec -T mysql sh -c 'mysql -ubtccode -p"$MYSQL_PASSWORD" -e "SELECT 1 AS ok;" "$MYSQL_DATABASE"'

Write-Host "== worker logs (tail) =="
docker logs btccode-package-worker-1 --tail 40

Write-Host "== HTTP smoke =="
try {
  (Invoke-WebRequest -Uri http://127.0.0.1:8080/api/v1/health/live -UseBasicParsing -TimeoutSec 15).Content
  (Invoke-WebRequest -Uri http://127.0.0.1:8080/ -UseBasicParsing -TimeoutSec 15).StatusCode
} catch {
  Write-Host "HTTP smoke pending — ensure proxy/frontend are up: $_"
}

Write-Host "Done. Confirm RestartCount is stable: docker inspect btccode-package-worker-1 --format '{{.RestartCount}}'"
