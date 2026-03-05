$ErrorActionPreference = 'Stop'

Write-Host "[M1] Starting infra..."
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root

docker compose up -d
if ($LASTEXITCODE -ne 0) {
  Write-Host "[FAIL] docker compose up -d failed"
  exit 1
}

Write-Host "[OK] Infra started"
exit 0
