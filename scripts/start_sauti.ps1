<# One command to get everything running for a demo:  .\scripts\start_sauti.ps1
   1. starts the AI VM (if stopped)  2. checks Tailscale + Ollama  3. starts Sauti's Postgres  4. migrates + seeds
   5. builds the panel if needed     6. starts Sauti (Daphne, :8765) and the Haki demo portal (:5174) in new windows #>
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot
$ts = "C:\Program Files\Tailscale\tailscale.exe"
$py = "$root\backend\.venv\Scripts\python.exe"

Write-Host "1/6 AI server (Azure VM)..."
$state = & "$PSScriptRoot\ai_server.ps1" status
if ($state -notmatch "running") { & "$PSScriptRoot\ai_server.ps1" start }

Write-Host "2/6 Tailscale + Ollama..."
if ((& $ts status 2>&1 | Out-String) -match "Logged out|stopped") { throw "Tailscale is not connected. Open Tailscale and sign in." }
$ok = $false
foreach ($i in 1..30) {
  try { Invoke-RestMethod "http://sauti-ai:11434/api/tags" -TimeoutSec 4 | Out-Null; $ok = $true; break } catch { Start-Sleep 6 }
}
if (-not $ok) { throw "Ollama on sauti-ai is not answering. Check: .\scripts\ai_server.ps1 logs" }
Write-Host "   AI server reachable."

Write-Host "3/6 Postgres..."
docker compose -f "$root\docker-compose.yml" --env-file "$root\backend\.env" up -d | Out-Null
Start-Sleep 4

Write-Host "4/6 Migrate + seed..."
Push-Location "$root\backend"
& $py manage.py migrate --noinput | Out-Null
& $py manage.py seed_sauti | Out-Null
& $py manage.py shell -c "from apps.audit.service import seed_tool_values; seed_tool_values()"
& $py manage.py export_portal_secret haki-client-portal "$root\hosts\haki-portal\.env" | Out-Null
Pop-Location

Write-Host "5/6 Panel build..."
if (-not (Test-Path "$root\backend\widget_dist\panel\index.html")) {
  Push-Location "$root\panel"; npm install --no-audit --no-fund; npm run build; Pop-Location
}

Write-Host "6/6 Starting Sauti (:8765) and the Haki demo portal (:5174)..."
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$root\backend'; .\.venv\Scripts\daphne.exe -b 127.0.0.1 -p 8765 sauti.asgi:application"
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$root\hosts\haki-portal'; & '$py' server.py"
Write-Host "Done. Health: http://localhost:8765/api/v1/health   Haki portal: http://localhost:5174"
Write-Host "Green Com portal: see docs\portal_integration.md (backend :8010, frontend :5173)."
