#!/bin/sh
# Downloads and builds the local programs. No Docker and no cloud account.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
RUNTIME="${SIMZY_RUNTIME:-$ROOT/.runtime}"
DOWNLOADS="$RUNTIME/downloads"
SRC="$RUNTIME/src"
BIN="$RUNTIME/bin"
PG_CONFIG="${PG_CONFIG:-/opt/homebrew/opt/postgresql@16/bin/pg_config}"
SDKROOT="${SDKROOT:-$(xcrun --show-sdk-path)}"

mkdir -p "$DOWNLOADS" "$SRC" "$BIN" "$RUNTIME/logs" "$RUNTIME/run"

fetch() {
  url=$1
  dest=$2
  if [ -f "$dest" ]; then
    return 0
  fi
  echo "Downloading $(basename "$dest")"
  curl -fL --retry 3 -o "$dest.partial" "$url"
  mv "$dest.partial" "$dest"
}

if [ ! -x "$PG_CONFIG" ]; then
  echo "PostgreSQL 16 is required at $PG_CONFIG" >&2
  exit 1
fi

sharedir=$("$PG_CONFIG" --sharedir)
if [ ! -f "$sharedir/extension/vector.control" ]; then
  fetch "https://github.com/pgvector/pgvector/archive/refs/tags/v0.8.0.tar.gz" "$DOWNLOADS/pgvector-0.8.0.tar.gz"
  rm -rf "$SRC/pgvector-0.8.0"
  tar -xzf "$DOWNLOADS/pgvector-0.8.0.tar.gz" -C "$SRC"
  make -C "$SRC/pgvector-0.8.0" PG_CONFIG="$PG_CONFIG" PG_SYSROOT="$SDKROOT"
  make -C "$SRC/pgvector-0.8.0" install PG_CONFIG="$PG_CONFIG" PG_SYSROOT="$SDKROOT"
fi

if [ ! -x "$BIN/valkey-server" ]; then
  fetch "https://github.com/valkey-io/valkey/archive/refs/tags/8.0.2.tar.gz" "$DOWNLOADS/valkey-8.0.2.tar.gz"
  rm -rf "$SRC/valkey-8.0.2"
  tar -xzf "$DOWNLOADS/valkey-8.0.2.tar.gz" -C "$SRC"
  make -C "$SRC/valkey-8.0.2" -j4 BUILD_TLS=no
  cp "$SRC/valkey-8.0.2/src/valkey-server" "$BIN/valkey-server"
  cp "$SRC/valkey-8.0.2/src/valkey-cli" "$BIN/valkey-cli"
fi

if [ ! -x "$BIN/prometheus" ]; then
  fetch "https://github.com/prometheus/prometheus/releases/download/v2.55.1/prometheus-2.55.1.darwin-arm64.tar.gz" "$DOWNLOADS/prometheus-2.55.1.darwin-arm64.tar.gz"
  rm -rf "$SRC/prometheus-2.55.1.darwin-arm64"
  tar -xzf "$DOWNLOADS/prometheus-2.55.1.darwin-arm64.tar.gz" -C "$SRC"
  cp "$SRC/prometheus-2.55.1.darwin-arm64/prometheus" "$BIN/prometheus"
fi

if [ ! -x "$RUNTIME/grafana/bin/grafana" ] && [ ! -x "$RUNTIME/grafana/bin/grafana-server" ]; then
  fetch "https://dl.grafana.com/oss/release/grafana-11.4.0.darwin-arm64.tar.gz" "$DOWNLOADS/grafana-11.4.0.darwin-arm64.tar.gz"
  rm -rf "$RUNTIME/grafana"
  mkdir -p "$RUNTIME/grafana-unpack"
  tar -xzf "$DOWNLOADS/grafana-11.4.0.darwin-arm64.tar.gz" -C "$RUNTIME/grafana-unpack"
  unpacked=$(find "$RUNTIME/grafana-unpack" -mindepth 1 -maxdepth 1 -type d | head -1)
  mv "$unpacked" "$RUNTIME/grafana"
  rm -rf "$RUNTIME/grafana-unpack"
fi

if [ ! -x "$RUNTIME/jre/bin/java" ]; then
  fetch "https://api.adoptium.net/v3/binary/latest/21/ga/mac/aarch64/jre/hotspot/normal/eclipse" "$DOWNLOADS/temurin-21-jre-mac-aarch64.tar.gz"
  rm -rf "$RUNTIME/jre-unpack" "$RUNTIME/jre"
  mkdir -p "$RUNTIME/jre-unpack"
  tar -xzf "$DOWNLOADS/temurin-21-jre-mac-aarch64.tar.gz" -C "$RUNTIME/jre-unpack"
  java_bin=$(find "$RUNTIME/jre-unpack" -type f -name java | head -1)
  jre_home=$(dirname "$(dirname "$java_bin")")
  mv "$jre_home" "$RUNTIME/jre"
  rm -rf "$RUNTIME/jre-unpack"
fi

fetch "https://downloads.metabase.com/v0.53.6/metabase.jar" "$RUNTIME/metabase.jar"

echo "Local programs are in $RUNTIME"
