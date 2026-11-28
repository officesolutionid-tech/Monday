#!/usr/bin/env bash
# Peluncur aplikasi PC Monday.
#   ./scripts/jalankan-pc.sh                       → nyalakan server lokal + browser
#   MONDAY_URL=https://monday.example.com ./scripts/jalankan-pc.sh
#                                                  → buka antarmuka dari server Oracle
set -euo pipefail
cd "$(dirname "$0")/.."

URL="${MONDAY_URL:-}"
if [[ -z ${URL} && $# -gt 0 && ($1 == http://* || $1 == https://* || $1 == *.*) ]]; then
	URL="$1"
	shift
fi
if [[ -n ${URL} ]]; then
	URL="${URL%/}"
	if [[ ${URL} != http://* && ${URL} != https://* ]]; then
		URL="https://${URL}"
	fi
	PROFIL="${HOME}/.config/monday-pc"
	mkdir -p "${PROFIL}"

	buka() {
		if command -v chromium >/dev/null 2>&1; then
			chromium --app="${URL}" --user-data-dir="${PROFIL}" >/dev/null 2>&1 &
		elif command -v chromium-browser >/dev/null 2>&1; then
			chromium-browser --app="${URL}" --user-data-dir="${PROFIL}" >/dev/null 2>&1 &
		elif command -v google-chrome >/dev/null 2>&1; then
			google-chrome --app="${URL}" --user-data-dir="${PROFIL}" >/dev/null 2>&1 &
		elif command -v firefox >/dev/null 2>&1; then
			firefox --new-window "${URL}" >/dev/null 2>&1 &
		elif command -v xdg-open >/dev/null 2>&1; then
			xdg-open "${URL}" >/dev/null 2>&1 &
		elif command -v open >/dev/null 2>&1; then
			open "${URL}" >/dev/null 2>&1 &
		else
			echo "⚠️ Browser tidak ditemukan. Buka manual: ${URL}"
			return 0
		fi
	}

	echo "🌐 Membuka Monday dari server ${URL}"
	buka
	echo "✅ Jendela aplikasi dibuka. Masukkan token master lewat menu 📱 bila diminta."
	exit 0
fi

exec ./scripts/jalankan-laptop.sh "$@"
