#!/bin/sh
# Starts a local Airflow scheduler for the daily LXP warehouse batch.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
DATA_ROOT="${LXP_ANALYTICS_DATA:-${SIMZY_DATA:-$HOME/.lxp-analytics}}"
AIRFLOW_HOME="$DATA_ROOT/airflow"
VENV="$DATA_ROOT/airflow-venv"
AIRFLOW="$VENV/bin/airflow"
CONSTRAINTS="https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.12.txt"

export AIRFLOW_HOME
export PATH="$VENV/bin:$PATH"
export AIRFLOW__CORE__EXECUTOR=SequentialExecutor
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_FOLDER="$ROOT/airflow/dags"
export AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=False
export AIRFLOW__WEBSERVER__WEB_SERVER_HOST=127.0.0.1
export AIRFLOW__WEBSERVER__WEB_SERVER_PORT=8080
export AIRFLOW__SCHEDULER__ENABLE_HEALTH_CHECK=True
export AIRFLOW__LOGGING__LOGGING_LEVEL=INFO
export AIRFLOW__WEBSERVER__WORKERS=1
# macOS 26 kills gunicorn children that load setproctitle after fork.
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
export NO_PROXY="*"
export no_proxy="*"

mkdir -p "$AIRFLOW_HOME" "$DATA_ROOT/logs" "$DATA_ROOT/run"
chmod 700 "$AIRFLOW_HOME"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required to install Airflow. Install uv, then rerun this script." >&2
  exit 1
fi

if [ ! -x "$AIRFLOW" ]; then
  uv venv --python 3.12 "$VENV"
  uv pip install --python "$VENV/bin/python" "apache-airflow==2.10.5" --constraint "$CONSTRAINTS"
fi
# The native Darwin setproctitle build SIGSEGVs after gunicorn fork on macOS 26.
# Airflow still imports the module, so replace it with a pure-Python stand-in.
uv pip uninstall --python "$VENV/bin/python" setproctitle >/dev/null 2>&1 || true
SITE=$("$VENV/bin/python" -c "import sysconfig; print(sysconfig.get_path('purelib'))")
cat > "$SITE/setproctitle.py" <<'EOF'
"""Pure-Python stand-in used by local Airflow on macOS."""

_TITLE = ""


def setproctitle(title: str) -> None:
    global _TITLE
    _TITLE = str(title)


def getproctitle() -> str:
    return _TITLE
EOF
rm -rf "$SITE"/setproctitle-*.dist-info "$SITE"/_setproctitle*.so

"$AIRFLOW" db migrate

password_file="$AIRFLOW_HOME/admin_password"
if [ ! -s "$password_file" ]; then
  openssl rand -base64 24 > "$password_file"
  chmod 600 "$password_file"
fi

if ! "$AIRFLOW" users list 2>/dev/null | awk '{print $1}' | grep -qx admin; then
  "$AIRFLOW" users create \
    --username admin \
    --firstname Simzy \
    --lastname Data \
    --role Admin \
    --email admin@simzy.local \
    --password "$(cat "$password_file")"
fi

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

if [ ! -f "$DATA_ROOT/run/airflow-scheduler.pid" ] || ! kill -0 "$(cat "$DATA_ROOT/run/airflow-scheduler.pid")" 2>/dev/null; then
  daemonize "$DATA_ROOT/run/airflow-scheduler.pid" "$DATA_ROOT/logs/airflow-scheduler.log" \
    "$AIRFLOW" scheduler
fi

if [ ! -f "$DATA_ROOT/run/airflow-webserver.pid" ] || ! kill -0 "$(cat "$DATA_ROOT/run/airflow-webserver.pid")" 2>/dev/null; then
  daemonize "$DATA_ROOT/run/airflow-webserver.pid" "$DATA_ROOT/logs/airflow-webserver.log" \
    "$AIRFLOW" webserver --workers 1
fi

n=0
while [ "$n" -lt 60 ]; do
  if curl -fsS -m 2 http://127.0.0.1:8080/health >/dev/null 2>&1; then
    echo "Airflow http://127.0.0.1:8080"
    echo "Daily batch DAG: lxp_warehouse_batch at 02:00 Europe/Paris"
    echo "Admin password file: $password_file"
    exit 0
  fi
  n=$((n + 1))
  sleep 2
done

echo "Airflow did not become ready. See $DATA_ROOT/logs/airflow-webserver.log" >&2
exit 1
