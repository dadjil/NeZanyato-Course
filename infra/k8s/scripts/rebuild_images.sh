#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"

SERVICES=(auth catalog booking notification web)

for service in "${SERVICES[@]}"; do
  echo "Building image for $service"
  docker buildx build --file "apps/${service}/Dockerfile" --tag "ghcr.io/dadjil/nezanyato/${service}:develop" .
done

echo "Loading images into kind"
for service in "${SERVICES[@]}"; do
  kind load docker-image "ghcr.io/dadjil/nezanyato/${service}:develop" --name nezanyato
done

echo "Restarting workloads"
kubectl rollout restart deployment/auth deployment/catalog deployment/booking deployment/notification deployment/web -n nezanyato

echo "Done."
