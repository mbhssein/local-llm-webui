#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"
./bin/stack open
printf '\nYou can close this window. Press Return to exit.\n'
read -r
