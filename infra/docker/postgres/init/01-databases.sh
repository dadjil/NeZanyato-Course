#!/bin/bash
set -euo pipefail

create_database() {
  local name="$1"
  local user="$2"
  local password="$3"

  psql --username "$POSTGRES_USER" --dbname postgres --set ON_ERROR_STOP=1 \
    --set db_name="$name" --set db_user="$user" --set db_password="$password" <<'SQL'
CREATE ROLE :"db_user" LOGIN PASSWORD :'db_password';
CREATE DATABASE :"db_name" OWNER :"db_user";
GRANT ALL PRIVILEGES ON DATABASE :"db_name" TO :"db_user";
SQL

  psql --username "$POSTGRES_USER" --dbname "$name" --set ON_ERROR_STOP=1 \
    --command "CREATE EXTENSION IF NOT EXISTS pgcrypto;"
}

create_database "$AUTH_DB_NAME" "$AUTH_DB_USER" "$AUTH_DB_PASSWORD"
create_database "$CATALOG_DB_NAME" "$CATALOG_DB_USER" "$CATALOG_DB_PASSWORD"
create_database "$BOOKING_DB_NAME" "$BOOKING_DB_USER" "$BOOKING_DB_PASSWORD"
create_database "$NOTIFICATION_DB_NAME" "$NOTIFICATION_DB_USER" "$NOTIFICATION_DB_PASSWORD"

psql --username "$POSTGRES_USER" --dbname "$BOOKING_DB_NAME" --set ON_ERROR_STOP=1 \
  --command "CREATE EXTENSION IF NOT EXISTS btree_gist;"
