# Monday di Oracle Cloud Always Free

Panduan ini menyiapkan **server web Monday** di VM Oracle Always Free, lalu menghubungkan **aplikasi PC** dan browser ke alamat HTTPS publik. Otak tetap berjalan lokal di server; tanpa API key Monday masih menghasilkan file nyata.

## 1. Buat VM Always Free

Disarankan:

- Shape: **VM.Standard.A1.Flex** (Ampere) 1 OCPU + 6 GB, atau **VM.Standard.E2.1.Micro** (1 GB).
- Image: **Ubuntu 22.04/24.04** (paling mudah untuk certbot) atau Oracle Linux 8/9.
- Simpan SSH private key Anda. Buka port **80** dan **443** di:
  - Oracle Cloud → VCN → **Security Lists** / **Network Security Groups**, **dan**
  - firewall dalam VM (skrip di bawah mengurus ufw/firewalld).

## 2. Salin repo ke VM

Dari komputer Anda:

```bash
scp -r /root/proyek/ai-assisten ubuntu@IP-VM:~/Monday
ssh ubuntu@IP-VM
cd ~/Monday
```

## 3. Jalankan pemasang

Dengan domain yang sudah pointing A record ke IP VM:

```bash
sudo bash scripts/pasang-oracle.sh monday.example.com admin@example.com
```

Tanpa domain (HTTPS self-signed sementara):

```bash
sudo bash scripts/pasang-oracle.sh
```

Skrip akan:

- memasang Python 3, nginx, openssl (dan certbot bila domain+email ada);
- membuat pengguna sistem `monday` dan menyalin aplikasi ke `/opt/monday`;
- membuat token utama acak di `/etc/monday/monday.env` (mode `600`);
- menjalankan layanan systemd `monday` di `127.0.0.1:8765`;
- memasang nginx reverse proxy, meneruskan `X-Forwarded-For`, dan membuka port 80/443;
- meminta sertifikat Let's Encrypt bila domain+email diberikan.

Cek hasil:

```bash
systemctl status monday --no-pager
journalctl -u monday -f
curl -fsS http://127.0.0.1/healthz
```

## 4. Hubungkan PC / browser

Buka `https://monday.example.com` di PC. Ada dua cara mendapatkan akses:

### Cara A — token master (paling cepat)

1. Di VM, baca token dengan aman: `sudo grep '^MONDAY_TOKEN=' /etc/monday/monday.env`.
2. Di browser PC, buka menu **📱 Hubungkan APK / perangkat**.
3. Masukkan token ke kolom **Token master (PC / Oracle)** → **Pakai token**.
4. Token disimpan di `localStorage` browser PC; tidak dikirim lewat URL.

### Cara B — pairing kode 6 digit

1. Di VM, buka antarmuka lokal agar bisa melihat kode:

   ```bash
   ssh -L 8765:127.0.0.1:8765 ubuntu@IP-VM
   # lalu buka http://127.0.0.1:8765 di browser
   ```

   Kode pairing juga tampil di `journalctl -u monday`.

2. Di browser PC, buka menu **📱**, isi alamat `https://monday.example.com`, kode 6 digit, dan nama `Monday PC` → **Kirim permintaan**.
3. Setujui permintaan dari browser lokal di VM tadi. PC menerima token uniknya sendiri.

## 5. Peluncur aplikasi PC

```bash
# server Oracle
MONDAY_URL=https://monday.example.com ./scripts/jalankan-pc.sh

# tanpa environment variable
./scripts/jalankan-pc.sh https://monday.example.com   # (lihat catatan)

# mode lokal seperti biasa
./scripts/jalankan-pc.sh
```

Peluncur membuka Chromium/Chrome dalam mode `--app` dengan profil permanen di `~/.config/monday-pc`, sehingga token dan pengaturan browser tetap tersimpan. File `scripts/Monday.desktop` bisa dipasang ke `~/.local/share/applications/` (sesuaikan path absolutnya).

## 6. Pembaruan

```bash
cd ~/Monday
git pull
sudo tar --exclude=.git --exclude=android/build --exclude=android/sdk \
  --exclude='__pycache__' -cf - . | sudo tar -xf - -C /opt/monday
sudo chown -R monday:monday /opt/monday
sudo systemctl restart monday
```

Token lama otomatis dipertahankan oleh `scripts/pasang-oracle.sh` bila dijalankan ulang.

## 7. Data & backup

- Data, tugas, dan pengaturan: `/home/monday/.ai_assisten/data/`
- File hasil generator: `/home/monday/.ai_assisten/workspace/`
- Token & host whitelist: `/etc/monday/monday.env`

Backup minimal:

```bash
sudo tar czf monday-backup.tgz \
  /home/monday/.ai_assisten /etc/monday/monday.env
```

## 8. Catatan keamanan

- Server Python hanya mendengar di `127.0.0.1`; nginx satu-satunya pintu publik.
- `MONDAY_HOST_DIZINKAN` membatasi header `Host` (cek DNS rebinding).
- `MONDAY_TRUST_PROXY=1` membuat server membaca alamat asli dari `X-Forwarded-For`; **jangan** menyetel ini bila nginx tidak dipakai.
- Token utama tidak dikirim lewat URL. Gunakan kolom token di UI atau pairing.
- Auto-izin tidak dinyalakan otomatis; aktifkan hanya untuk sesi tepercaya.
- Era `https` mengharuskan A record/domain valid untuk sertifikat Let's Encrypt. Tanpa domain, sertifikat self-signed akan memicu peringatan browser.
