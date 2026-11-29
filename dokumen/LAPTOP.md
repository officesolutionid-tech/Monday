# 💻 Monday untuk Laptop

Antarmuka grafis berbasis browser, **tanpa dependensi tambahan** (cukup Python 3).

## Cara pakai

### Linux / macOS

```bash
cd /root/proyek/ai-assisten        # sesuaikan lokasi folder
chmod +x scripts/jalankan-laptop.sh
./scripts/jalankan-laptop.sh
```

Browser akan terbuka otomatis di `http://127.0.0.1:8765`.

Biar mudah, pasang shortcut desktop:

```bash
cp scripts/Monday.desktop ~/.local/share/applications/
# lalu sesuaikan path Exec bila folder dipindah
```

### Windows

Klik dua kali `scripts/jalankan-laptop.bat` (atau jalankan lewat Command Prompt).

### Manual / lintas perangkat

```bash
python3 antarmuka/server.py                     # localhost saja
python3 antarmuka/server.py --host 0.0.0.0      # diakses HP di WiFi sama
python3 antarmuka/server.py --port 9000 --token rahasia
./scripts/jalankan.sh --server                          # lewat launcher utama
```

## Fitur antarmuka

- **WebGL**: kanvas animasi ringan di latar (fallback CSS bila browser/WebGL tidak mendukung).
- Chat real-time, riwayat percobaan, chip perintah cepat.
- 🎤 perintah suara via Web Speech API browser (Chrome/Edge; ucapkan “Monday, …”).
- 🔊 jawaban dibacakan via SpeechSynthesis browser; kalau tidak ada, server memakai TTS perempuan (`espeak-ng` / Termux).
- Toggle **Auto-izin** untuk pembuatan file/sistem. Matikan bila ingin izin per tindakan.
- **📱 Hubungkan APK**: kode pasangan 6 digit, daftar permintaan, setujui/tolak, dan token perangkat.
- **🔐 Izin per tindakan**: dialog _Izinkan sekali / Selalu izinkan / Tolak_ muncul otomatis saat ada aksi sistem yang menunggu. _Tolak_ tanpa mencentang _Simpan aturan_ hanya berlaku sekali.
- **🔄 Latar belakang**: status online/offline, jumlah antrean, dan pengingat agenda ditampilkan di header.
- **🧠 Sistem AI**: tombol daftar 14 sistem (Claude, DeepSeek, Grok, Meta, Canva, Kimi K3, Qwen3, AIpreneur, Chatbot, Video, Summary, Gemini, Mistral, Mermaid), pilih default atau isi perintah; chip cepat untuk `sistem ai`, `claude`, `canva`, `video generator`, dan `peta alur`.
- **🧰 Registry tools**: `tools` menampilkan 114 tool beserta kategori/contoh; `tools jaringan` menyaring; `tool <nama> <argumen>` memanggil tool tanpa mengubah perilaku perintah lama. Chip cepat `tools`, `perplexity`, dan `serbaguna` tersedia di antarmuka.
- **🪪 Identitas & nomor**: tombol/chip `identitas`, `cari nomor <angka>` (offline), `cari online <angka>` (izin dulu), `github <repo> <jalur>`, dan `aliran <topik>`.
- **💻 Ruang kerja**: tombol/chip `toolchain`, `python`, `java`, `cpp`, `json`, `termux`, `explorer` menghasilkan file nyata di `workspace/ruangkerja/`.
- **🔐 Hak akses**: `hakakses`, `periksa akses`, `uefi`, `uji apk`, dan `jalankan root` (hanya dengan izin dan bila sudo/su tersedia).
- **🕶️ Vault**: panel penyamaran punya `vault daftar/simpan/buka/hapus` dan `rar aman <PIN>`; PIN tidak ditulis ke state/laporan.
- **📁 Tugas per folder**: `tambah tugas <judul> grup <nama>` menyimpan ke `~/.ai_assisten/data/tugas/<grup>/tasks.json`. Tugas berbeda tidak digabung; yang berkaitan hanya ditautkan. `tugas grup <nama>` menyaring dan `tugas pindah <id> ke grup <nama>` memindahkan tugas.
- **🔎 Perplexity AI**: `perplexity <topik>` atau `tool perplexity <topik>` mengembalikan jawaban + sumber. Pasang `PERPLEXITY_API_KEY` lewat `atur env PERPLEXITY_API_KEY …`; tanpa key perintah jatuh ke ringkasan web gratis.
- **🔌 Putus**: tombol Putus menghapus token lokal dan mengembalikan APK ke halaman pairing.
- Token dikirim lewat header `X-Monday-Token`. APK menyuntiknya ke `localStorage` setelah halaman dimuat; token lama di query URL langsung dihapus dari riwayat lewat `history.replaceState()`.

## Peta bagian sistem (selesai)

| Bagian         | Kerjaan                         | Tempat di proyek                                                                                                                 |
| -------------- | ------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Tampilan       | Dilihat dan disentuh            | `antarmuka/index.html`, `android/assets/offline.html`, `branding/`                                                               |
| Otak           | Mengatur dan menghitung         | `core/brain.py`, `core/perintah.py`, `core/ai_sistem.py`, `assistant.py`                                                         |
| Gudang Data    | Menyimpan semua data            | `core/storage.py`, `core/tasks.py`, `core/docs.py`, state di `core/kemampuan.py`, `~/.ai_assisten/data/`                         |
| Jembatan       | Menghubungkan tampilan dan otak | `antarmuka/server.py` (API `/api/chat`, `/api/serbaguna`, pairing) dan `core/perangkat.py`                                       |
| Rumah / Server | Tempat aplikasi tinggal         | `scripts/jalankan-laptop.sh`, `scripts/jalankan.sh`, `deploy/oracle/` (systemd + nginx)                                          |
| Keamanan       | Menjaga dari orang jahat        | `core/izin.py`, `core/hakakses.py`, `core/penyamaran.py`, filter shell/path di `core/tools.py`, antivirus di `core/kemampuan.py` |

Keenam bagian sudah terpasang, teruji oleh 131 tes otomatis, dan lolos CI `Trunk Code Quality & Tests`. Status: **selesai**.

## Pengembangan

Kualitas kode dijaga Trunk (konfigurasi di `.trunk/trunk.yaml`):

```bash
trunk fmt
trunk check
```

CI GitHub Actions menjalankan pemeriksaan yang sama pada push/pull request ke `main`.

## Endpoint API

| Method   | Path                              | Fungsi                                                                |
| -------- | --------------------------------- | --------------------------------------------------------------------- |
| GET      | `/`                               | antarmuka web                                                         |
| GET      | `/api/status`                     | status Monday + kode pairing (khusus lokal)                           |
| POST     | `/api/chat`                       | `{"perintah":"...", "auto":true}`                                     |
| POST     | `/api/suara`                      | `{"teks":"..."}` → bacakan                                            |
| POST     | `/api/konfirmasi`                 | `{"auto":true}`                                                       |
| POST     | `/api/pairing`                    | `{"kode":"123456","nama":"HP","jenis":"Android"}`                     |
| GET      | `/api/pairing/status?id=...`      | cek status + token setelah disetujui                                  |
| POST     | `/api/pairing/setujui` / `/tolak` | `{"id":"..."}` (laptop/token utama)                                   |
| GET      | `/api/perangkat`                  | daftar perangkat + permintaan masuk                                   |
| POST     | `/api/perangkat/kode`             | buat kode pairing baru (laptop/token utama)                           |
| POST     | `/api/perangkat/hapus`            | `{"token":"..."}` (laptop/token utama, atau token sendiri)            |
| GET/POST | `/api/izin`                       | lihat / putuskan izin `{"id","keputusan","ingat"}`                    |
| GET/POST | `/api/latar`                      | status / kendali `{"aktif","interval","jalankan"}`                    |
| GET      | `/api/ai`                         | daftar 14 sistem AI + status API key + sistem aktif                   |
| POST     | `/api/ai`                         | `{"nama":"canva","perintah":"poster kopi"}` atau `{"pakai":"claude"}` |
| GET/POST | `/api/penyamaran`                 | status / aksi privasi, PIN, vault, RAR                                |
| GET      | `/api/v07`                        | ringkasan versi + metadata identitas/ruangkerja/hakakses/penyamaran   |
| POST     | `/api/v07`                        | `{"modul":"...","aksi":"...","auto":true,...}` untuk modul v0.7.0     |

Bila memakai `--token`, sertakan header `X-Monday-Token: <token>` untuk semua POST. Endpoint pairing sengaja terbuka (CORS khusus pairing) agar APK WebView dari `file://` bisa mengirim kode; persetujuan tetap hanya dari laptop/server lokal (atau token utama). Endpoint lain menolak Origin asing. `/api/konfirmasi` dari HP tidak mengubah auto-izin global—flag `auto` dikirim per permintaan lewat `/api/chat` dan `/api/ai`. Saat server dijalankan dengan `--host 0.0.0.0`, daftar Host yang diterima diambil otomatis dari alamat mesin; tambahkan alamat lain lewat `MONDAY_HOST_DIZINKAN=192.168.1.5,127.0.0.1` bila perlu.

## Catatan

- Semua perintah yang sama dengan CLI bisa dipakai: tugas, agenda, catatan, file, edit, pengaturan, update/upgrade, generator, pairing, izin, latar, registry `tools`/`tool`, Perplexity AI, dan 14 sistem AI.
- Sistem AI lokal menghasilkan file di `~/.ai_assisten/workspace/ai/<sistem>/`; video generator menghasilkan `video.mp4` nyata (butuh FFmpeg + rsvg-convert + espeak-ng).
- Hasil tetap berupa file nyata di `~/.ai_assisten/workspace/`.
- Pekerja latar berjalan sebagai thread daemon; agenda yang jatuh tempo ditulis ke `workspace/latar/pengingat_YYYYMMDD.md` walau sedang offline.
- Server berhenti dengan `Ctrl+C` (pekerja latar ikut dihentikan).
