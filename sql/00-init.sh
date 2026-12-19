#!/bin/sh
# First-boot setup for the local PostgreSQL instance. No cloud account is involved.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -c "CREATE DATABASE metabase_meta"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v analytics_db_password="$ANALYTICS_DB_PASSWORD" \
  -v metabase_app_password="$METABASE_APP_PASSWORD" \
  -v metabase_reader_password="$METABASE_READER_PASSWORD" \
  -f /sql/01-platform.sql

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname metabase_meta -c "ALTER SCHEMA public OWNER TO metabase_app"
