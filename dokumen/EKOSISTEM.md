# Ekosistem Monday

Dokumen ini menjelaskan cara Monday berhubungan dengan aplikasi lain, menulis prompt, mengembangkan data/sistem, dan menyimpan atau menghapus hasilnya. Semua aksi yang mengubah keadaan **wajib dikonfirmasi**; tanpa API key pun hasilnya tetap berupa file nyata.

## 1. Konektor aplikasi lain

Dua jenis konektor tersedia:

| Jenis  | Cara kerja                                                         | Contoh                                 |
| ------ | ------------------------------------------------------------------ | -------------------------------------- |
| `file` | Monday menulis JSON ke `~/.ai_assisten/workspace/ekosistem/inbox/` | aplikasi lain memantau folder tersebut |
| `http` | Monday mengirim POST JSON + header `X-Monday-Token`                | webhook/service lain                   |

```text
hubungkan aplikasi kasir file /tmp/kasir-inbox
hubungkan notifikasi http https://contoh.test/hook
konektor
kirim ke aplikasi kasir: stok habis
putus konektor aplikasi kasir
```

Aplikasi eksternal juga bisa mengirim perintah ke Monday lewat HTTP:

```bash
curl -X POST http://127.0.0.1:8765/api/konektor \
  -H 'Content-Type: application/json' \
  -H 'X-Monday-Token: TOKEN_MASTER' \
  -d '{"nama":"aplikasi kasir","pesan":"tambah tugas cek stok besok jam 8"}'
```

Endpoint ini memakai aturan token yang sama dengan `/api/chat`: klien jaringan wajib token; `127.0.0.1`/`localhost` dianggap lokal. CORS wildcard tetap hanya untuk `/api/pairing*`.

## 2. Penulis prompt CLI

```text
tulis prompt reviewer kode: Kamu adalah reviewer. Periksa {{tugas}} dengan konteks {{konteks}}.
daftar prompt
pakai prompt reviewer kode periksa modul pembayaran
hapus prompt reviewer kode
```

Variabel `{{tugas}}` dan `{{konteks}}` diganti saat prompt dipakai. Hasil pengisian ditulis ke `workspace/ekosistem/prompts/hasil/`—bukan hanya tampil di layar.

## 3. Pengembangan data & sistem (dengan konfirmasi)

```text
rancang data kontak field nama:teks, telepon:teks, aktif:bool
pratinjau data kontak field nama:teks
kembangkan sistem absensi modul inti, laporan
hapus data kontak
```

Perintah `rancang data` menghasilkan folder `workspace/ekosistem/data/<grup>/` berisi:

- `schema.json` — definisi field dan tipe,
- `contoh.json` — contoh satu baris,
- `kelola.py` — CRUD lokal berbasis stdlib (`tambah`, `lihat`, `hapus`),
- `README.md` — petunjuk pemakaian.

`kembangkan sistem` menghasilkan `config.json`, `jalankan.py`, dan `README.md` di `workspace/ekosistem/sistem/<nama>/`. `pratinjau` hanya menampilkan rencana file tanpa menulis.

## 4. Simpan, hapus, update, upgrade

```text
simpan                  # snapshot state + daftar file ke workspace/ekosistem/snapshot/
simpanan                # lewat registry tools
ekosistem               # versi, jumlah konektor/prompt/data/sistem
hapus prompt <nama>
hapus konektor <nama>
hapus data <nama>
hapus sistem <nama>
cek update / update / upgrade      # paket sistem (AlatKerja)
update pip nama_paket              # paket Python
```

File snapshot berisi daftar semua file ekosistem pada saat itu, sehingga perubahan bisa ditelusuri. Riwayat 100 aksi terakhir tersimpan di `~/.ai_assisten/data/ekosistem.json`.

## 5. Seluruh tools AI

Registry tools adalah satu daftar resmi yang dipakai CLI, web, dan APK:

```text
tools                  # semua tool + kategori
tools ekosistem        # filter kategori baru
tool konektor
tool prompt daftar prompt
tool rancang_data kontak field nama:teks
tool ekosistem
```

Tool hanya berisi metadata; eksekusi tetap lewat handler `Otak` supaya alur izin, konfirmasi, dan riwayat tidak terlewati. Sistem AI (Claude, DeepSeek, Grok, Meta, Canva, Kimi K3, Qwen3, AIpreneur, Chatbot, Video, Summary, Gemini, Mistral, Mermaid, Perplexity) tetap tersedia lewat `sistem ai`, `pakai ai <nama>`, dan `perplexity <topik>`.

## 6. Antarmuka avatar & chat

Antarmuka web kini menampilkan:

- **Cover** ruang kantor dengan wanita duduk di depan laptop (`/cover.svg`, vektor).
- **Kerangka manusia 3D** berupa wireframe yang berputar dan bisa diputar dengan geser/`drag` (`#tubuh3d`).
- **Suara wanita** memakai Web Speech API dengan `lang=id-ID`, `rate=1.1` (±175 kata/menit), `pitch=1.05`; fallback ke backend `espeak-ng` female rate 175 lewat `/api/suara`.
- **Chat mengambang** di sudut kanan bawah dengan tombol minimize `−` dan tombol `💬 Chat` untuk memulihkan.

Pairing APK, izin per tindakan, dan pemilihan sistem AI tetap tersedia lewat tombol di bawah avatar.

## 7. Kemampuan lanjutan

Fitur suara penuh, lampiran chat, pencarian data, jaringan, pembelajaran, riset, dan keamanan ada di modul `core/kemampuan.py`. Panduan lengkap, alur izin, dan contoh API-nya ada di **`dokumen/KEMAMPUAN.md`**.

## 8. Penyamaran & privasi lokal

Modul `core/penyamaran.py` menyembunyikan chat dengan PIN, mengganti nama tampilan, mematikan riwayat, dan membersihkan jejak pada perangkat sendiri. Fitur ini **bukan** anti-deteksi web dan **bukan** pengawasan pihak lain. Panduan lengkap ada di **`dokumen/PENYAMARAN.md`**.

## 9. Identitas & Nomor

`core/identitas.py` mencari nomor dari kontak/log milik pengguna sendiri (offline) dan, setelah izin eksplisit, dari web atau GitHub publik. Ini **bukan TrueCaller resmi/Pro**, tidak menyertakan basis data pihak ketiga, dan tidak mengirim data diam-diam. Panduan: **`dokumen/IDENTITAS.md`**.

## 10. Ruang Kerja

`core/ruangkerja.py` menjalankan Python, Java, C++, JSON, Termux, dan explorer di workspace Monday. Semua eksekusi memakai argumen list, `shell=False`, timeout, dan izin per aksi. Panduan: **`dokumen/RUANGKERJA.md`**.

## 11. Hak Akses & Diagnostik

`core/hakakses.py` memeriksa uid/sudo/su, adb/fastboot, UEFI/Secure Boot, dan menguji APK secara statis. Perintah privileged hanya berjalan dengan izin eksplisit bila `sudo`/`su` tersedia; tidak ada rooting, unlock bootloader, OTA, atau perubahan firmware. Panduan: **`dokumen/HAKAKSES.md`**.
