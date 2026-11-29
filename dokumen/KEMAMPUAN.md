# Kemampuan lanjutan Monday

Modul `core/kemampuan.py` (v0.6.0) menambahkan kemampuan yang diminta pengguna tanpa mengubah perilaku lama. Semua hasil berupa **file nyata**, berjalan lokal tanpa API key, dan setiap aksi yang mengubah keadaan melewati konfirmasi/izin.

## Penyimpanan

| Jenis data          | Lokasi                                                                |
| ------------------- | --------------------------------------------------------------------- |
| State ringkas       | `~/.ai_assisten/data/kemampuan.json`                                  |
| Catatan & pelajaran | `~/.ai_assisten/workspace/kemampuan/catatan/`                         |
| Lampiran            | `~/.ai_assisten/workspace/kemampuan/lampiran/{dokumen,gambar,video}/` |
| Riset & rujukan     | `~/.ai_assisten/workspace/kemampuan/riset/`, `analisis/`              |
| Ringkasan           | `~/.ai_assisten/workspace/kemampuan/ringkasan/`                       |
| Daftar pertanyaan   | `~/.ai_assisten/workspace/kemampuan/pertanyaan/`                      |
| Jaringan            | `~/.ai_assisten/workspace/kemampuan/jaringan/`                        |
| Laporan & karantina | `~/.ai_assisten/workspace/kemampuan/keamanan/`                        |
| Backup & draf aman  | `~/.ai_assisten/workspace/kemampuan/keamanan/{backup,draf}/`          |

State ditulis atomik lewat `storage.simpan_json`. Riwayat 150 aksi terakhir ada di field `riwayat` pada `kemampuan.json`.

## Izin

Jenis izin baru di `core/izin.py`:

| Aksi           | Label                                  | Risiko | Awal    |
| -------------- | -------------------------------------- | ------ | ------- |
| `lampiran`     | Menyimpan lampiran chat                | tinggi | `tanya` |
| `pembelajaran` | Menyimpan/melupakan pelajaran          | sedang | `tanya` |
| `dokumen`      | Menulis catatan, ringkasan, atau riset | tinggi | `tanya` |
| `keamanan`     | Mengubah antivirus/adsblock            | tinggi | `tanya` |

Jenis lama (`koneksi`, `baca_file`, `suara`, dst.) tetap dipakai. Auto-izin dari web (`auto: true`) berlaku **per permintaan** dan tidak mengubah aturan global.

## Perintah

```text
kemampuan                              # status semua fitur di bawah

# Suara
bicara <teks>                          # jawab dengan suara wanita id-ID ~175 wpm
suara                                  # status backend STT/TTS
deteksi suara                          # ukur level mikrofon (arecord) + status backend
dengarkan suara / perintah suara       # dengar satu ucapan, buang wake word "Monday"

# Lampiran chat
# tombol 📎 di UI: pilih dokumen/gambar/video, lalu tekan Kirim
lampiran / daftar lampiran             # daftar lampiran tersimpan
baca lampiran <nama>                   # baca isi lampiran dokumen

# Pencarian
cari data <kata>                       # workspace + dokumen + web (fallback lokal)
cari perangkat [alamat|CIDR]           # pindai port HTTP/8765 pada target
cari jaringan 192.168.1.0/24
hubungkan jaringan http://alamat:8765  # uji + simpan target (butuh izin koneksi)
jaringan                               # target & hasil pindai terakhir

# Pembelajaran & dokumen
pelajari <perintah>                    # simpan perintah, dipakai untuk saran
pelajaran / lupa pelajaran <nama>
catat <judul>: <isi>                   # tulis catatan/dokumen
baca catatan <nama> / daftar dokumen
ringkas dokumen <nama>                 # ringkas lampiran/catatan ke file
ringkas rapat [dari <naskah>]          # dari naskah atau ucapan langsung

# Pertanyaan, riset, analisis
daftar pertanyaan <topik>
riset <topik>                          # lokal + web + rujukan + pertanyaan lanjutan
dasar hukum <topik>                    # rujukan resmi + referensi lokal
rekomendasi <topik> / kritik <topik> / saran <topik>

# Keamanan
antivirus pindai [folder]              # heuristik lokal, hasil selalu jadi laporan
antivirus status
antivirus karantina <file>
antivirus pulihkan <file>
antivirus aktif true|false
adsblock                               # status domain & jumlah URL ditolak
adsblock tambah <domain>
adsblock hapus <domain>
adsblock aktif true|false
status keamanan                        # antivirus + adsblock
/SCAN VIRUS                            # heuristik + karantina otomatis + backup
/BLOKIR IKLAN                          # aktifkan adsblock terkuat
/CEK KEAMANAN                          # status, IP diblokir, insiden hari ini
/KARANTINA - <file>                    # karantina manual dengan backup
/BUKA BLOKIR - <situs>                 # butuh YA BUKA BLOKIR
/LAPORAN KEAMANAN                      # laporan PDF siap baca
```

Versi 0.6.0 menambah deteksi perilaku (ekstensi ganda, makro Office, pola
shell/PowerShell/ransomware, isi ZIP/RAR), backup sebelum karantina, definisi
harian offline, log insiden dengan IP yang diblokir, dan draf peringatan
WhatsApp. Monday hanya bertahan: tidak menyerang balik, tidak mengubah firewall
sistem, dan tidak mengirim pesan tanpa konektor/konfirmasi.

Daftar ini juga tampil lewat `bantuan` dan `tools kemampuan`. Eksekusi tetap lewat handler `Otak`; registry hanya metadata.

## Antarmuka web

- Tombol **🎤** memakai Web Speech API browser (`id-ID`).
- Tombol **🎙️** memanggil `/api/suara/perintah` untuk mikrofon server/Termux; hasil "Terdengar: …" dimasukkan ke input chat.
- Tombol **🔊** membacakan jawaban terakhir; dengan **Auto-izin** aktif, jawaban dibacakan otomatis.
- Tombol **📎** dalam form chat menerima dokumen, gambar, dan video (maksimal 8 file per kirim, 15 MB per file). File dikirim sebagai base64 ke `/api/lampiran`, lalu pratinjau dan konfirmasi tampil sebelum disimpan.
- Tombol **🛡️** menampilkan status antivirus/adsblock dari `/api/kemampuan` dan aksi cepat `antivirus pindai`, `antivirus status`, `adsblock`.

## API

Semua endpoint memakai token `X-Monday-Token` (atau `?token=`) seperti `/api/chat`. Klien jaringan harus melakukan pairing kecuali memakai token utama; `127.0.0.1`/`localhost` dianggap lokal.

```bash
# Status kemampuan
curl -H 'X-Monday-Token: <token>' http://127.0.0.1:8765/api/kemampuan

# Lampirkan file (base64, batas body 20 MB)
curl -H 'X-Monday-Token: <token>' -H 'Content-Type: application/json' \
  -d '{"nama":"notulen.pdf","isi":"<base64>","tipe":"application/pdf",
       "mimetype":"application/pdf","auto":true}' \
  http://127.0.0.1:8765/api/lampiran

# Perintah suara lewat mikrofon server (butuh backend STT)
curl -X POST -H 'X-Monday-Token: <token>' -H 'Content-Type: application/json' \
  -d '{"auto":true}' http://127.0.0.1:8765/api/suara/perintah
```

CORS wildcard tetap hanya untuk `/api/pairing*`; endpoint baru memakai aturan Origin/Host yang sama dengan endpoint lama. Pindai jaringan hanya boleh pada target yang sah (`hostname`, IPv4/CIDR) dan dibatasi 32 host pertama untuk CIDR. Antivirus hanya memindai dalam workspace Monday dan menolak path di luar workspace.

## Batasan

- Pencarian web memakai DuckDuckGo/Wikipedia gratis dengan timeout singkat. Bila gagal, hasil lokal tetap ditampilkan dan tidak ada API key yang diwajibkan.
- `dasar_hukum` hanya mengumpulkan rujukan untuk diverifikasi; bukan nasihat hukum.
- Antivirus adalah pemeriksa heuristik berbasis pola (string uji EICAR, pipeline unduhan ke shell, reverse shell, dll.), bukan pengganti antivirus sistem.
- Adsblock memblokir domain iklan/analitik pada daftar yang diverifikasi saat pencarian web dan koneksi keluar; daftar bisa diubah lewat perintah dengan izin.
- Deteksi suara mengukur RMS dari rekaman `arecord` singkat bila tersedia; backend STT lain dilaporkan "siap" tanpa pengukuran level.
