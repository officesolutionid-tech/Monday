# Asisten Serbaguna — Monday v0.9.0

Modul `core/serbaguna.py` melengkapi Monday dari awal sampai selesai: membaca,
membuat, membangun, menulis, mengekspresikan, mengekstrak, memperbaiki,
menjalankan, menyimpan, mengunci, compile, membandingkan, dan mengetes.
Semua hasil berupa **file nyata** di `~/.ai_assisten/workspace/serbaguna`.
Tidak ada API key dan tidak ada dependency pihak ketiga.

## Alur kerja

| Alur            | Perintah                                                 | Hasil                                                                                            |
| --------------- | -------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| Membaca         | `serbaguna baca <path>`                                  | Seluruh isi dibaca, lalu dijelaskan dengan bahasa sederhana + laporan `.md`.                     |
| Membuat         | `serbaguna buat <jenis> <nama> [isi]`                    | File baru: teks, dokumen (DOCX), tabel (CSV/XLSX), gambar (SVG/PNG), kode, HTML, CSS, atau JSON. |
| Membangun       | `serbaguna bangun [jenis] <topik>`                       | Proyek aplikasi/website/sistem/alur kerja lewat `Pembangun` yang sudah ada.                      |
| Menulis         | `serbaguna tulis <jenis> <topik> [isi]`                  | Artikel, laporan, surat, panduan, cerita, atau caption.                                          |
| Mengekspresikan | `serbaguna ekspresikan <dari> ke <ke> <isi>`             | Teks → tabel, tabel → gambar, data → cerita, ide → contoh.                                       |
| Mengekstrak     | `serbaguna ekstrak <path> [fokus]`                       | Poin penting saja; baris kosong dan kalimat tidak relevan dibuang.                               |
| Memperbaiki     | `serbaguna perbaiki <path> [masalah]`                    | Hasil `-diperbaiki`, daftar perbaikan, dan diff.                                                 |
| Menjalankan     | `serbaguna jalankan <perintah>`                          | `shell=False`, cwd workspace, batas 30 detik, stdout/stderr dicatat.                             |
| Menyimpan       | `serbaguna simpan <kategori> <nama> <isi>`               | Masuk pustaka dengan format `[Tanggal] - [Kategori] - [Nama File] - [Ringkasan] - [Lokasi]`.     |
| Mengunci        | `serbaguna kunci <path>` / `serbaguna buka kunci <path>` | Mode `0444` dicatat; membuka kunci juga butuh konfirmasi.                                        |
| Compile         | `serbaguna compile <path> [final]`                       | Python/JSON/JS/Java/C++/shell; error disertai cara memperbaikinya.                               |
| Compare         | `serbaguna bandingkan <a> <b>`                           | Persamaan (%), unified diff, file lebih baru, dan heuristik lebih benar.                         |
| Mengetes        | `serbaguna uji <path>`                                   | Cek ada, bisa dibuka, validitas JSON/Python/ZIP/OOXML, ukuran, dan SHA-256.                      |
| Pustaka         | `pustaka [filter]`                                       | Daftar semua hasil tersimpan.                                                                    |
| Format          | `serbaguna format` / `format file`                       | Daftar format dan alternatif bila format tidak bisa dibuka.                                      |

## Semua format

- **Teks/kode:** TXT, MD, CSV, JSON, HTML, XML, SVG, Python, JavaScript, TypeScript, CSS, shell, Java, C/C++, Go, Rust, PHP, Ruby.
- **Dokumen:** PDF (memakai `pdftotext` bila ada), DOCX, XLSX, PPTX (dibaca via ZIP+XML), TXT, MD.
- **Gambar/video:** PNG, JPG, GIF, WebP, SVG; MP4, WebM, MOV, MKV (metadata via `ffprobe`).
- **Arsip:** ZIP (stdlib), RAR (`rars` atau `unrar`), 7z/TAR/GZ bila alat tersedia.

Bila ada format yang tidak bisa dibuka, modul menjelaskan **alasannya** dan
memberi **cara lain**, misalnya pasang `pdftotext`, `tesseract`, `unrar`, atau
ekstrak arsip dengan 7-Zip. Tidak ada tebakan isi visual tanpa OCR.

## Aturan konfirmasi krusial

Modul berhenti dan meminta konfirmasi/izin (`serbaguna`, risiko `tinggi`,
kebijakan `tanya`) sebelum:

- menimpa file lama atau entri pustaka;
- mengunci/membuka kunci file;
- menjalankan perintah berisiko (shell, sudo, package manager, jaringan, dll.);
- compile versi final yang menulis artefak;
- mengirim/mempublikasikan (modul hanya menyiapkan draf, tidak mengirim otomatis).

Perintah non-krusial langsung dijalankan. Semua aksi lewat handler `Otak`, jadi
riwayat dan mekanisme izin yang sama tetap dipakai.

## Aturan percakapan

`core/serbaguna.py` menyimpan waktu terakhir dan topik. Bila jeda lebih dari
24 jam, Monday bertanya: **"Ini pembahasan baru atau lanjut yang kemarin?"**
Jawab `baru` untuk memulai pembahasan baru atau `lanjut` untuk
melanjutkan. Topik yang berbeda juga bisa ditandai dengan `serbaguna percakapan baru`.

## Perintah slash lengkap (v0.9.0)

`core/perintah.py` memetakan semua perintah dari prompt final ke aksi nyata:

```text
/MULAI  /STOP  /MODE LATAR BELAKANG  /MODE VIDEO CALL  /MODE CHAT SAJA  /MODE SUARA
/JAWAB YA TOPIK  /JAWAB TIDAK TOPIK  /AGENDA YA  /AGENDA TIDAK
/AGENDA HARI INI  /AGENDA BESOK  /TAMBAH AGENDA  /UBAH AGENDA  /HAPUS AGENDA  /CEK AGENDA
/TELEPON PENTING  /TELEPON TELEGRAM  /CHAT AGENDA  /INGATKAN SAYA
/BACA FILE  /EKSTRAK DATA  /BUAT DOKUMEN  /PERBAIKI FILE  /COMPARE  /COMPILE  /TES FILE
/BUAT LAPORAN  /KONFIRMASI LAPORAN  /KIRIM LAPORAN
/BANGUN APLIKASI  /BUAT WEBSITE  /BUAT DESAIN  /UBAH BENTUK
/PELAJARI  /JALANKAN TUGAS  /KIRIM BUKTI  /KIRIM LINK  /CEK BUKTI
/SIMPAN  /KUNCI FILE  /BUKA KUNCI  /HAPUS FILE  /UPDATE LOKASI  /BAGIKAN LOKASI  /KIRIM FILE
/BARU  /LANJUT  /RINGKAS  /REKOMENDASI  /BANTUAN PERINTAH
/SCAN VIRUS  /BLOKIR IKLAN  /CEK KEAMANAN  /KARANTINA  /BUKA BLOKIR  /LAPORAN KEAMANAN
```

Kata kunci konfirmasi: `YA HAPUS` (2× untuk hapus file), `YA KIRIM`, `YA KUNCI`,
`YA JALANKAN`, `YA BAGIKAN`, `V2`, `TIMPA`. Jawab `Tidak` untuk membatalkan.

Setiap hari (WIB) perintah slash pertama memicu: **"Hari ini mau membahas
sesuatu?"** Jawab `/JAWAB YA TOPIK`, `/JAWAB TIDAK TOPIK`, `/AGENDA YA`, atau
`/AGENDA TIDAK`. Gate 24 jam tetap berlaku untuk percakapan biasa.

`/BUAT LAPORAN` menanyakan jenis/isi/tanggal; `/KONFIRMASI LAPORAN` membuat
**PDF nyata** dengan judul, tanggal, isi, dan ringkasan satu kalimat memakai
penulis PDF stdlib. `/JALANKAN TUGAS` memecah langkah dan menyimpan bukti;
`/CEK BUKTI` menampilkan log bukti. Kategori pustaka bertambah: `Agenda`.

Enam perintah keamanan memakai modul `core/kemampuan.py`: `/SCAN VIRUS` memindai
file dengan pola perilaku (termasuk isi ZIP/RAR dan ekstensi ganda), mencadangkan
lalu mengarantina temuan tinggi; `/BLOKIR IKLAN` mengaktifkan adsblock;
`/CEK KEAMANAN` menampilkan status, IP diblokir, dan insiden hari ini;
`/KARANTINA` memindahkan file dengan backup; `/BUKA BLOKIR` butuh `YA BUKA BLOKIR`;
`/LAPORAN KEAMANAN` menulis PDF nyata. Definisi diperbarui sekali sehari secara
offline. Semua aksi hanya bertahan: blokir, isolasi, dan catat bukti.

**Batas jujur:** tidak ada konektor WhatsApp/Telegram, GPS, atau wajah video
call. Perintah telepon/kirim/lokasi menyiapkan naskah dan draf, lalu meminta
kata kunci; tidak ada yang dikirim, ditelepon, atau dibagikan otomatis. Link
yang dibuat `/KIRIM LINK` adalah link lokal, bukan URL publik.

## Batasan

- Tidak mengubah perilaku perintah lama, `timeout_perintah = 0`, atau keystore Android.
- Tidak menulis file di luar workspace tanpa izin eksplisit.
- Tidak mengirim data ke pihak lain diam-diam.
- Tidak stealth, autostart, rooting, bypass lisensi, atau anti-deteksi web.
- Endpoint `/api/serbaguna` memakai token/Host/Origin yang sama dengan `/api/chat`;
  CORS wildcard tetap hanya untuk `/api/pairing*`.
