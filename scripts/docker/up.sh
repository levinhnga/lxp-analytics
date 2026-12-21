#!/bin/sh
# Starts the analytics platform in Docker and installs local Airbyte.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
DATA_ROOT="${LXP_ANALYTICS_DATA:-$HOME/.lxp-analytics}"
SECRETS="$DATA_ROOT/secrets.env"
AIRBYTE_ENV="$DATA_ROOT/airbyte.env"

if [ ! -f "$SECRETS" ]; then
  echo "Run scripts/host/bootstrap_host.sh first." >&2
  exit 1
fi

(
  # shellcheck disable=SC1090
  . "$SECRETS"
  if [ -z "${LXP_JWT_KEY:-}" ] || [ -z "${LXP_JWT_ISSUER:-}" ] || [ -z "${LXP_GATEWAY_SQL_CONNECTION:-}" ]; then
    echo "Set LXP_JWT_KEY, LXP_JWT_ISSUER and LXP_GATEWAY_SQL_CONNECTION in $SECRETS." >&2
    exit 1
  fi
)

start_docker() {
  if docker info >/dev/null 2>&1; then
    return 0
  fi
  # Docker Desktop 4.74 crashes when launched from a large shell environment.
  env -i HOME="$HOME" USER="$USER" LOGNAME="${LOGNAME:-$USER}" PATH=/usr/bin:/bin:/usr/sbin:/sbin \
    /usr/bin/open -a "/Applications/Docker.app"
  n=0
  while [ "$n" -lt 80 ]; do
    if docker info >/dev/null 2>&1; then
      return 0
    fi
    n=$((n + 1))
    sleep 3
  done
  echo "Docker Desktop did not start." >&2
  exit 1
}

start_docker

if ! grep -q '^AIRBYTE_DB_PASSWORD=' "$SECRETS"; then
  umask 077
  printf '\nAIRBYTE_DB_PASSWORD=%s\n' "$(openssl rand -hex 24)" >> "$SECRETS"
  chmod 600 "$SECRETS"
fi

if [ ! -f "$AIRBYTE_ENV" ]; then
  umask 077
  printf 'AIRBYTE_CLIENT_ID=\nAIRBYTE_CLIENT_SECRET=\n' > "$AIRBYTE_ENV"
  chmod 600 "$AIRBYTE_ENV"
fi

mkdir -p "$DATA_ROOT/docker/postgres" "$DATA_ROOT/docker/prometheus" "$DATA_ROOT/docker/loki" "$DATA_ROOT/docker/grafana" "$DATA_ROOT/parquet" "$DATA_ROOT/models"

# Free the ports used by the earlier host processes. Leave Homebrew PostgreSQL on 5432 alone.
# Do not kill Docker Desktop: it owns these ports after the containers start.
sh "$ROOT/scripts/host/down.sh" || true
for port in 8091 8092 8093 11434; do
  pids=$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null || true)
  for pid in $pids; do
    command=$(ps -p "$pid" -o comm= 2>/dev/null || true)
    case "$command" in
      *docker*|*Docker*|*com.docker*|*vpnkit*) continue ;;
    esac
    kill "$pid" 2>/dev/null || true
  done
done

export LXP_ANALYTICS_DATA="$DATA_ROOT"
set -a
# shellcheck disable=SC1090
. "$SECRETS"
set +a

if [ -f "$DATA_ROOT/native-ollama.enabled" ]; then
  export OLLAMA_BASE_URL=http://host.docker.internal:11435
fi

# Docker Desktop cannot read AppleDouble files on the Transcend volume.
BUILD="$DATA_ROOT/build"
rm -rf "$BUILD"
mkdir -p "$BUILD"
rsync -a --exclude '._*' --exclude '.venv' --exclude '.runtime' --exclude '__pycache__' "$ROOT/" "$BUILD/"

cd "$BUILD"
project=$(docker compose --env-file "$SECRETS" config --format json | python3 -c 'import json, sys; print(json.load(sys.stdin)["name"])')
legacy_containers=$(docker ps -q --filter "label=com.docker.compose.project=$project" \
  --filter "label=com.docker.compose.service=ai" --filter "label=com.docker.compose.oneoff=False")
for container in $legacy_containers; do
  echo "Stopping legacy ai service container $container"
  docker stop "$container"
done
docker compose --env-file "$SECRETS" up -d --build postgres valkey ollama analytics intelligent gateway metabase prometheus loki grafana

n=0
while [ "$n" -lt 40 ]; do
  if docker compose --env-file "$SECRETS" exec -T postgres pg_isready -U simzy -d simzy_data >/dev/null 2>&1; then
    break
  fi
  n=$((n + 1))
  sleep 2
done

docker compose --env-file "$SECRETS" exec -T postgres \
  psql -v ON_ERROR_STOP=1 --username simzy --dbname metabase_meta <<'SQL' || true
UPDATE databasechangeloglock
SET locked = false, lockgranted = NULL, lockedby = NULL
WHERE locked = true;
SQL
docker compose --env-file "$SECRETS" restart metabase >/dev/null

docker compose --env-file "$SECRETS" exec -T postgres \
  psql -v ON_ERROR_STOP=1 --username simzy --dbname simzy_data <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'airbyte_writer') THEN
    CREATE ROLE airbyte_writer LOGIN PASSWORD '${AIRBYTE_DB_PASSWORD}';
  ELSE
    ALTER ROLE airbyte_writer LOGIN PASSWORD '${AIRBYTE_DB_PASSWORD}';
  END IF;
END
\$\$;
CREATE SCHEMA IF NOT EXISTS landing;
GRANT CONNECT, CREATE, TEMP ON DATABASE simzy_data TO airbyte_writer;
GRANT USAGE, CREATE ON SCHEMA landing TO airbyte_writer;
GRANT USAGE ON SCHEMA landing TO simzy_app;
ALTER DEFAULT PRIVILEGES FOR ROLE airbyte_writer IN SCHEMA landing GRANT SELECT ON TABLES TO simzy_app;
SQL

if ! docker compose --env-file "$SECRETS" exec -T ollama ollama show qwen2.5:3b >/dev/null 2>&1; then
  docker compose --env-file "$SECRETS" exec -T ollama ollama pull qwen2.5:3b
fi

n=0
while [ "$n" -lt 80 ]; do
  if curl -fsS -m 2 http://127.0.0.1:3000/api/health >/dev/null 2>&1; then
    break
  fi
  n=$((n + 1))
  sleep 3
done

if [ -x "$ROOT/.venv/bin/python" ]; then
  METABASE_DB_HOST=postgres METABASE_DB_PORT=5432 "$ROOT/.venv/bin/python" -m metabase || true
fi

if ! curl -fsS -m 2 http://127.0.0.1:8000 >/dev/null 2>&1; then
  free_kb=$(df -k /System/Volumes/Data | awk 'NR==2{print $4}')
  if [ "$free_kb" -lt 12000000 ]; then
    echo "Airbyte needs about 12 GB free on the Mac disk. Free space, then rerun this script." >&2
    exit 1
  fi
fi

export PATH="$DATA_ROOT/bin:$PATH"
sh "$ROOT/scripts/airbyte/install.sh"

python3 - "$AIRBYTE_ENV" <<'PY'
import subprocess, sys
from pathlib import Path
path = Path(sys.argv[1])
output = subprocess.check_output(["abctl", "local", "credentials"], text=True)
values = {}
for line in output.splitlines():
    if ":" not in line:
        continue
    key, value = line.split(":", 1)
    values[key.strip().lower()] = value.strip()
client_id = values.get("client-id", "")
client_secret = values.get("client-secret", "")
if not client_id or not client_secret:
    raise SystemExit("Airbyte client credentials were not returned")
path.write_text(f"AIRBYTE_CLIENT_ID={client_id}\nAIRBYTE_CLIENT_SECRET={client_secret}\n")
path.chmod(0o600)
PY

docker compose --env-file "$SECRETS" up -d --build worker airflow

echo "PostgreSQL 127.0.0.1:5433"
echo "Analytics http://127.0.0.1:8091"
echo "Intelligent http://127.0.0.1:8092"
echo "Analytics Gateway http://127.0.0.1:8094"
echo "Metabase http://127.0.0.1:3000"
echo "Grafana http://127.0.0.1:3001"
echo "Airflow http://127.0.0.1:8080"
echo "Airbyte http://127.0.0.1:8000"
echo "Set LXP_SQL_CONNECTION, then run: docker compose exec worker python -m airbyte sync"
