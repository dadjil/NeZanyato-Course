#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"

if [[ ! -f .env ]]; then
  echo "Missing .env. Copy .env.example to .env and fill real values first." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1091
. ./.env
set +a

: "${JWT_SECRET:?JWT_SECRET must be set in .env}"
: "${POSTGRES_ADMIN_PASSWORD:?POSTGRES_ADMIN_PASSWORD must be set in .env}"
: "${AUTH_DB_USER:?AUTH_DB_USER must be set in .env}"
: "${AUTH_DB_PASSWORD:?AUTH_DB_PASSWORD must be set in .env}"
: "${AUTH_DB_NAME:?AUTH_DB_NAME must be set in .env}"
: "${CATALOG_DB_USER:?CATALOG_DB_USER must be set in .env}"
: "${CATALOG_DB_PASSWORD:?CATALOG_DB_PASSWORD must be set in .env}"
: "${CATALOG_DB_NAME:?CATALOG_DB_NAME must be set in .env}"
: "${BOOKING_DB_USER:?BOOKING_DB_USER must be set in .env}"
: "${BOOKING_DB_PASSWORD:?BOOKING_DB_PASSWORD must be set in .env}"
: "${BOOKING_DB_NAME:?BOOKING_DB_NAME must be set in .env}"
: "${NOTIFICATION_DB_USER:?NOTIFICATION_DB_USER must be set in .env}"
: "${NOTIFICATION_DB_PASSWORD:?NOTIFICATION_DB_PASSWORD must be set in .env}"
: "${NOTIFICATION_DB_NAME:?NOTIFICATION_DB_NAME must be set in .env}"

urlencode() {
  NZ_VALUE="$1" uv run python -c 'import os, urllib.parse; print(urllib.parse.quote_plus(os.environ["NZ_VALUE"]))'
}

db_url() {
  local user="$1"
  local password="$2"
  local host="$3"
  local database="$4"
  printf 'postgresql+asyncpg://%s:%s@%s:5432/%s' \
    "$(urlencode "$user")" \
    "$(urlencode "$password")" \
    "$host" \
    "$(urlencode "$database")"
}

kubectl create namespace nezanyato --dry-run=client -o yaml | kubectl apply -f -

kubectl -n nezanyato create secret generic nezanyato-secrets \
  --from-literal=AUTH_DATABASE_URL="$(db_url "$AUTH_DB_USER" "$AUTH_DB_PASSWORD" auth-db "$AUTH_DB_NAME")" \
  --from-literal=CATALOG_DATABASE_URL="$(db_url "$CATALOG_DB_USER" "$CATALOG_DB_PASSWORD" catalog-db "$CATALOG_DB_NAME")" \
  --from-literal=BOOKING_DATABASE_URL="$(db_url "$BOOKING_DB_USER" "$BOOKING_DB_PASSWORD" booking-db "$BOOKING_DB_NAME")" \
  --from-literal=NOTIFICATION_DATABASE_URL="$(db_url "$NOTIFICATION_DB_USER" "$NOTIFICATION_DB_PASSWORD" notification-db "$NOTIFICATION_DB_NAME")" \
  --from-literal=JWT_SECRET="$JWT_SECRET" \
  --from-literal=SEED_ADMIN_EMAIL="${SEED_ADMIN_EMAIL:-}" \
  --from-literal=SEED_ADMIN_PASSWORD="${SEED_ADMIN_PASSWORD:-}" \
  --dry-run=client -o yaml | kubectl apply -f -

for service in auth catalog booking notification; do
  upper="${service^^}"
  user_var="${upper}_DB_USER"
  password_var="${upper}_DB_PASSWORD"
  kubectl -n nezanyato create secret generic "${service}-db-credentials" \
    --type=kubernetes.io/basic-auth \
    --from-literal=username="${!user_var}" \
    --from-literal=password="${!password_var}" \
    --dry-run=client -o yaml | kubectl apply -f -
done

kubectl -n nezanyato create secret generic nezanyato-postgres-superuser \
  --type=kubernetes.io/basic-auth \
  --from-literal=username=postgres \
  --from-literal=password="$POSTGRES_ADMIN_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "Secrets created in namespace nezanyato from .env."
