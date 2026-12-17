<#
 Creates the private "sauti-ai" VM in Azure (run ONCE, after `az login`).
 - No inbound ports: the network security group has no allow rules. Reach it only via Tailscale.
 - Auto-shutdown 23:00 Nairobi (20:00 UTC) to save student credits.
 Needs a Tailscale auth key in the environment (not stored anywhere):
   $env:TAILSCALE_AUTHKEY = "tskey-auth-..."   # admin console > Settings > Keys > reusable OFF, expiry 1 day
#>
param(
  [string]$ResourceGroup = "sauti-rg",
  [string]$Location = "southafricanorth",
  [string]$Size = "Standard_B4as_v2",
  [string]$Name = "sauti-ai"
)
$ErrorActionPreference = "Stop"
if (-not $env:TAILSCALE_AUTHKEY) { throw "Set `$env:TAILSCALE_AUTHKEY first (see header)." }

$tmp = Join-Path $env:TEMP "sauti-cloud-init.yaml"
(Get-Content "$PSScriptRoot\vm\cloud-init.yaml" -Raw).Replace("__TS_AUTHKEY__", $env:TAILSCALE_AUTHKEY) | Set-Content $tmp -Encoding utf8

az group create -n $ResourceGroup -l $Location -o none
az network nsg create -g $ResourceGroup -n "$Name-nsg" -o none   # default rules only: inbound from the internet is denied
az vm create -g $ResourceGroup -n $Name --image Canonical:ubuntu-24_04-lts:server:latest `
  --size $Size --os-disk-size-gb 128 --admin-username azureuser --generate-ssh-keys `
  --nsg "$Name-nsg" --public-ip-sku Standard --custom-data $tmp -o table
if ($LASTEXITCODE -ne 0) { Remove-Item $tmp -Force; throw "VM creation failed (see error above)." }
Remove-Item $tmp -Force
az vm auto-shutdown -g $ResourceGroup -n $Name --time 2000 -o none
Write-Host "VM created. In ~5 minutes it appears in your Tailscale admin console as 'sauti-ai'."


