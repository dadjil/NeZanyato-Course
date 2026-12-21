#!/usr/bin/env bash
set -euo pipefail

kubectl port-forward -n ingress-nginx svc/ingress-nginx-controller 8080:80 >/tmp/nezanyato-ingress-pf.log 2>&1 &
INGRESS_PID=$!
kubectl port-forward -n monitoring svc/kube-prometheus-stack-grafana 3000:80 >/tmp/nezanyato-grafana-pf.log 2>&1 &
GRAFANA_PID=$!

echo "Ingress port-forward PID: ${INGRESS_PID} -> http://nezanyato.local:8080/"
echo "Grafana port-forward PID: ${GRAFANA_PID} -> http://127.0.0.1:3000/"
echo "Add to hosts if needed: 127.0.0.1 nezanyato.local"
echo "To stop: kill ${INGRESS_PID} ${GRAFANA_PID}"
