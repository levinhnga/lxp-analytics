#!/bin/sh
set -eu
SECRETS="${HOME}/.simzy-data/secrets.env"
if [ ! -f "$SECRETS" ]; then
  echo "Run scripts/bootstrap_host.sh first." >&2
  exit 1
fi
set -a
# shellcheck disable=SC1090
. "$SECRETS"
set +a
cd "$(dirname "$0")/.."
docker compose up -d
