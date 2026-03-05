$ErrorActionPreference = 'Continue'

Write-Host "[M1] Health check..."
$targets = @(
  @{Name="PostgreSQL"; Host="127.0.0.1"; Port=5432},
  @{Name="Redis"; Host="127.0.0.1"; Port=6379},
  @{Name="Nginx"; Host="127.0.0.1"; Port=8080}
)

$failed = @()
foreach ($t in $targets) {
  $ok = Test-NetConnection -ComputerName $t.Host -Port $t.Port -InformationLevel Quiet
  if ($ok) {
    Write-Host ("[OK] " + $t.Name + " " + $t.Host + ":" + $t.Port)
  } else {
    Write-Host ("[FAIL] " + $t.Name + " " + $t.Host + ":" + $t.Port)
    $failed += $t.Name
  }
}

if ($failed.Count -gt 0) {
  Write-Host ("Health check failed: " + ($failed -join ", "))
  exit 1
}

Write-Host "[OK] All ports reachable"
exit 0
