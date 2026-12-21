#!/bin/sh
# Installs the Python dependencies for lxp-analytics with uv.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required to install Python dependencies." >&2
  exit 1
fi

cd "$ROOT"
uv sync --extra dev --extra warehouse
echo "Python environment: $ROOT/.venv"
