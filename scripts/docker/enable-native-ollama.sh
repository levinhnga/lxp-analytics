#!/bin/sh
set -eu

if [ "$(uname -s)" != "Darwin" ]; then
  echo "Native Ollama acceleration is available only on macOS." >&2
  exit 1
fi

OLLAMA=$(command -v ollama) || {
  echo "Install Ollama for macOS first." >&2
  exit 1
}
DATA_ROOT="${LXP_ANALYTICS_DATA:-$HOME/.lxp-analytics}"
AGENT="$HOME/Library/LaunchAgents/io.simzy.analytics.ollama-metal.plist"
LABEL="gui/$(id -u)/io.simzy.analytics.ollama-metal"

if [ -e "$AGENT" ] || [ -e "$DATA_ROOT/native-ollama.enabled" ]; then
  echo "Native Ollama configuration already exists; inspect it before continuing." >&2
  exit 1
fi
if launchctl print "$LABEL" >/dev/null 2>&1; then
  echo "The native Ollama launch agent is already loaded." >&2
  exit 1
fi
if nc -z -w 1 127.0.0.1 11435; then
  echo "Port 11435 is already in use." >&2
  exit 1
fi

mkdir -p "$(dirname "$AGENT")" "$DATA_ROOT/logs"
python3 - "$AGENT" "$OLLAMA" "$HOME" "$DATA_ROOT" <<'PY'
import plistlib
import sys

path, ollama, home, data_root = sys.argv[1:]
agent = {
    "Label": "io.simzy.analytics.ollama-metal",
    "ProgramArguments": [ollama, "serve"],
    "EnvironmentVariables": {"HOME": home, "OLLAMA_HOST": "127.0.0.1:11435"},
    "RunAtLoad": True,
    "KeepAlive": True,
    "StandardOutPath": f"{data_root}/logs/ollama-metal.log",
    "StandardErrorPath": f"{data_root}/logs/ollama-metal.log",
}
with open(path, "xb") as file:
    plistlib.dump(agent, file)
PY

started=0
cleanup() {
  if [ "$started" -eq 1 ]; then
    launchctl bootout "$LABEL" >/dev/null 2>&1 || true
  fi
  rm -f "$AGENT"
}
trap cleanup 0
launchctl bootstrap "gui/$(id -u)" "$AGENT"
started=1

n=0
until curl -fs -m 2 http://127.0.0.1:11435/api/tags > /dev/null; do
  n=$((n + 1))
  if [ "$n" -ge 30 ]; then
    echo "Native Ollama did not start; see $DATA_ROOT/logs/ollama-metal.log." >&2
    exit 1
  fi
  sleep 1
done

curl -fsS -m 5 http://127.0.0.1:11435/api/tags | python3 -c '
import json, sys
if not any(model["name"] == "qwen2.5:3b" for model in json.load(sys.stdin).get("models", [])):
    raise SystemExit("Install the qwen2.5:3b model in native Ollama first.")
'
umask 077
: > "$DATA_ROOT/native-ollama.enabled"
trap - 0
echo "Native Ollama is enabled. Recreate the Intelligent service to apply the change."
