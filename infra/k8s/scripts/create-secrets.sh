#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"

if [[ ! -f .env ]]; then
  echo "Missing .env. Copy .env.example to .env and fill real values first." >&2
  exit 1
fi

TMP_ENV="$(mktemp)"
trap 'rm -f "$TMP_ENV"' EXIT
umask 077

if command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  PY=python
fi

if command -v kubectl >/dev/null 2>&1; then
  KUBECTL="kubectl"
else
  KUBECTL="kubectl.exe"
fi

"$PY" - > "$TMP_ENV" <<'PY'
import re
import shlex
from pathlib import Path

KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

for raw in Path(".env").read_text(encoding="utf-8-sig").splitlines():
    line = raw.strip()
    if not line or line.startswith("#"):
        continue
    if line.startswith("export "):
        line = line[len("export "):].strip()
    if "=" not in line:
        continue
    key, value = line.split("=", 1)
    key = key.strip()
    if not KEY.match(key):
        continue
    value = value.strip()
    if len(value) >= 2 and value[0] in ("'", '"') and value[-1] == value[0]:
        value = value[1:-1]
    else:
        value = value.split(" #", 1)[0].rstrip()
    print(f"export {key}={shlex.quote(value)}")
PY

set -a
# shellcheck disable=SC1090
. "$TMP_ENV"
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
  NZ_VALUE="$1" "$PY" -c 'import os, urllib.parse; print(urllib.parse.quote_plus(os.environ["NZ_VALUE"]))'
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

"$KUBECTL" create namespace nezanyato --dry-run=client -o yaml | "$KUBECTL" apply -f -

"$KUBECTL" -n nezanyato create secret generic nezanyato-secrets \
  --from-literal=AUTH_DATABASE_URL="$(db_url "$AUTH_DB_USER" "$AUTH_DB_PASSWORD" auth-db-rw "$AUTH_DB_NAME")" \
  --from-literal=CATALOG_DATABASE_URL="$(db_url "$CATALOG_DB_USER" "$CATALOG_DB_PASSWORD" catalog-db-rw "$CATALOG_DB_NAME")" \
  --from-literal=BOOKING_DATABASE_URL="$(db_url "$BOOKING_DB_USER" "$BOOKING_DB_PASSWORD" booking-db-rw "$BOOKING_DB_NAME")" \
  --from-literal=NOTIFICATION_DATABASE_URL="$(db_url "$NOTIFICATION_DB_USER" "$NOTIFICATION_DB_PASSWORD" notification-db-rw "$NOTIFICATION_DB_NAME")" \
  --from-literal=JWT_SECRET="$JWT_SECRET" \
  --from-literal=SEED_ADMIN_EMAIL="${SEED_ADMIN_EMAIL:-}" \
  --from-literal=SEED_ADMIN_PASSWORD="${SEED_ADMIN_PASSWORD:-}" \
  --dry-run=client -o yaml | "$KUBECTL" apply -f -

for service in auth catalog booking notification; do
  upper="${service^^}"
  user_var="${upper}_DB_USER"
  password_var="${upper}_DB_PASSWORD"
  "$KUBECTL" -n nezanyato create secret generic "${service}-db-credentials" \
    --type=kubernetes.io/basic-auth \
    --from-literal=username="${!user_var}" \
    --from-literal=password="${!password_var}" \
    --dry-run=client -o yaml | "$KUBECTL" apply -f -
done

"$KUBECTL" -n nezanyato create secret generic nezanyato-postgres-superuser \
  --type=kubernetes.io/basic-auth \
  --from-literal=username=postgres \
  --from-literal=password="$POSTGRES_ADMIN_PASSWORD" \
  --dry-run=client -o yaml | "$KUBECTL" apply -f -

echo "Secrets created in namespace nezanyato from .env."
