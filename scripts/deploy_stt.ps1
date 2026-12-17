<# Deploys the speech-to-text service to the sauti-ai VM over Tailscale. Run from the repo root:  .\scripts\deploy_stt.ps1
   Afterwards set STT_BASE_URL=http://sauti-ai:8001 in backend\.env. The port is reachable only through Tailscale (ufw + Azure NSG). #>
$ErrorActionPreference = "Stop"
$ts = "C:\Program Files\Tailscale\tailscale.exe"
$root = Split-Path $PSScriptRoot
& $ts ssh azureuser@sauti-ai "mkdir -p ~/stt-upload"
Get-Content "$root\stt\app.py" -Raw | & $ts ssh azureuser@sauti-ai "cat > ~/stt-upload/app.py"
Get-Content "$root\stt\requirements.txt" -Raw | & $ts ssh azureuser@sauti-ai "cat > ~/stt-upload/requirements.txt"
Get-Content "$root\stt\deploy.sh" -Raw | & $ts ssh azureuser@sauti-ai "tr -d '\r' > ~/stt-upload/deploy.sh && bash ~/stt-upload/deploy.sh"
