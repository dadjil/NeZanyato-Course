#!/bin/sh
set -eu

ALEMBIC_CONFIG="${ALEMBIC_CONFIG:?ALEMBIC_CONFIG is required}"
SERVICE_MODULE="${SERVICE_MODULE:?SERVICE_MODULE is required}"
SERVICE_PORT="${SERVICE_PORT:?SERVICE_PORT is required}"

python -m alembic -c "$ALEMBIC_CONFIG" upgrade head

exec python -m uvicorn "$SERVICE_MODULE:app" \
  --host 0.0.0.0 \
  --port "$SERVICE_PORT" \
  --proxy-headers \
  --forwarded-allow-ips '*'
