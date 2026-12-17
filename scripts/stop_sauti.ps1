<# Stops the demo:  .\scripts\stop_sauti.ps1 [-KeepVM]
   Closes Sauti and the Haki portal, stops Postgres, and DEALLOCATES the Azure VM (so it stops costing credits). #>
param([switch]$KeepVM)
$root = Split-Path $PSScriptRoot
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "daphne.*sauti.asgi|haki-portal|hosts\\haki-portal.*server.py" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
docker compose -f "$root\docker-compose.yml" --env-file "$root\backend\.env" stop | Out-Null
if (-not $KeepVM) { & "$PSScriptRoot\ai_server.ps1" stop }
Write-Host "Stopped."
