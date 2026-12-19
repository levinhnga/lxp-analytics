#!/bin/sh
# First-boot setup for the local PostgreSQL instance. No cloud account is involved.
set -eu

: "${PGHOST:?set PGHOST to the local socket directory}"
: "${PGPORT:?set PGPORT}"
: "${POSTGRES_USER:?set POSTGRES_USER}"
: "${POSTGRES_DB:?set POSTGRES_DB}"

exists=$(psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -tAc "SELECT 1 FROM pg_database WHERE datname = 'metabase_meta'")
if [ "$exists" != "1" ]; then
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -c "CREATE DATABASE metabase_meta"
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v analytics_db_password="$ANALYTICS_DB_PASSWORD" \
  -v metabase_app_password="$METABASE_APP_PASSWORD" \
  -v metabase_reader_password="$METABASE_READER_PASSWORD" \
  -f "$(CDPATH= cd -- "$(dirname "$0")/../../sql" && pwd)/01-platform.sql"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname metabase_meta -c "ALTER SCHEMA public OWNER TO metabase_app"
