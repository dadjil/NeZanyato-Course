$ErrorActionPreference = "Stop"

Write-Host "Starting kind control plane..."
docker start nezanyato-control-plane | Out-Null

Write-Host "Waiting for Kubernetes API..."
kubectl config use-context kind-nezanyato | Out-Null
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
  try {
    kubectl get nodes --request-timeout=5s 1>$null 2>$null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
  } catch {}
  Start-Sleep -Seconds 2
}
if (-not $ready) { throw "Kubernetes API did not become ready" }

Write-Host "Ensuring ingress-ready label..."
kubectl label node nezanyato-control-plane ingress-ready=true --overwrite | Out-Null

Write-Host "Waiting for pods in nezanyato..."
kubectl wait --for=condition=Ready pods --all -n nezanyato --timeout=300s

Write-Host "Starting port-forwards..."
& "$PSScriptRoot/port-forward.ps1"

Write-Host "Done."
