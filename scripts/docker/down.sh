#!/bin/sh
set -eu

DATA_ROOT="${LXP_ANALYTICS_DATA:-$HOME/.lxp-analytics}"
BUILD="$DATA_ROOT/build"
if [ -f "$BUILD/docker-compose.yml" ]; then
  cd "$BUILD"
else
  cd "$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)"
fi
docker compose --env-file "$DATA_ROOT/secrets.env" down
echo "Docker services stopped. Airbyte stays installed; stop it with: abctl local uninstall"
