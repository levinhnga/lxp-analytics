#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
DATA_ROOT="${LXP_ANALYTICS_DATA:-${SIMZY_DATA:-$HOME/.lxp-analytics}}"
PG_BIN="${PG_BIN:-/opt/homebrew/opt/postgresql@16/bin}"

stop_pid() {
  file=$1
  if [ -f "$file" ]; then
    pid=$(cat "$file")
    if kill -0 "$pid" 2>/dev/null; then
      kill -TERM -"$pid" 2>/dev/null || kill "$pid" || true
    fi
    rm -f "$file"
  fi
}

stop_pid "$DATA_ROOT/run/airflow-webserver.pid"
stop_pid "$DATA_ROOT/run/airflow-scheduler.pid"
stop_pid "$DATA_ROOT/run/metabase.pid"
stop_pid "$DATA_ROOT/run/grafana.pid"
stop_pid "$DATA_ROOT/run/promtail.pid"
stop_pid "$DATA_ROOT/run/loki.pid"
stop_pid "$DATA_ROOT/run/prometheus.pid"
stop_pid "$DATA_ROOT/run/valkey.pid"

if [ -f "$DATA_ROOT/postgres/PG_VERSION" ]; then
  "$PG_BIN/pg_ctl" -D "$DATA_ROOT/postgres" stop -m fast || true
fi

echo "Local services stopped."
