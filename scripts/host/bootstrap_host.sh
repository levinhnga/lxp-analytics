#!/bin/sh
# Creates the host directories and a mode-600 secret file outside the repo.
set -eu

ROOT="${HOME}/.lxp-analytics"
mkdir -p "$ROOT/parquet" "$ROOT/models" "$ROOT/traces"
chmod 700 "$ROOT" "$ROOT/parquet" "$ROOT/models" "$ROOT/traces"

SECRETS="$ROOT/secrets.env"
if [ -f "$SECRETS" ]; then
  chmod 600 "$SECRETS"
  echo "Secret file already exists: $SECRETS"
  exit 0
fi

postgres_password=$(openssl rand -hex 24)
analytics_password=$(openssl rand -hex 24)
metabase_app_password=$(openssl rand -hex 24)
metabase_reader_password=$(openssl rand -hex 24)
metabase_admin_password=$(openssl rand -hex 24)
grafana_password=$(openssl rand -hex 24)
internal_token=$(openssl rand -hex 24)
webhook_secret=$(openssl rand -hex 24)
api_key=$(openssl rand -hex 24)

umask 077
cat > "$SECRETS" <<EOF
POSTGRES_PASSWORD=${postgres_password}
ANALYTICS_DB_PASSWORD=${analytics_password}
POSTGRES_DSN=postgresql://simzy_app:${analytics_password}@127.0.0.1:5433/simzy_data
VALKEY_URL=redis://127.0.0.1:6379/0
PARQUET_DIR=${ROOT}/parquet
MODELS_DIR=${ROOT}/models
LXP_SQL_CONNECTION=
ANALYTICS_API_KEYS=9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f:${api_key}
INTERNAL_TOKEN=${internal_token}
WEBHOOK_SIGNING_SECRET=${webhook_secret}
GRAFANA_ADMIN_PASSWORD=${grafana_password}
METABASE_ADMIN_EMAIL=admin@simzy.local
METABASE_ADMIN_PASSWORD=${metabase_admin_password}
METABASE_APP_PASSWORD=${metabase_app_password}
METABASE_READER_PASSWORD=${metabase_reader_password}
METABASE_URL=http://127.0.0.1:3000
METABASE_DB_HOST=127.0.0.1
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:3b
COMPLETION_CUTOFF=0.4
INACTIVITY_DAYS=14
SUBSCRIPTION_ENDING_DAYS=7
EOF
chmod 600 "$SECRETS"
echo "Secret file: $SECRETS"
echo "Put the read-only LXP connection string in LXP_SQL_CONNECTION."
echo "Copy the master-tenant API key into the backoffice analyticsApiKey setting."
