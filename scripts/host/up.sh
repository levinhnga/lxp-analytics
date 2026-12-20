#!/bin/sh
# Starts PostgreSQL, Valkey, Prometheus, Grafana, and Metabase on this machine.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
DATA_ROOT="${LXP_ANALYTICS_DATA:-${SIMZY_DATA:-$HOME/.lxp-analytics}}"
SECRETS="${DATA_ROOT}/secrets.env"
RUNTIME="${SIMZY_RUNTIME:-$ROOT/.runtime}"
PG_BIN="${PG_BIN:-/opt/homebrew/opt/postgresql@16/bin}"
PGDATA="$DATA_ROOT/postgres"
PGSOCKET="$DATA_ROOT/run"
PGPORT=5433

if [ ! -f "$SECRETS" ]; then
  echo "Run scripts/host/bootstrap_host.sh first." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
. "$SECRETS"
set +a

sh "$ROOT/scripts/host/install_local.sh"

mkdir -p "$DATA_ROOT/logs" "$DATA_ROOT/run" "$DATA_ROOT/valkey" "$DATA_ROOT/prometheus" "$DATA_ROOT/grafana-data" "$DATA_ROOT/loki" "$DATA_ROOT/promtail"

daemonize() {
  pidfile=$1
  logfile=$2
  shift 2
  /usr/bin/python3 -c '
import os, sys
pidfile, logfile = sys.argv[1], sys.argv[2]
cmd = sys.argv[3:]
child = os.fork()
if child > 0:
    os.waitpid(child, 0)
    raise SystemExit(0)
os.setsid()
child = os.fork()
if child > 0:
    with open(pidfile, "w") as handle:
        handle.write(str(child) + "\n")
    os._exit(0)
devnull = os.open("/dev/null", os.O_RDONLY)
logfd = os.open(logfile, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
os.dup2(devnull, 0)
os.dup2(logfd, 1)
os.dup2(logfd, 2)
os.execvp(cmd[0], cmd)
' "$pidfile" "$logfile" "$@"
}

wait_http() {
  url=$1
  tries=$2
  pidfile=${3:-}
  n=0
  while [ "$n" -lt "$tries" ]; do
    if curl -fsS -m 2 "$url" >/dev/null 2>&1; then
      return 0
    fi
    if [ -n "$pidfile" ] && [ -f "$pidfile" ] && ! kill -0 "$(cat "$pidfile")" 2>/dev/null; then
      echo "$url process exited. See the log under $DATA_ROOT/logs." >&2
      return 1
    fi
    n=$((n + 1))
    sleep 1
  done
  echo "Timed out waiting for $url" >&2
  return 1
}

APFS_IMAGE="$RUNTIME/simzy-apfs.dmg"
APFS_MOUNT="/Volumes/SimzyAnalytics"
if [ ! -f "$APFS_IMAGE" ]; then
  hdiutil create -size 2g -fs APFS -volname SimzyAnalytics "$APFS_IMAGE" >/dev/null
fi
if [ ! -d "$APFS_MOUNT/." ]; then
  hdiutil attach -nobrowse "$APFS_IMAGE" >/dev/null
fi
mkdir -p "$APFS_MOUNT/metabase-plugins" "$APFS_MOUNT/tmp" "$APFS_MOUNT/grafana-plugins" "$APFS_MOUNT/grafana-dashboards"
cp "$ROOT/observability/grafana/dashboards/platform.json" "$APFS_MOUNT/grafana-dashboards/platform.json"

if [ ! -f "$PGDATA/PG_VERSION" ]; then
  "$PG_BIN/initdb" -D "$PGDATA" --username=simzy --auth-local=trust --auth-host=scram-sha-256 --encoding=UTF8 --no-instructions
  {
    echo "listen_addresses = '127.0.0.1'"
    echo "port = $PGPORT"
    echo "unix_socket_directories = '$PGSOCKET'"
  } >> "$PGDATA/postgresql.conf"
fi

if ! "$PG_BIN/pg_ctl" -D "$PGDATA" status >/dev/null 2>&1; then
  "$PG_BIN/pg_ctl" -D "$PGDATA" -l "$DATA_ROOT/logs/postgres.log" -o "-p $PGPORT -k $PGSOCKET -c listen_addresses=127.0.0.1" start
fi

"$PG_BIN/psql" -h "$PGSOCKET" -p "$PGPORT" -U simzy -d postgres -v ON_ERROR_STOP=1 \
  -c "ALTER USER simzy PASSWORD '$POSTGRES_PASSWORD'" >/dev/null

db_exists=$("$PG_BIN/psql" -h "$PGSOCKET" -p "$PGPORT" -U simzy -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'simzy_data'")
if [ "$db_exists" != "1" ]; then
  "$PG_BIN/createdb" -h "$PGSOCKET" -p "$PGPORT" -U simzy simzy_data
fi

if [ ! -f "$PGDATA/.simzy-initialized" ]; then
  PGHOST="$PGSOCKET" PGPORT="$PGPORT" POSTGRES_USER=simzy POSTGRES_DB=simzy_data \
    ANALYTICS_DB_PASSWORD="$ANALYTICS_DB_PASSWORD" \
    METABASE_APP_PASSWORD="$METABASE_APP_PASSWORD" \
    METABASE_READER_PASSWORD="$METABASE_READER_PASSWORD" \
    sh "$ROOT/scripts/sql/00-init.sh"
  touch "$PGDATA/.simzy-initialized"
fi

if [ ! -f "$DATA_ROOT/run/valkey.pid" ] || ! kill -0 "$(cat "$DATA_ROOT/run/valkey.pid")" 2>/dev/null; then
  "$RUNTIME/bin/valkey-server" \
    --bind 127.0.0.1 \
    --port 6379 \
    --save "" \
    --appendonly no \
    --dir "$DATA_ROOT/valkey" \
    --daemonize yes \
    --pidfile "$DATA_ROOT/run/valkey.pid" \
    --logfile "$DATA_ROOT/logs/valkey.log"
fi

if [ ! -f "$DATA_ROOT/run/prometheus.pid" ] || ! kill -0 "$(cat "$DATA_ROOT/run/prometheus.pid")" 2>/dev/null; then
  daemonize "$DATA_ROOT/run/prometheus.pid" "$DATA_ROOT/logs/prometheus.log" \
    "$RUNTIME/bin/prometheus" \
    --config.file="$ROOT/observability/prometheus.yml" \
    --storage.tsdb.path="$DATA_ROOT/prometheus" \
    --web.listen-address=127.0.0.1:9090
fi

cat > "$DATA_ROOT/loki/loki.yml" <<EOF
auth_enabled: false
server:
  http_listen_address: 127.0.0.1
  http_listen_port: 3100
  grpc_listen_address: 127.0.0.1
  grpc_listen_port: 9096
common:
  instance_addr: 127.0.0.1
  path_prefix: $DATA_ROOT/loki
  storage:
    filesystem:
      chunks_directory: $DATA_ROOT/loki/chunks
      rules_directory: $DATA_ROOT/loki/rules
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory
schema_config:
  configs:
    - from: 2024-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h
EOF

cat > "$DATA_ROOT/promtail/promtail.yml" <<EOF
server:
  http_listen_address: 127.0.0.1
  http_listen_port: 9080
  grpc_listen_port: 0
positions:
  filename: $DATA_ROOT/promtail/positions.yaml
clients:
  - url: http://127.0.0.1:3100/loki/api/v1/push
scrape_configs:
  - job_name: analytics
    static_configs:
      - targets: [localhost]
        labels:
          job: analytics
          __path__: $DATA_ROOT/logs/analytics.log
  - job_name: intelligent
    static_configs:
      - targets: [localhost]
        labels:
          job: intelligent
          __path__: $DATA_ROOT/logs/intelligent.log
      - targets: [localhost]
        labels:
          job: intelligent
          __path__: $DATA_ROOT/logs/ai.log
  - job_name: worker
    static_configs:
      - targets: [localhost]
        labels:
          job: worker
          __path__: $DATA_ROOT/logs/worker.log
  - job_name: airflow
    static_configs:
      - targets: [localhost]
        labels:
          job: airflow
          __path__: $DATA_ROOT/logs/airflow-*.log
  - job_name: host
    static_configs:
      - targets: [localhost]
        labels:
          job: host
          __path__: $DATA_ROOT/logs/{postgres,valkey,prometheus,grafana,metabase,loki,promtail}.log
EOF

if [ ! -f "$DATA_ROOT/run/loki.pid" ] || ! kill -0 "$(cat "$DATA_ROOT/run/loki.pid")" 2>/dev/null; then
  daemonize "$DATA_ROOT/run/loki.pid" "$DATA_ROOT/logs/loki.log" \
    "$RUNTIME/bin/loki" -config.file="$DATA_ROOT/loki/loki.yml"
fi

if [ ! -f "$DATA_ROOT/run/promtail.pid" ] || ! kill -0 "$(cat "$DATA_ROOT/run/promtail.pid")" 2>/dev/null; then
  daemonize "$DATA_ROOT/run/promtail.pid" "$DATA_ROOT/logs/promtail.log" \
    "$RUNTIME/bin/promtail" -config.file="$DATA_ROOT/promtail/promtail.yml"
fi

PROVISION="$DATA_ROOT/grafana-provisioning"
mkdir -p "$PROVISION/datasources" "$PROVISION/dashboards" "$DATA_ROOT/grafana-data" "$DATA_ROOT/grafana-logs"
cat > "$PROVISION/datasources/prometheus.yml" <<EOF
apiVersion: 1
datasources:
  - name: Prometheus
    uid: prometheus
    type: prometheus
    access: proxy
    url: http://127.0.0.1:9090
    isDefault: true
    editable: false
  - name: Loki
    uid: loki
    type: loki
    access: proxy
    url: http://127.0.0.1:3100
    editable: false
EOF
cat > "$PROVISION/dashboards/dashboards.yml" <<EOF
apiVersion: 1
providers:
  - name: Simzy
    type: file
    disableDeletion: true
    options:
      path: $APFS_MOUNT/grafana-dashboards
EOF

if [ ! -f "$DATA_ROOT/run/grafana.pid" ] || ! kill -0 "$(cat "$DATA_ROOT/run/grafana.pid")" 2>/dev/null; then
  grafana_bin="$RUNTIME/grafana/bin/grafana"
  if [ ! -x "$grafana_bin" ]; then
    grafana_bin="$RUNTIME/grafana/bin/grafana-server"
  fi
  export GF_PATHS_DATA="$DATA_ROOT/grafana-data"
  export GF_PATHS_LOGS="$DATA_ROOT/grafana-logs"
  export GF_PATHS_PLUGINS="$APFS_MOUNT/grafana-plugins"
  export GF_PATHS_PROVISIONING="$PROVISION"
  export GF_PLUGINS_PREINSTALL_DISABLED=true
  export GF_SERVER_HTTP_ADDR=127.0.0.1
  export GF_SERVER_HTTP_PORT=3001
  export GF_SECURITY_ADMIN_USER=admin
  export GF_SECURITY_ADMIN_PASSWORD="$GRAFANA_ADMIN_PASSWORD"
  export GF_USERS_ALLOW_SIGN_UP=false
  export GF_AUTH_ANONYMOUS_ENABLED=false
  export GF_ANALYTICS_REPORTING_ENABLED=false
  export GF_ANALYTICS_CHECK_FOR_UPDATES=false
  daemonize "$DATA_ROOT/run/grafana.pid" "$DATA_ROOT/logs/grafana.log" \
    "$grafana_bin" server --homepath "$RUNTIME/grafana"
fi

if [ ! -f "$DATA_ROOT/run/metabase.pid" ] || ! kill -0 "$(cat "$DATA_ROOT/run/metabase.pid")" 2>/dev/null; then
  export MB_DB_TYPE=postgres
  export MB_DB_HOST=127.0.0.1
  export MB_DB_PORT=5433
  export MB_DB_DBNAME=metabase_meta
  export MB_DB_USER=metabase_app
  export MB_DB_PASS="$METABASE_APP_PASSWORD"
  export MB_JETTY_HOST=127.0.0.1
  export MB_JETTY_PORT=3000
  export MB_SITE_NAME=Simzy
  export MB_ANONYMOUS_TRACKING_ENABLED=false
  export MB_CHECK_FOR_UPDATES=false
  export MB_PLUGINS_DIR="$APFS_MOUNT/metabase-plugins"
  export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$APFS_MOUNT/tmp"
  daemonize "$DATA_ROOT/run/metabase.pid" "$DATA_ROOT/logs/metabase.log" \
    "$RUNTIME/jre/bin/java" -jar "$RUNTIME/metabase.jar"
fi

wait_http "http://127.0.0.1:9090/-/ready" 20 "$DATA_ROOT/run/prometheus.pid"
wait_http "http://127.0.0.1:3100/ready" 30 "$DATA_ROOT/run/loki.pid"
wait_http "http://127.0.0.1:3001/api/health" 40 "$DATA_ROOT/run/grafana.pid"
wait_http "http://127.0.0.1:3000/api/health" 240 "$DATA_ROOT/run/metabase.pid"

echo "PostgreSQL 127.0.0.1:5433"
echo "Valkey 127.0.0.1:6379"
echo "Prometheus http://127.0.0.1:9090"
echo "Grafana http://127.0.0.1:3001"
echo "Loki logs http://127.0.0.1:3100"
echo "Metabase http://127.0.0.1:3000"
echo "Stop them with: bash scripts/host/down.sh"
