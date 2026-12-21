#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"

kubectl config use-context kind-nezanyato >/dev/null

echo "Applying platform manifests..."
kubectl apply -k infra/k8s/platform

echo "Applying local overlay..."
kubectl apply -k infra/k8s/overlays/local

echo "Restarting app deployments..."
kubectl rollout restart deployment/auth deployment/booking deployment/catalog deployment/notification deployment/web -n nezanyato

echo "Waiting for rollouts..."
kubectl rollout status deployment/auth -n nezanyato --timeout=180s
kubectl rollout status deployment/booking -n nezanyato --timeout=180s
kubectl rollout status deployment/catalog -n nezanyato --timeout=180s
kubectl rollout status deployment/notification -n nezanyato --timeout=180s
kubectl rollout status deployment/web -n nezanyato --timeout=180s

echo "Done."
