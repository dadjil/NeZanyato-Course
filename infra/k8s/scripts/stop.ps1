$ErrorActionPreference = "Stop"

Write-Host "Stopping port-forwards..."
Get-CimInstance Win32_Process -Filter "Name='kubectl.exe'" |
  Where-Object { $_.CommandLine -match "port-forward" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

Write-Host "Stopping kind control plane..."
docker stop nezanyato-control-plane | Out-Null

Write-Host "Stopped."
