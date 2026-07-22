#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$ROOT_DIR/.state"
exec >>"$ROOT_DIR/.state/autostart.log" 2>&1

printf '\n[%s] Automatic startup requested\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
for _ in {1..60}; do
  [[ -d /Volumes/Expansion ]] && break
  sleep 5
done

cd "$ROOT_DIR"
./bin/stack start
