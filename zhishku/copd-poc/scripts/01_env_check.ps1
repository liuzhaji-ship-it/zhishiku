$ErrorActionPreference = 'Stop'

Write-Host "[M1] Env check start"

$required = @("SF_LLM_API_KEY", "DASHSCOPE_API_KEY")
$missing = @()

foreach ($k in $required) {
  $u = [Environment]::GetEnvironmentVariable($k, "User")
  $p = [Environment]::GetEnvironmentVariable($k, "Process")
  if ([string]::IsNullOrWhiteSpace($u) -and [string]::IsNullOrWhiteSpace($p)) {
    $missing += $k
  }
}

if ($missing.Count -gt 0) {
  Write-Host ("Missing env vars: " + ($missing -join ", "))
  exit 2
}

try {
  docker --version | Out-Null
} catch {
  Write-Host "Docker not found. Please install/start Docker Desktop."
  exit 3
}

Write-Host "[OK] Env and Docker check passed"
exit 0
