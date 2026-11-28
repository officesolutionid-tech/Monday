#!/usr/bin/env bash
# Peluncur cepat: ./scripts/jalankan.sh [argumen...]
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 assistant.py "$@"
