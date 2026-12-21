#!/usr/bin/env bash
set -euo pipefail

echo "Stopping port-forwards..."
pkill -f "kubectl port-forward" || true

echo "Stopping kind control plane..."
docker stop nezanyato-control-plane >/dev/null

echo "Stopped."
