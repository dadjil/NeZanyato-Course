$ErrorActionPreference = 'Stop'
$PSScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
Set-Location -Path $Root

$Services = @('auth', 'catalog', 'booking', 'notification', 'web')

foreach ($Service in $Services) {
  $Image = "ghcr.io/dadjil/nezanyato/$Service" + ":develop"
  Write-Host "Building image for $Service"
  docker build -f "apps/$Service/Dockerfile" -t $Image .
}

Write-Host "Loading images into kind"
foreach ($Service in $Services) {
  $Image = "ghcr.io/dadjil/nezanyato/$Service" + ":develop"
  kind load docker-image $Image --name nezanyato
}

Write-Host "Restarting workloads"
kubectl rollout restart deployment/auth deployment/catalog deployment/booking deployment/notification deployment/web -n nezanyato

$StatefulSets = kubectl get statefulset -n nezanyato --no-headers | ForEach-Object { ($_ -split '\s+')[0] }
if ($StatefulSets) {
  kubectl rollout restart statefulset $StatefulSets -n nezanyato
}

Write-Host "Done."
