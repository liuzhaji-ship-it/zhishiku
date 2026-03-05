$ErrorActionPreference = 'Stop'

Write-Host "[LITE] install deps"
pip install -r .\requirements.txt -q

$env:DASHSCOPE_API_KEY = [Environment]::GetEnvironmentVariable("DASHSCOPE_API_KEY", "User")
$env:SF_LLM_API_KEY = [Environment]::GetEnvironmentVariable("SF_LLM_API_KEY", "User")

Write-Host "[LITE] start service"
$job = Start-Process -FilePath python -ArgumentList "-m uvicorn app:app --host 127.0.0.1 --port 18080" -WorkingDirectory "." -PassThru
Start-Sleep -Seconds 5

Write-Host "[LITE] health"
Invoke-RestMethod -Uri "http://127.0.0.1:18080/health" -Method Get | ConvertTo-Json -Depth 6

Write-Host "[LITE] ingest"
Invoke-RestMethod -Uri "http://127.0.0.1:18080/ingest" -Method Post | ConvertTo-Json -Depth 6

Write-Host "[LITE] ask"
$body = @{ question = "《浅谈人工智能》中把人工智能归纳为哪六个学科？"; top_k = 5 } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:18080/ask" -Method Post -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 8

Write-Host "[LITE] done, pid=$($job.Id)"
