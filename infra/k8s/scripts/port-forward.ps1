$ErrorActionPreference = "Stop"

Write-Host "Starting port-forwards..."

$ingress = Start-Process kubectl -ArgumentList "port-forward -n ingress-nginx svc/ingress-nginx-controller 8080:80" -PassThru -WindowStyle Hidden
$grafana = Start-Process kubectl -ArgumentList "port-forward -n monitoring svc/kube-prometheus-stack-grafana 3000:80" -PassThru -WindowStyle Hidden

Write-Host "Ingress port-forward PID: $($ingress.Id) -> http://nezanyato.local:8080/"
Write-Host "Grafana port-forward PID: $($grafana.Id) -> http://127.0.0.1:3000/"
Write-Host "Add to hosts if needed: 127.0.0.1 nezanyato.local"
Write-Host "To stop: Stop-Process -Id $($ingress.Id),$($grafana.Id)"
