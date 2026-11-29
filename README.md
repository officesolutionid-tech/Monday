# 🤖 Monday — Asisten Pribadi CLI + Suara + WebGL + APK + Laptop

![Logo Monday](branding/monday-wordmark.svg)

Asisten pribadi bernama **Monday**. Berjalan lokal tanpa API key, dengan **mode online opsional**, **perintah suara + jawaban suara** (suara perempuan, tempo bicara manusia normal ≈ 175 kata/menit), **lampiran dokumen/gambar/video di chat**, **pencarian data lokal/web**, **pemindaian perangkat/jaringan**, **pembelajaran perintah**, **catatan/ringkasan rapat**, **riset + dasar hukum**, **rekomendasi/kritik/saran**, **antivirus + adsblock**, **pembuat script/prompt/pengaturan/sistem/teknologi/aplikasi dengan konfirmasi**, akses baca/tulis/edit file sistem, serta **perintah shell tanpa batas waktu**. Tersedia juga dalam **APK Android** dan **antarmuka laptop** (browser).

Antarmuka memakai **WebGL** (kanvas animasi ringan, fallback CSS bila WebGL tidak ada), **pairing APK ↔ laptop dengan kode + persetujuan**, **izin eksplisit untuk setiap tindakan sistem**, dan **pekerja latar belakang offline/online** dengan antrean perintah.

## Identitas visual

Satu sistem logo **monday** dipakai di semua permukaan: wordmark di header web, CLI interaktif, dokumen, dan aplikasi hasil generator; ikon turunan huruf `m` + sabit bulan di launcher Android, favicon, dan pintasan desktop. Spesifikasi warna, tipografi, dan aturan pemakaian ada di **`branding/IDENTITAS.md`**; sumber aset ada di folder `branding/`.

## Ekosistem & antarmuka avatar

Monday dapat **terhubung ke aplikasi lain** lewat konektor `file` (inbox JSON) atau `http` (POST JSON + token), menerima perintah lewat `/api/konektor`, **menulis prompt dengan variabel**, **mengembangkan data/sistem dengan pratinjau + konfirmasi**, serta **simpan/hapus/update/upgrade**—semuanya lewat CLI atau chat. Panduan lengkap: **`dokumen/EKOSISTEM.md`**.

Antarmuka web tidak lagi menampilkan panel penuh: yang tampil adalah **avatar kerangka manusia 3D** yang bisa diputar, **cover wanita duduk di depan laptop di ruang kantor**, dan **chat mengambang** yang bisa diminimize. Chat memiliki tombol 📎 untuk melampirkan dokumen, gambar, dan video (pratinjau + konfirmasi sebelum disimpan), tombol 🎤 untuk STT browser, tombol 🎙️ untuk perintah suara lewat mikrofon server, dan 🔊 untuk membacakan jawaban. Suara perempuan memakai Web Speech API `id-ID`, `rate=1.1` (±175 kata/menit) dengan fallback `espeak-ng` female di server. Tombol 🛡️ menampilkan status antivirus/adsblock dan aksi cepatnya.

## Android & laptop

```bash
# HP / Android: jalankan server di Termux, lalu buka APK
cd ~/proyek/ai-assisten && ./scripts/jalankan.sh --server
# aplikasi: android/monday.apk  → lihat android/README.md

# Laptop: browser otomatis terbuka
./scripts/jalankan-laptop.sh              # Linux/macOS  → lihat dokumen/LAPTOP.md
scripts/jalankan-laptop.bat       # Windows
python3 antarmuka/server.py --host 0.0.0.0   # akses dari HP di WiFi sama
```

Satu antarmuka web (`antarmuka/index.html`) dipakai APK maupun laptop: avatar 3D + cover kantor, chat mengambang yang bisa diminimize, suara wanita ±175 kata/menit, perintah suara, chip perintah cepat, kanvas WebGL, dialog pairing/izin, dan status latar belakang.

### Hubungkan APK ke laptop

```bash
# Laptop: izinkan akses LAN
python3 antarmuka/server.py --host 0.0.0.0
```

1. Buka antarmuka laptop → tombol **📱 Hubungkan APK** → lihat kode 6 digit (juga tampil di terminal).
2. Di APK, buka menu pairing, isi alamat laptop (`http://192.168.1.5:8765`), kode, dan nama perangkat.
3. Setujui permintaan di panel laptop. APK menerima token unik dan menyimpannya di perangkat.
4. Setelah paired, semua permintaan APK memakai token itu; perangkat bisa dicabut lewat `perangkat hapus <token>` / endpoint API.

Kode berganti tiap 10 menit. Klien jaringan wajib pairing; klien lokal (`127.0.0.1`/`localhost`) tetap bisa dipakai seperti biasa. Token disuntikkan WebView lewat `localStorage`, tidak ditaruh di URL. Untuk akses LAN, server hanya menerima `Host` yang sah (alamat mesin atau `MONDAY_HOST_DIZINKAN=192.168.1.5,127.0.0.1`)—ini mencegah DNS rebinding. Percobaan kode pairing dibatasi 5 kali per IP per menit. Kode pairing, pencabutan perangkat, dan perubahan auto-izin global hanya bisa dari laptop/server (atau token utama `--token`); HP hanya bisa mencabut tokennya sendiri. Daftar perangkat yang dibuka dari HP tidak menampilkan token perangkat lain.

Di sisi APK, alamat server divalidasi berdasarkan `scheme + host + port` (bukan prefix), bridge `Monday.getToken()` dihapus, `localStorage` dibersihkan saat Putus, dan error halaman utama/401 kembali ke pairing. Notifikasi latar muncul hanya bila perlu pasang ulang atau ada antrean.

### Server Oracle Always Free & aplikasi PC

```bash
# Di VM Oracle (Ubuntu/Oracle Linux): pasang systemd + nginx + HTTPS
sudo bash scripts/pasang-oracle.sh monday.example.com admin@example.com

# Di PC: buka antarmuka dari server Oracle
MONDAY_URL=https://monday.example.com ./scripts/jalankan-pc.sh
```

Panduan lengkap (VM, security list, pairing, token, backup): **`dokumen/ORACLE.md`**. Token utama dibuat otomatis di `/etc/monday/monday.env` (mode `600`) dan bisa dimasukkan lewat kolom **Token master** di dialog 📱. Server Python tetap bind di `127.0.0.1`; nginx meneruskan `X-Forwarded-For` dan server hanya mempercayainya bila `MONDAY_TRUST_PROXY=1`.

### Izin per tindakan

Setiap aksi yang menyentuh sistem (baca/tulis/edit/hapus file, jalankan perintah, update, pengaturan, generator, internet, suara, latar, pairing) meminta izin bila **Auto-izin mati**. Di CLI, konfirmasi muncul di terminal; di web/APK muncul dialog **Izinkan sekali / Selalu izinkan / Tolak**.

```bash
izin                         # daftar aturan + permintaan menunggu
atur izin tulis_file selalu  # selalu izinkan penulisan file
atur izin jalankan tanya     # kembalikan ke mode tanya
izin ketat true              # tanya juga tindakan ringan (obrolan, status)
izin riwayat                 # jejak keputusan
```

Auto-izin = persetujuan umum yang bisa dimatikan kapan saja; cocok untuk sesi tepercaya. Tombol **Tolak** tanpa mencentang **Simpan aturan** berlaku untuk tindakan itu saja; untuk pelarangan permanen pakai `atur izin <aksi> tolak`.

### Latar belakang offline & online

```bash
latar                # status pekerja latar
latar aktif          # nyalakan
latar mati           # matikan
latar interval 30    # putaran tiap 30 detik (10–3600)
antrean              # lihat perintah yang menunggu koneksi
proses antrean       # paksa sinkron saat online
```

Pekerja latar tetap berjalan saat offline untuk mengingatkan agenda (dan menulis `workspace/latar/pengingat_YYYYMMDD.md`). Perintah yang butuh internet diantre, lalu diproses otomatis saat koneksi kembali. Di APK, `JobScheduler` mengecek status server tiap 15 menit dalam keadaan online maupun offline dan menyimpannya di SharedPreferences.

## Sistem AI (Claude · DeepSeek · Grok · Meta · Canva · Kimi K3 · Qwen3 · AIpreneur · Chatbot · Video · Summary · Gemini · Mistral · Mermaid)

Monday punya **registry 14 sistem AI**. Tiap sistem punya implementasi lokal yang menghasilkan **file nyata**, jadi tetap bisa dipakai tanpa API key. Bila `mode online` aktif dan API key penyedia tersedia, jawaban diambil dari penyedia aslinya; bila gagal, otomatis jatuh ke versi lokal.

Tiga sistem terbaru tetap menulis file lokal walaupun online—catatan API (bila ada) disisipkan ke dalam file, bukan menggantikannya.

```bash
sistem ai                       # daftar sistem + status API key
claude rencana liburan          # analisis mendalam → ai/claude/*.md
deepseek pengingat harian       # modul/aksi + tes → ai/deepseek/*.py
grok energi surya               # riset + sudut pandang alternatif → ai/grok/*.md
meta AsistenRamah               # persona percakapan → ai/meta/*.json
canva poster peluncuran         # poster/slide SVG + pratinjau HTML → ai/canva/*
kimi ringkas laporan.pdf        # ringkasan konteks panjang → ai/kimi/*.md
qwen3 pembelajaran mesin        # catatan multibahasa → ai/qwen3/*.md
aipreneur ide kopi              # rencana bisnis & validasi → ai/aipreneur/*.md
chatbot BotToko                 # konfigurasi persona bot → ai/chatbot/*.json
video generator profil toko     # storyboard + frame SVG + narasi + MP4 → ai/video/*
ringkas ai laporan.pdf          # ringkasan eksekutif + poin tindakan → ai/summary/*.md
gemini data.csv                 # grafik SVG + tabel CSV + pratinjau → ai/gemini/*
audit kode modul.py             # laporan audit AST (.json + .html) → ai/mistral/*
peta alur daftar verifikasi     # diagram Mermaid (.mmd + .svg + .html) → ai/mermaid/*
pakai claude                    # jadikan sistem default
```

**AI Video Generator** memakai FFmpeg + `rsvg-convert` + `espeak-ng` yang sudah ada: hasilnya `naskah.json`, `STORYBOARD.md`, 4 frame SVG/PNG, dan `video.mp4` (H.264 + AAC, 1280×720) — bisa langsung diputar dan dikoreksi. **Canva-style** menghasilkan SVG asli plus halaman pratinjau HTML, bukan sekadar teks.

API key diisi lewat `atur env ANTHROPIC_API_KEY ...`, `atur env DEEPSEEK_API_KEY ...`, `atur env XAI_API_KEY ...`, `atur env MOONSHOT_API_KEY ...`, `atur env DASHSCOPE_API_KEY ...`, `atur env GEMINI_API_KEY ...`, `atur env MISTRAL_API_KEY ...`, `atur env PERPLEXITY_API_KEY ...` (atau `META_API_KEY`/`OPENROUTER_API_KEY`/`GROQ_API_KEY`). Dukungan penyedia juga tersedia di `online.py` lewat `AI_ASSISTEN_PROVIDER` (alias: `claude`, `deepseek`, `grok`, `meta`, `kimi`, `qwen3`, `mistral`, `perplexity`, dll.); Claude memakai endpoint `/v1/messages` native, penyedia lain OpenAI-compatible. Saat `AI_ASSISTEN_PROVIDER` diset, endpoint/model/key dikunci ke provider itu—`api_url`/`api_model` dari chat tidak bisa mengalihkan key. Var berbahaya (`PATH`, `LD_*`, `PYTHONPATH`, `AI_ASSISTEN_*`, `HOME`, `SHELL`) ditolak lewat `atur env`. Nilai yang tersimpan otomatis aktif lagi saat aplikasi dimulai ulang; env yang sudah diset dari luar tidak ditimpa. Bila key tidak ada atau permintaan gagal, sistem otomatis memakai implementasi lokal. Antarmuka web punya tombol **🧠 Sistem AI** untuk memilih/menjadikan default.

## Registry tools & Perplexity AI

Semua kemampuan Monday — file, shell, tugas, agenda, catatan, web, perangkat, izin, latar, sistem AI, penyamaran, identitas, ruang kerja, hak akses, Asisten Serbaguna, dan kemampuan lanjutan — didaftarkan di satu registry (`core/tools_registry.py`, **114 tool**). Daftar ini hanya metadata; eksekusi tetap lewat handler `Otak` yang sama, jadi izin dan perilaku lama tidak berubah.

```bash
tools                          # daftar lengkap + kategori + contoh
tools jaringan                 # filter kategori/nama
tool hitung 25*4               # panggil tool lewat registry
tool baca_file catatan.txt     # sama seperti perintah langsung
perplexity energi surya        # riset Perplexity AI + kutipan sumber
tool perplexity energi surya   # bentuk registry dari perintah yang sama
atur env PERPLEXITY_API_KEY …  # pasang key (tanpa key → ringkasan web gratis)
```

Tool Perplexity memakai `PERPLEXITY_API_KEY` (model default `sonar-pro`, bisa diganti lewat `PERPLEXITY_MODEL`). Key generik `AI_ASSISTEN_API_KEY` sengaja tidak dipakai supaya kredensial provider lain tidak terkirim ke endpoint Perplexity. Tanpa key, perintah tetap berguna dengan jatuh ke `cari web` (DuckDuckGo/Wikipedia) dan pesan petunjuk pemasangan.

## Identitas, ruang kerja, dan diagnostik (v0.7.0)

Modul baru tetap bekerja tanpa API key dan menghasilkan file nyata di `~/.ai_assisten/workspace/`:

```text
identitas / truecaller          status kontak + log lokal (bukan TrueCaller resmi)
impor kontak kontak.vcf         salin + indeks VCF/CSV/JSON
impor log panggilan.csv         salin + indeks JSON/CSV/XML
cari nomor 08123456789          offline, tanpa izin, tanpa jaringan
cari online 08123456789         izin dulu, nomor disamarkan di laporan
github user/repo README.md      ambil file publik + cache lokal
aliran listrik padam            laporan bertahap web + perangkat + jaringan
toolchain / deteksi             cek Python/Java/C++/JSON/Termux
python print(25*4)              tulis .py + jalankan + simpan output
json {"a":1}                    validasi + format + tulis .json
explorer daftar                 kelola file hanya di workspace Monday
hakakses / periksa akses        diagnostik read-only (uid, sudo/su, adb, fastboot)
uefi                            boot mode, Secure Boot, vendor firmware
uji apk                         ZIP/CRC, manifest, tanda tangan, SHA-256
jalankan root id                hanya dengan sudo/su + izin eksplisit
vault daftar                    lihat item vault tersamar
vault simpan Catatan isi 1234   simpan terenkripsi dengan PIN
vault buka Catatan 1234         baca isi dengan PIN
rar aman 1234                   arsip RAR5 terenkripsi (fallback .vlt)
```

Tombol **🧰** (atau `Ctrl+Alt+S`) membuka panel untuk semua modul itu. `cari online`, GitHub, eksekusi kode, root, dan vault selalu meminta izin per aksi; tidak ada rooting, unlock bootloader, OTA, stealth/autostart, User-Agent rotation, atau CAPTCHA bypass. Baca detail di `dokumen/IDENTITAS.md`, `dokumen/RUANGKERJA.md`, `dokumen/HAKAKSES.md`, dan `dokumen/PENYAMARAN.md`.

## Asisten Serbaguna (v0.9.0)

`core/serbaguna.py` menangani pekerjaan dari awal sampai selesai tanpa API key:

```text
serbaguna                         status alur, pustaka, dan format
serbaguna baca laporan.pdf        baca semua isi + penjelasan sederhana
serbaguna buat teks ide.md isi    buat file baru
serbaguna bangun aplikasi web catatan   proyek siap pakai
serbaguna tulis laporan evaluasi vendor
serbaguna ekspresikan teks ke tabel "satu;dua"
serbaguna ekstrak catatan.txt nama     ambil poin penting
serbaguna perbaiki data.json      perbaiki format + diff
serbaguna jalankan python3 -c "print(25*4)"
serbaguna simpan Laporan hasil.md "Ringkas"
serbaguna kunci hasil.md          kunci file penting setelah izin
serbaguna compile skrip.py [final]
serbaguna bandingkan a.txt b.txt  persamaan, beda, lebih baru/lebih benar
serbaguna uji hasil.docx          cek file tidak rusak
pustaka [filter]                  [Tanggal]-[Kategori]-[Nama]-[Ringkasan]-[Lokasi]
format file                       semua format + cara alternatif
```

Semua perintah slash dari prompt final juga tersedia: `/MULAI`, `/BANTUAN PERINTAH`,
`/AGENDA HARI INI`, `/BUAT LAPORAN`, `/KONFIRMASI LAPORAN`, `/JALANKAN TUGAS`,
`/CEK BUKTI`, `/KUNCI FILE`, `/HAPUS FILE`, `/BAGIKAN LOKASI`, `/RINGKAS`, dan
masih banyak lagi. Slash diproses lebih dulu; setiap hari (WIB) slash pertama
menanyakan topik dan agenda. Aksi krusial wajib kata kunci: `YA HAPUS` (2×),
`YA KIRIM`, `YA KUNCI`, `YA JALANKAN`, `YA BAGIKAN`, `V2`, `TIMPA`. Karena tidak
ada konektor WhatsApp/Telegram/GPS/video call, perintah kirim/telepon/lokasi
hanya menyiapkan draf dan menyatakan dengan jujur bahwa belum dikirim.

Pertahanan lokal juga tersedia: `/SCAN VIRUS`, `/BLOKIR IKLAN`, `/CEK KEAMANAN`,
`/KARANTINA`, `/BUKA BLOKIR` (dengan `YA BUKA BLOKIR`), dan `/LAPORAN KEAMANAN`.
Modul `core/kemampuan.py` v0.6.0 memindai pola perilaku, isi ZIP/RAR, ekstensi
ganda, dan makro Office; mencadangkan lalu mengarantina file berbahaya;
mencatat insiden serta IP yang diblokir; dan menulis laporan PDF. Ini pertahanan
bertahan saja — bukan antivirus real-time tingkat OS, bukan firewall sistem,
dan tidak ada serangan balik atau pengiriman WhatsApp otomatis.

Endpoint `/api/serbaguna` memakai token `X-Monday-Token` yang sama dengan
`/api/chat`; CORS wildcard tetap hanya untuk `/api/pairing*`. Detail lengkap ada
di `dokumen/SERBAGUNA.md` dan `dokumen/PERINTAH-FINAL.md`.

## Menjalankan (CLI)

```bash
cd /root/proyek/ai-assisten
./scripts/jalankan.sh                            # chat interaktif
./scripts/jalankan.sh --voice                    # 🎤 perintah suara + jawaban suara perempuan
./scripts/jalankan.sh --mic                      # hanya input suara
./scripts/jalankan.sh --tts "halo Monday"        # hanya jawaban suara
./scripts/jalankan.sh --voice --rate 160         # tempo bicara 160 kata/menit
./scripts/jalankan.sh --status                   # status mode, suara, dan batas perintah
./scripts/jalankan.sh -y "hitung 25 * 4"         # sekali jalan, auto-konfirmasi
./scripts/jalankan.sh --demo                     # contoh hasil kerja nyata
python3 -m unittest discover -s tests -v # 128 tes otomatis
```

Panggil dengan suara: **“Monday, tambah tugas besok jam 9 penting”**. Kata `Monday` di awal kalimat otomatis dibuang sebelum diproses. Untuk keluar: ucapkan `keluar`, `stop`, atau `selesai`.

Ketik `bantuan` untuk daftar perintah lengkap.

## Suara

| Pengaturan     | Perintah                                         | Keterangan                                 |
| -------------- | ------------------------------------------------ | ------------------------------------------ |
| Nyalakan semua | `--voice` atau `atur suara_aktif true`           | mic + TTS aktif di REPL                    |
| Tempo          | `atur suara_rate 175`                            | kata/menit; 1.0 pada Termux ≈ 175 wpm      |
| Varian suara   | `atur suara_voice female`, `--voice-name female` | `female` pada Termux; `+f3` pada espeak-ng |
| Bahasa         | `atur suara_bahasa id-ID`                        | dipakai STT & TTS                          |
| Batas dengar   | `atur suara_timeout_dengar 30`                   | detik menunggu ucapan                      |

Backend otomatis:

- **STT**: `termux-speech-to-text` → `SpeechRecognition` (Google, butuh internet) → `whisper` CLI.
- **TTS**: `termux-tts-speak -v female -r 1.0` → `espeak-ng -v id+f3 -s 175` → `say -v Samantha` → `spd-say`.

Backend diuji saat pakai: bila `termux-tts-speak` menggantung (misalnya di shell non-interaktif tanpa layanan TTS Android), Monday otomatis memakai `espeak-ng`. Cek hasilnya dengan `./scripts/jalankan.sh --status` (baris `TTS:`).

Teks jawaban dibersihkan dari markdown/emoji/URL sebelum diucapkan, agar terdengar natural.

## Kemampuan

| Kebutuhan                 | Contoh perintah                                                                                                         |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Tanya-jawab lokal         | `apa itu AI`, `bisa apa`, `siapa kamu`                                                                                  |
| Mode online               | `mode online`, `mode lokal`, `cari web <topik>`, `wiki python`                                                          |
| Tugas & jadwal            | `tambah tugas belajar besok jam 7 penting grup belajar`, `tugas pindah 1 ke grup arsip`, `jadwalkan rapat senin jam 10` |
| Catatan                   | `catat Judul \| isi`, `baca catatan 1`                                                                                  |
| Ringkas dokumen           | `ringkas laporan.pdf`, `ringkas catatan_contoh.md`                                                                      |
| **Buat script**           | `buat script python pengingat harian`, `buat script bash backup`                                                        |
| **Tulis prompt**          | `tulis prompt untuk review kode`                                                                                        |
| **Buat pengaturan**       | `buat pengaturan aplikasi kasir`                                                                                        |
| **Rancang sistem**        | `rancang sistem absensi karyawan`                                                                                       |
| **Buat aplikasi**         | `buat aplikasi web catatan`                                                                                             |
| **Rekomendasi teknologi** | `rekomendasikan teknologi untuk toko online`                                                                            |
| File sistem               | `baca file /etc/hosts`, `info file ~/.bashrc`, `edit file X ganti "a" dengan "b"`                                       |
| Pengaturan & env          | `pengaturan`, `atur akses_sistem false`, `atur env NAMA nilai`                                                          |
| Update/upgrade            | `cek update`, `update`, `upgrade`, `update pip requests`                                                                |
| Shell tanpa batas         | `jalankan sleep 999`, `jalankan echo halo`                                                                              |
| Alat lain                 | `hitung 25*4+10`, `cari TODO di /root`, `laporan`                                                                       |
| Pairing & perangkat       | `perangkat`, `perangkat kode`, `perangkat hapus <token>`                                                                |
| Izin per tindakan         | `izin`, `atur izin <aksi> selalu/tanya/tolak`, `izin ketat true`                                                        |
| Latar belakang            | `latar`, `latar interval 30`, `antrean`, `proses antrean`                                                               |

Semua perintah pembuatan (**script, prompt, pengaturan, sistem, teknologi, aplikasi**) meminta konfirmasi dulu. Gunakan `-y` bila ingin otomatis, atau `atur konfirmasi_bangun false` untuk permanen.

`buat aplikasi web <nama>` sekarang menghasilkan proyek yang benar-benar bisa dijalankan: `app.py` (API CRUD + penyimpanan JSON atomik), `static/index.html`/`app.js`/`style.css`, `data/catatan.json`, `config.json`, `README.md`, dan `tests/test_app.py` (2 tes). Jalankan dengan `python3 aplikasi/<nama>/app.py`, buka `http://127.0.0.1:8000`, lalu uji dengan `python3 -m unittest discover -s aplikasi/<nama>/tests`. Judul di-escape, penulisan file dilindungi, dan penimpaan file lama minta konfirmasi tambahan.

```bash
pratinjau aplikasi web catatan   # hanya tampilkan rencana file, tanpa menulis
timpa aplikasi web catatan       # generate ulang tanpa prompt timpa (izin awal tetap berlaku)
```

### Tugas dikelompokkan per folder data

Tugas tidak digabungkan menjadi satu entri. Setiap tugas tetap berdiri sendiri, lalu dikelompokkan ke folder sesuai `grup`/`proyek`. Tugas yang berkaitan (judul/kata kunci sama dalam satu grup) hanya **ditautkan** lewat field `terkait`, bukan digabungkan.

```bash
tambah tugas belajar python grup belajar       # → data/tugas/belajar/tasks.json
tambah tugas belajar javascript grup belajar   # tugas baru, bukan mengganti yang lama
tambah tugas beli susu grup rumah              # → data/tugas/rumah/tasks.json
tugas                                          # daftar dikelompokkan per [folder]
tugas grup belajar / tugas #belajar            # filter satu grup
tugas pindah 1 ke grup arsip                   # pindah file tugas ke folder lain
```

File tugas lama di `data.json` otomatis dimigrasikan ke `~/.ai_assisten/data/tugas/umum/tasks.json` saat pertama dibuka. `data.json` tetap dipakai sebagai indeks/ringkasan agar perilaku lama tidak berubah.

Path absolut dan `~` diterima. Path relatif di-resolution dari `~/.ai_assisten/workspace/`.

## Kemampuan lanjutan

Semua fitur di bawah berjalan lokal, tanpa API key, dan **menulis file nyata** di `~/.ai_assisten/workspace/kemampuan/`. State ringkas ada di `~/.ai_assisten/data/kemampuan.json`. Aksi yang mengubah keadaan wajib lewat izin (`lampiran`, `pembelajaran`, `dokumen`, `keamanan`) — auto-izin bisa dipakai per permintaan lewat `-y` / checkbox **Auto-izin**, tetapi tidak mengubah aturan global.

| Kebutuhan                           | Perintah / aksi                                                                                            |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| Status seluruh kemampuan            | `kemampuan`                                                                                                |
| Perintah + jawaban suara            | `./scripts/jalankan.sh --voice`, `bicara <teks>`, `suara`, `deteksi suara`, `dengarkan suara`              |
| Lampiran dokumen/gambar/video       | tombol 📎 di chat, lalu `lampiran`, `baca lampiran <nama>`                                                 |
| Cari data lokal + web               | `cari data <kata>` (web otomatis jatuh ke ringkasan gratis bila internet tidak ada)                        |
| Cari/hubungkan perangkat & jaringan | `cari perangkat`, `cari jaringan 192.168.1.0/24`, `hubungkan jaringan http://alamat:8765`, `jaringan`      |
| Pelajari perintah                   | `pelajari <perintah>`, `pelajaran`, `lupa pelajaran <nama>`                                                |
| Tulis/baca catatan & dokumen        | `catat <judul>: <isi>`, `baca catatan <nama>`, `daftar dokumen`                                            |
| Ringkas dokumen / rapat             | `ringkas dokumen <nama>`, `ringkas rapat [dari <naskah>]`                                                  |
| Daftar pertanyaan                   | `daftar pertanyaan <topik>`                                                                                |
| Riset + rujukan                     | `riset <topik>`, `dasar hukum <topik>`                                                                     |
| Rekomendasi / kritik / saran        | `rekomendasi <topik>`, `kritik <topik>`, `saran <topik>`                                                   |
| Antivirus                           | `antivirus pindai [folder]`, `antivirus status`, `antivirus karantina <file>`, `antivirus pulihkan <file>` |
| Adsblock                            | `adsblock`, `adsblock tambah <domain>`, `adsblock hapus <domain>`, `adsblock aktif true/false`             |

Akses API untuk aplikasi lain memakai token yang sama dengan `/api/chat`:

```bash
curl -H 'X-Monday-Token: <token>' -H 'Content-Type: application/json' \
  -d '{"nama":"notulen.pdf","isi":"<base64>","tipe":"application/pdf","auto":true}' \
  http://127.0.0.1:8765/api/lampiran
curl -H 'X-Monday-Token: <token>' http://127.0.0.1:8765/api/kemampuan
curl -X POST -H 'X-Monday-Token: <token>' -d '{}' \
  http://127.0.0.1:8765/api/suara/perintah
```

Endpoint baru tidak menambah CORS wildcard: `Access-Control-Allow-Origin: *` tetap hanya untuk `/api/pairing*`. Pindai jaringan dibatasi workspace/target yang disetujui; pemindai antivirus adalah pemeriksa heuristik lokal (bukan pengganti antivirus sistem) dan selalu menyimpan laporan sebelum menyarankan karantina.

## Penyamaran & privasi lokal

Fitur ini hanya mengurangi jejak pada **perangkat/application sendiri**: menyembunyikan panel chat sampai dibuka dengan PIN, mengganti nama tab/launcher, mematikan penulisan riwayat chat saat mode aktif, dan menghapus jejak lokal. State ada di `~/.ai_assisten/data/penyamaran.json`; laporan, peluncur, dan file jejak ada di `~/.ai_assisten/workspace/penyamaran/`.

| Kebutuhan               | Perintah / aksi                                                                  |
| ----------------------- | -------------------------------------------------------------------------------- |
| Status privasi          | `penyamaran` / `privasi` / `mode spy`                                            |
| Aktifkan / matikan      | `penyamaran aktif [PIN]`, `penyamaran mati [PIN]`                                |
| Pasang / hapus PIN      | `atur pin 1234`, `hapus pin` (hash PBKDF2-SHA256, bukan teks asli)               |
| Buka / sembunyikan chat | `buka chat 1234`, `sembunyikan chat`, `tampilkan chat [PIN]`                     |
| Hapus jejak lokal       | `bersihkan jejak`                                                                |
| Ganti nama tampilan     | `nama samar Catatan` (juga membuat `peluncur/monday-samar.desktop`)              |
| Atur preferensi         | `penyamaran riwayat mati`, `penyamaran biometrik true`, `penyamaran bersih true` |

Di antarmuka web, tombol **🕶️** (atau `Ctrl+Alt+M`) membuka panel penyamaran. Saat chat terkunci, tombol berubah jadi **🔒**; PIN diketik lewat panel yang sama. Tombol **👆 Biometrik perangkat** memakai authenticator browser sebagai **kenyamanan lokal** untuk menampilkan chat — bukan pengganti PIN untuk aksi yang mengubah keadaan.

Endpoint memakai token yang sama dengan `/api/chat`:

```bash
curl -H 'X-Monday-Token: <token>' http://127.0.0.1:8765/api/penyamaran
curl -X POST -H 'X-Monday-Token: <token>' -H 'Content-Type: application/json' \
  -d '{"aksi":"buka","pin":"1234"}' http://127.0.0.1:8765/api/penyamaran
curl -X POST -H 'X-Monday-Token: <token>' -H 'Content-Type: application/json' \
  -d '{"aksi":"aktif","auto":true}' http://127.0.0.1:8765/api/penyamaran
```

**Batas yang disengaja:** tidak mengganti User-Agent, tidak memutar identitas, tidak menghindari robots.txt/CAPTCHA/deteksi situs, dan tidak mengawasi perangkat atau percakapan pihak lain. Pencarian web tetap memakai aturan `core/online.py`. Panduan lengkap: `dokumen/PENYAMARAN.md`.

## Perintah tanpa batas

Secara default `timeout_perintah = 0` → **tanpa batas waktu** untuk `jalankan`, `update`, dan `upgrade`. Bila ingin membatasi:

```bash
./scripts/jalankan.sh "atur timeout_perintah 120"   # 120 detik
./scripts/jalankan.sh "atur timeout_perintah 0"     # kembali tanpa batas
```

Perintah yang benar-benar merusak tetap ditolak, termasuk `rm -rf ~`, `rm -rf /etc`, pipeline `curl … | sh`, dan `shutil.rmtree(...)` di dalam `python -c`. Lingkungan shell dibersihkan dari `LD_*`/`DYLD_*`/`PYTHONPATH`. Path sensitif (`~/.ssh`, `~/.config`, `/etc`, dll.) tetap minta konfirmasi, dan aturan `baca_file`/`akses_sistem` kini berlaku juga untuk `baca file`, `ringkas`, `info`, `daftar`, serta `cari`.

## Peta bagian sistem (selesai)

| Bagian         | Kerjaan                         | Tempat di proyek                                                                                                                 |
| -------------- | ------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Tampilan       | Dilihat dan disentuh            | `antarmuka/index.html`, `android/assets/offline.html`, `branding/`                                                               |
| Otak           | Mengatur dan menghitung         | `core/brain.py`, `core/perintah.py`, `core/ai_sistem.py`, `assistant.py`                                                         |
| Gudang Data    | Menyimpan semua data            | `core/storage.py`, `core/tasks.py`, `core/docs.py`, state di `core/kemampuan.py`, folder `~/.ai_assisten/data/`                  |
| Jembatan       | Menghubungkan tampilan dan otak | `antarmuka/server.py` (API `/api/chat`, `/api/serbaguna`, pairing) dan `core/perangkat.py`                                       |
| Rumah / Server | Tempat aplikasi tinggal         | `scripts/jalankan.sh`, `scripts/jalankan-laptop.sh`, `deploy/oracle/` (systemd + nginx)                                          |
| Keamanan       | Menjaga dari orang jahat        | `core/izin.py`, `core/hakakses.py`, `core/penyamaran.py`, filter shell/path di `core/tools.py`, antivirus di `core/kemampuan.py` |

Keenam bagian sudah terpasang, teruji oleh 128 tes otomatis, dan lolos CI `Trunk Code Quality & Tests`. Status: **selesai**.

## Struktur

```text
assistant.py          entry point CLI + REPL + mode suara
core/
  storage.py          penyimpanan JSON atomik di ~/.ai_assisten
  waktu.py            parser tanggal & jam bahasa Indonesia
  tasks.py            manajer tugas per grup, agenda, catatan, riwayat
  docs.py             pembaca teks/HTML/JSON/PDF + peringkas ekstraktif
  tools.py            baca/tulis/edit file, shell tanpa batas, update & upgrade
  settings.py         pengaturan assistant + env var tersimpan
  suara.py            STT + TTS perempuan, wake word "Monday"
  builder.py          generator script/prompt/config/sistem/aplikasi/teknologi
  brain.py            deteksi maksud, pengetahuan lokal, registry tool dispatcher
  tools_registry.py   114 tool terpusat (file/sistem/produktivitas/jaringan/AI/ekosistem/kemampuan/penyamaran/identitas/ruangkerja/hakakses/serbaguna)
  online.py           mode online: LLM OpenAI-compatible + web + Perplexity AI
  izin.py             izin eksplisit per tindakan (sekali/selalu/tolak)
  perangkat.py        pairing APK ↔ laptop + token perangkat
  perintah.py         semua perintah slash v0.9.0 + kata kunci konfirmasi
  latar.py            pekerja latar offline/online + antrean perintah
  ai_sistem.py        registry 14 sistem AI + implementasi lokal/online
  video.py            storyboard, frame SVG, narasi TTS, render MP4
  ekosistem.py        konektor, prompt, pengembangan data/sistem, simpan/hapus
  kemampuan.py        lampiran, cari data, jaringan, belajar, riset, keamanan
  penyamaran.py       privasi lokal, PIN, vault terenkripsi, RAR/.vlt, nama samar
  identitas.py        kontak/log lokal, GitHub publik, web opsional, aliran
  ruangkerja.py       Python/Java/JSON/C++/Termux/explorer
  hakakses.py         diagnostik root/UEFI/APK, eksekusi privileged dengan izin
branding/             wordmark, ikon, dan spesifikasi identitas visual Monday
antarmuka/            server web + avatar 3D, cover kantor, chat mengambang, pairing
android/              proyek & APK WebView (pairing + JobScheduler)
scripts/              peluncur CLI/server/laptop/PC + pemasang Oracle + shortcut desktop
deploy/oracle/        unit systemd & konfigurasi nginx untuk Always Free
dokumen/              panduan laptop, Oracle, ekosistem, kemampuan & penyamaran
contoh/               dokumen contoh untuk dicoba
tests/                128 tes otomatis (isolated HOME)
```

## Mode online

Default **lokal**. Nyalakan dengan `mode online` / `--online`, matikan dengan `mode lokal`. Tanpa API key pun `cari web` dan `wiki` memakai DuckDuckGo/Wikipedia. Saat aktif, pertanyaan umum: LLM → web → jawaban lokal.

```bash
export GROQ_API_KEY=gsk_...     # atau OPENAI/OPENROUTER/GEMINI/MISTRAL/PERPLEXITY_API_KEY
export AI_ASSISTEN_API_KEY=...  # generik
export AI_ASSISTEN_BASE_URL=https://api.openai.com/v1
export AI_ASSISTEN_MODEL=gpt-4o-mini
```

## Data & keamanan

- Data, konfigurasi, dan env var: `~/.ai_assisten/data/`.
- File hasil relatif: `~/.ai_assisten/workspace/` (proyek, aplikasi, sistem, prompts, laporan, ringkasan).
- Tugas disimpan per grup di `~/.ai_assisten/data/tugas/<grup>/tasks.json`; `data.json` tetap menjadi indeks ringkas.
- `akses_sistem = true` (default); matikan dengan `atur akses_sistem false`.
- Edit file menampilkan diff + backup `.bak.<timestamp>` (`atur backup_edit false` untuk mematikan).
- Filesystem virtual (`/proc`, `/sys`, `/dev`) selalu ditolak.
- Origin/Host divalidasi; CORS wildcard hanya untuk `/api/pairing*`. Nama perangkat dan detail izin lolos escape HTML sebelum tampil di UI.
- Auto-izin dari permintaan web bersifat per-request; tidak mengubah aturan global. Env var tersimpan secara atomik dan file rusak dipindah ke `.json.rusak`.
- Kode pairing dibandingkan konstan-waktu dengan pembatasan percobaan; token tidak dikirim lewat URL pada APK.
- Kalkulator hanya menerima angka/operator tertentu; tidak mengeksekusi kode Python.

## Kualitas kode

Konfigurasi Trunk ada di `.trunk/trunk.yaml` (Black, isort, Ruff, ShellCheck, shfmt, Prettier, markdownlint, yamllint). Jalankan sebelum commit:

```bash
trunk fmt            # rapikan format
trunk check          # periksa lint
```

Versi tool dikunci di konfigurasi dan diunduh otomatis oleh Trunk saat perintah pertama dijalankan. GitHub Actions (`.github/workflows/trunk-check.yaml`) menjalankan dua job pada push dan pull request ke `main`: **`tests`** (Python 3.11 + 3.12: `compileall`, `bash -n`, dan 128 unittest tanpa dependency) serta **`trunk-check`** (`trunk-io/trunk-action@v1`). Kredensial tidak disimpan di repo; bila memakai fitur Trunk berbayar, daftarkan secret repository `TRUNK_API_KEY`.

## Catatan

Inti tanya-jawab lokal berbasis aturan, bukan model bahasa besar. Generator juga memakai template lokal yang bisa langsung dikoreksi. Untuk jawaban generatif, aktifkan mode online dan pasang API key.
