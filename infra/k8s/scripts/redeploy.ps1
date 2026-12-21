$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "../../..")
Set-Location $root

kubectl config use-context kind-nezanyato | Out-Null

Write-Host "Applying platform manifests..."
kubectl apply -k infra/k8s/platform

Write-Host "Applying local overlay..."
kubectl apply -k infra/k8s/overlays/local

Write-Host "Restarting app deployments..."
kubectl rollout restart deployment/auth deployment/booking deployment/catalog deployment/notification deployment/web -n nezanyato

Write-Host "Waiting for rollouts..."
kubectl rollout status deployment/auth -n nezanyato --timeout=180s
kubectl rollout status deployment/booking -n nezanyato --timeout=180s
kubectl rollout status deployment/catalog -n nezanyato --timeout=180s
kubectl rollout status deployment/notification -n nezanyato --timeout=180s
kubectl rollout status deployment/web -n nezanyato --timeout=180s

Write-Host "Done."
