<# Manage the sauti-ai VM:  .\ai_server.ps1 start|stop|status|logs   (stop = deallocate, so no compute cost) #>
param([Parameter(Mandatory)][ValidateSet("start","stop","status","logs")][string]$Action,
      [string]$ResourceGroup = "sauti-rg", [string]$Name = "sauti-ai")
switch ($Action) {
  "start"  { az vm start -g $ResourceGroup -n $Name; Write-Host "Started. Give it ~1 minute, then: curl http://sauti-ai:11434/api/tags" }
  "stop"   { az vm deallocate -g $ResourceGroup -n $Name; Write-Host "Deallocated (compute billing stopped)." }
  "status" { az vm get-instance-view -g $ResourceGroup -n $Name --query "instanceView.statuses[?starts_with(code,'PowerState')].displayStatus | [0]" -o tsv }
  "logs"   { tailscale ssh azureuser@sauti-ai "journalctl -u ollama -n 100 --no-pager" }
}
