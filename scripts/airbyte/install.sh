#!/bin/sh
# Installs local Airbyte with abctl. Airbyte runs in Docker. No cloud account.
set -eu

DATA_ROOT="${LXP_ANALYTICS_DATA:-$HOME/.lxp-analytics}"
BIN="$DATA_ROOT/bin"
mkdir -p "$BIN"
export PATH="$BIN:$PATH"

if ! docker info >/dev/null 2>&1; then
  echo "Docker is required to install Airbyte." >&2
  exit 1
fi

if ! command -v abctl >/dev/null 2>&1; then
  os=$(uname | tr '[:upper:]' '[:lower:]')
  arch=$(uname -m)
  case "$arch" in
    arm64|aarch64) arch=arm64 ;;
    *) arch=amd64 ;;
  esac
  tag=$(curl -fsSL https://api.github.com/repos/airbytehq/abctl/releases/latest | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])')
  archive="abctl-${tag}-${os}-${arch}.tar.gz"
  url="https://github.com/airbytehq/abctl/releases/download/${tag}/${archive}"
  tmp=$(mktemp -d)
  curl -fL --retry 3 -o "$tmp/$archive" "$url"
  tar -xzf "$tmp/$archive" -C "$tmp"
  binary=$(find "$tmp" -type f -name abctl | head -n 1)
  cp "$binary" "$BIN/abctl"
  chmod 755 "$BIN/abctl"
  rm -rf "$tmp"
fi

abctl local install --low-resource-mode --port 8000

if docker ps --format '{{.Names}}' | grep -qx airbyte-abctl-control-plane; then
  empty_jars=$(docker exec airbyte-abctl-control-plane sh -c 'find /var/lib/containerd/io.containerd.snapshotter.v1.overlayfs/snapshots -path "*/fs/app/airbyte-app/lib/*.jar" -size 0 | wc -l')
  if [ "${empty_jars:-0}" -gt 0 ]; then
    echo "Airbyte images inside Docker are incomplete. Free disk space, then rerun this script." >&2
    exit 1
  fi
fi

n=0
while [ "$n" -lt 90 ]; do
  if curl -fsS -m 2 http://127.0.0.1:8000 >/dev/null 2>&1; then
    echo "Airbyte http://127.0.0.1:8000"
    exit 0
  fi
  n=$((n + 1))
  sleep 5
done

echo "Airbyte did not become ready on port 8000." >&2
exit 1
