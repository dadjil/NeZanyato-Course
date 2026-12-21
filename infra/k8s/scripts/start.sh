#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"

echo "Starting kind control plane..."
docker start nezanyato-control-plane >/dev/null

echo "Waiting for Kubernetes API..."
kubectl config use-context kind-nezanyato >/dev/null
for i in $(seq 1 60); do
  if kubectl get nodes --request-timeout=5s >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "Ensuring ingress-ready label..."
kubectl label node nezanyato-control-plane ingress-ready=true --overwrite >/dev/null

echo "Waiting for pods in nezanyato..."
kubectl wait --for=condition=Ready pods --all -n nezanyato --timeout=300s || true

echo "Starting port-forwards..."
bash infra/k8s/scripts/port-forward.sh

echo "Done."
