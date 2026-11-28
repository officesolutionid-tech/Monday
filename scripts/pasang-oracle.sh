#!/usr/bin/env bash
# Pasang Monday di VM Oracle Cloud Always Free (Ubuntu/Debian atau Oracle Linux).
# Pemakaian: sudo bash scripts/pasang-oracle.sh [domain] [email-untuk-letsencrypt]
set -euo pipefail

SUMBER="$(cd "$(dirname "$0")/.." && pwd)"
DOMAIN="${1:-}"
EMAIL="${2:-}"

if [[ ${EUID} -ne 0 ]]; then
	echo "⚠️ Jalankan sebagai root: sudo bash scripts/pasang-oracle.sh [domain] [email]"
	exit 1
fi

PYTHON="$(command -v python3 || true)"
if [[ -z ${PYTHON} ]]; then
	echo "⚠️ Python 3 belum tersedia."
	exit 1
fi

echo "1/7 Memasang paket sistem…"
if command -v apt-get >/dev/null 2>&1; then
	export DEBIAN_FRONTEND=noninteractive
	apt-get update -qq
	apt-get install -y -qq python3 nginx openssl curl >/dev/null
	if [[ -n ${DOMAIN} && -n ${EMAIL} ]]; then
		apt-get install -y -qq certbot python3-certbot-nginx >/dev/null || true
	fi
elif command -v dnf >/dev/null 2>&1; then
	dnf install -y python3 nginx openssl curl >/dev/null
	if [[ -n ${DOMAIN} && -n ${EMAIL} ]]; then
		dnf install -y epel-release >/dev/null || true
		dnf install -y certbot python3-certbot-nginx >/dev/null || true
	fi
else
	echo "⚠️ Distribusi belum didukung (butuh apt-get atau dnf)."
	exit 1
fi

echo "2/7 Menyiapkan pengguna dan direktori…"
if ! getent passwd monday >/dev/null 2>&1; then
	useradd --system --create-home --home-dir /home/monday --shell /usr/sbin/nologin monday
fi
mkdir -p /opt/monday /etc/monday /home/monday/.ai_assisten
chown -R monday:monday /opt/monday /home/monday/.ai_assisten

echo "3/7 Menyalin sumber aplikasi…"
tar --exclude=.git --exclude=android/build --exclude=android/sdk \
	--exclude='__pycache__' --exclude='*.pyc' -cf - -C "${SUMBER}" . |
	tar -xf - -C /opt/monday
chown -R monday:monday /opt/monday

echo "4/7 Membuat token utama dan environment…"
TOKEN="$(
	"${PYTHON}" - <<'PY'
import secrets
print(secrets.token_urlsafe(32))
PY
)"
if [[ -f /etc/monday/monday.env ]]; then
	TOKEN_SELAMA="$(grep -E '^MONDAY_TOKEN=' /etc/monday/monday.env | head -1 | cut -d= -f2- || true)"
	[[ -n ${TOKEN_SELAMA} ]] && TOKEN="${TOKEN_SELAMA}"
fi

IP_PUBLIC="$(
	curl -fsS --max-time 3 -H 'Authorization: Bearer Oracle' \
		http://169.254.169.254/opc/v1/vnics/ 2>/dev/null |
		"${PYTHON}" -c '
import json
import sys
try:
    data = json.load(sys.stdin)
    print(next((v.get("publicIp", "") for v in data if v.get("publicIp")), ""))
except Exception:
    print("")
' || true
)"
NAMA_HOST="${DOMAIN:-${IP_PUBLIC:-$(hostname)}}"
cat >/etc/monday/monday.env <<EOF
MONDAY_TOKEN=${TOKEN}
MONDAY_HOST_DIZINKAN=${NAMA_HOST},localhost,127.0.0.1
MONDAY_TRUST_PROXY=1
PYTHONUNBUFFERED=1
EOF
chmod 600 /etc/monday/monday.env
chown root:monday /etc/monday/monday.env

echo "5/7 Memasang layanan systemd…"
sed "s|__PYTHON__|${PYTHON}|g" "${SUMBER}/deploy/oracle/monday.service" \
	>/etc/systemd/system/monday.service
systemctl daemon-reload
systemctl enable --now monday

echo "6/7 Menyiapkan nginx…"
SERVER_NAME="${DOMAIN:-_}"
if [[ -d /etc/nginx/sites-available ]]; then
	KONFIG=/etc/nginx/sites-available/monday.conf
	sed "s|__SERVER_NAME__|${SERVER_NAME}|g" \
		"${SUMBER}/deploy/oracle/nginx-monday.conf" >"${KONFIG}"
	ln -sf "${KONFIG}" /etc/nginx/sites-enabled/monday.conf
	rm -f /etc/nginx/sites-enabled/default
else
	KONFIG=/etc/nginx/conf.d/monday.conf
	sed "s|__SERVER_NAME__|${SERVER_NAME}|g" \
		"${SUMBER}/deploy/oracle/nginx-monday.conf" >"${KONFIG}"
fi

if [[ -z ${DOMAIN} ]] && ! grep -q 'listen 443' "${KONFIG}"; then
	mkdir -p /etc/ssl/monday
	openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
		-keyout /etc/ssl/monday/key.pem \
		-out /etc/ssl/monday/cert.pem \
		-subj "/CN=monday.local" >/dev/null 2>&1
	cat >>"${KONFIG}" <<'EOF'

# HTTPS sementara dengan sertifikat self-signed. Ganti dengan certbot bila
# sudah punya domain; browser akan memperingatkan sampai sertifikat diganti.
server {
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;
    server_name _;
    ssl_certificate /etc/ssl/monday/cert.pem;
    ssl_certificate_key /etc/ssl/monday/key.pem;
    client_max_body_size 10m;
    location / {
        proxy_pass http://127.0.0.1:8765;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
    }
}
EOF
fi

nginx -t
systemctl enable --now nginx
systemctl restart nginx

if [[ -n ${DOMAIN} && -n ${EMAIL} ]]; then
	if command -v certbot >/dev/null 2>&1; then
		echo "7/7 Meminta sertifikat Let's Encrypt…"
		certbot --nginx -d "${DOMAIN}" --non-interactive --agree-tos \
			-m "${EMAIL}" --redirect ||
			echo "⚠️ Certbot gagal. Cek DNS A record, lalu jalankan ulang certbot --nginx -d ${DOMAIN}"
	else
		echo "7/7 ⚠️ certbot tidak tersedia; HTTPS belum aktif."
	fi
else
	echo "7/7 Melewati Let's Encrypt (domain/email tidak diberikan)."
fi

if command -v ufw >/dev/null 2>&1; then
	ufw allow 80/tcp >/dev/null 2>&1 || true
	ufw allow 443/tcp >/dev/null 2>&1 || true
elif command -v firewall-cmd >/dev/null 2>&1 && systemctl is-active --quiet firewalld; then
	firewall-cmd --permanent --add-service=http >/dev/null 2>&1 || true
	firewall-cmd --permanent --add-service=https >/dev/null 2>&1 || true
	firewall-cmd --reload >/dev/null 2>&1 || true
fi

sleep 2
echo
echo "✅ Monday terpasang."
echo "   Alamat: ${DOMAIN:+https://${DOMAIN}}${DOMAIN:-http://${IP_PUBLIC:-IP-VM}}"
set +e
KESEHATAN="$(curl -fsS http://127.0.0.1/healthz 2>/dev/null)"
set -e
[[ -n ${KESEHATAN} ]] || KESEHATAN='belum siap'
echo "   Health : ${KESEHATAN}"
echo "   Token utama tersimpan di /etc/monday/monday.env (mode 600)."
echo "   Log     : journalctl -u monday -f"
echo "   Ingat: buka port 80/443 juga di Oracle Cloud → VCN → Security List / NSG."
