# Identitas & Nomor (Monday)

Modul `core/identitas.py` menyediakan pencarian identitas nomortelepon **setara TrueCaller-Pro secara lokal**: data berasal dari berkas kontak/log milik pengguna sendiri, dengan pencarian web sebagai tambahan **opsional**. Modul ini **bukan TrueCaller resmi**, tidak menyertakan basis data atau lisensi TrueCaller, dan tidak menyamar menjadi situs lain.

Semua hasil berupa file nyata. State ringkas ditulis atomik memakai `storage.simpan_json`. Tidak ada paket pihak ketiga yang diperlukan.

## 1. Penyimpanan

| Jenis                          | Lokasi                                        |
| ------------------------------ | --------------------------------------------- |
| State atomik                   | `~/.ai_assisten/data/identitas.json`          |
| Salinan kontak + indeks        | `~/.ai_assisten/workspace/identitas/kontak/`  |
| Salinan log panggilan + indeks | `~/.ai_assisten/workspace/identitas/log/`     |
| Laporan pencarian & aliran     | `~/.ai_assisten/workspace/identitas/hasil/`   |
| Unduhan GitHub publik + cache  | `~/.ai_assisten/workspace/identitas/github/`  |
| Laporan tambahan               | `~/.ai_assisten/workspace/identitas/laporan/` |

Setiap path divalidasi: `..`, path absolut di luar workspace, dan symlink yang keluar dari akar ditolak dengan pesan ramai. Indeks `kontak/indeks.json` dan `log/indeks.json` **tidak menyimpan nomor lengkap**, cukup 4 digit terakhir + hash. Salinan berkas asli tetap disimpan apa adanya di `kontak/` atau `log/`.

## 2. Izin

Aksi yang mengubah keadaan atau keluar ke jaringan wajib izin eksplisit lewat `izin.minta("identitas", detail, perangkat="laptop")`. Bila objek izin tidak tersedia, konfirmasi dipakai:

- `impor kontak <path>` — izin sebelum menyalin/mengindeks berkas.
- `impor log <path>` — izin sebelum menyalin/mengindeks log.
- `cari online <angka>` — izin **sebelum** nomor dikirim ke web; detail izin hanya menampilkan 4 digit terakhir + hash.
- `github <repo> <jalur>` — izin sebelum mengunduh dari GitHub.
- `aliran <topik>` — izin sebelum menggabungkan web, perangkat, dan jaringan.

`cari nomor <angka>` murni membaca indeks lokal: **tanpa izin, tanpa jaringan**.

## 3. Perintah CLI (sudah dipetakan di `brain.py` dan `/api/v07`)

```text
identitas                       # status versi, jumlah data, dan batasan
impor kontak <path>             # VCF/CSV/JSON → kontak/ + indeks.json
impor log <path>                # JSON/CSV/XML log panggilan → log/ + indeks.json
cari nomor <angka>              # offline dari kontak/log, maksimal 10 hasil
cari online <angka>             # setelah izin, laporan ke hasil/cari-*.md
github <repo> <jalur>           # unduh raw file GitHub publik + fallback cache
aliran <topik>                  # laporan bertahap ke hasil/aliran-*.md
```

Contoh:

```text
identitas
impor kontak kontak/klien.vcf
impor log log/panggilan.csv
cari nomor 081234567890
cari online 081234567890
github octocat/Hello-World README.md
aliran pembaruan perangkat kantor
```

## 4. API Python

```python
from pathlib import Path
from core.identitas import Identitas, VERSI_IDENTITAS

modul = Identitas(
    Path.home() / ".ai_assisten" / "workspace",
    konfirmasi=lambda detail: True,
    izin=manajer_izin,     # opsional; memakai izin.minta("identitas", ...)
    online=sumber_online,  # opsional; cari_web() untuk mode online
    kemampuan=kemampuan,   # opsional; data jaringan & perangkat
    perangkat=manajer_perangkat,  # opsional; daftar perangkat lokal
)

modul.status()             # str
modul.ringkasan_api()      # dict pemetaan perintah → metode
modul.impor_kontak(path)   # str
modul.impor_log(path)      # str
modul.cari("081234567890") # str, offline
modul.cari_online("081234567890")  # str, butuh izin
modul.github("owner/repo", "README.md")  # str, butuh izin
modul.aliran("topik")      # str, butuh izin
```

`ringkasan_api()` mengembalikan kunci `identitas`, `impor kontak`, `impor log`, `cari nomor`, `cari online`, `github`, dan `aliran`, beserta versi, aturan izin, dan daftar batasan.

## 5. Aliran dan laporan

`aliran(topik)` menulis `hasil/aliran-*.md` secara **bertahap** (empat tahap):

1. Hasil web dari modul `online` (`cari_web`) beserta nama sumber.
2. Data perangkat dari `perangkat` atau `kemampuan.perangkat` (token disamarkan).
3. Jaringan dari `kemampuan.jaringan_daftar()` atau state jaringan lokal.
4. Sumber dan batasan.

Bila modul opsional tidak ada, aliran tetap selesai offline dengan catatan "tidak tersedia"—tidak ada exception mentah. Unduhan GitHub memakai `urllib` dengan timeout singkat dan ref `HEAD`, `main`, lalu `master`; bila gagal, modul memakai salinan cache lokal di `github/` bila tersedia.

## 6. Batasan

- Ini **bukan TrueCaller resmi** dan tidak memakai lisensi atau data TrueCaller.
- **Tidak menyamar** ke situs mana pun; tidak ada User-Agent atau identitas palsu.
- **Tidak mengirim data pihak lain tanpa izin**; izin online diminta lebih dulu.
- **Tidak menyimpan nomor lengkap** di laporan atau state—hanya 4 digit terakhir + hash.
- Hasil web belum diverifikasi; periksa kembali ke sumber resmi sebelum dipakai.
- Pencarian jaringan hanya memakai data yang sudah ada di sesi/kemampuan lokal.
