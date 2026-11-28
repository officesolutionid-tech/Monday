#!/usr/bin/env bash
# Peluncur antarmuka laptop (Linux/macOS). Bisa langsung diklik lewat scripts/Monday.desktop.
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"
if ! command -v "${PYTHON}" >/dev/null 2>&1; then
	echo "⚠️ Python 3 belum terpasang. Pasang dulu: https://www.python.org/downloads/"
	exit 1
fi

HOST="${MONDAY_HOST:-127.0.0.1}"
PORT="${MONDAY_PORT:-8765}"
# 0.0.0.0 adalah alamat bind, bukan alamat yang bisa dibuka browser.
URL_HOST="${HOST}"
[[ ${URL_HOST} == "0.0.0.0" ]] && URL_HOST="127.0.0.1"
URL="http://${URL_HOST}:${PORT}"

echo "🌐 Menyalakan Monday ${URL}"
"${PYTHON}" antarmuka/server.py --host "${HOST}" --port "${PORT}" "$@" &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT

# Probe memakai Python stdlib (tidak bergantung pada curl).
for _ in $(seq 1 30); do
	if "${PYTHON}" -c 'import sys,urllib.request; urllib.request.urlopen(sys.argv[1], timeout=1).close()' "${URL}/api/status" >/dev/null 2>&1; then break; fi
	sleep 0.2
done

if command -v xdg-open >/dev/null 2>&1; then
	xdg-open "${URL}" >/dev/null 2>&1 || true
elif command -v open >/dev/null 2>&1; then
	open "${URL}" >/dev/null 2>&1 || true
fi

echo "✅ Buka ${URL} di browser. Tekan Ctrl+C untuk berhenti."
wait "${SERVER_PID}"
