#!/bin/sh
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
SELECT 'CREATE DATABASE metabase_meta'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'metabase_meta')\gexec
SELECT 'CREATE DATABASE airflow'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'airflow')\gexec
SQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v analytics_db_password="$ANALYTICS_DB_PASSWORD" \
  -v metabase_app_password="$METABASE_APP_PASSWORD" \
  -v metabase_reader_password="$METABASE_READER_PASSWORD" \
  -f /sql/01-platform.sql

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname metabase_meta \
  -c "ALTER SCHEMA public OWNER TO metabase_app"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
CREATE ROLE airbyte_writer LOGIN PASSWORD '${AIRBYTE_DB_PASSWORD}';
CREATE SCHEMA IF NOT EXISTS landing;
GRANT CONNECT, CREATE, TEMP ON DATABASE simzy_data TO airbyte_writer;
GRANT USAGE, CREATE ON SCHEMA landing TO airbyte_writer;
GRANT USAGE ON SCHEMA landing TO simzy_app;
ALTER DEFAULT PRIVILEGES FOR ROLE airbyte_writer IN SCHEMA landing GRANT SELECT ON TABLES TO simzy_app;
SQL
