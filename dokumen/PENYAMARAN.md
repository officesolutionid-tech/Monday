# Penyamaran & privasi lokal Monday

Modul `core/penyamaran.py` (v0.7.0) menyediakan **penyamaran tampilan**, **vault terenkripsi**, dan **pembersihan jejak** pada perangkat/application Monday sendiri. Tujuannya: chat tidak terlihat saat layar dilihat orang lain, serta jejak pencarian/percakapan lokal bisa dihapus.

## Yang tidak dilakukan

Fitur ini sengaja **tidak**:

- mengganti User-Agent, memutar fingerprint, atau menyamar sebagai perangkat lain;
- menghindari `robots.txt`, deteksi bot, CAPTCHA, atau pembatasan situs;
- merekam/mengawasi perangkat, lokasi, atau percakapan pihak lain tanpa izin mereka.

Pencarian web tetap memakai aturan dan identitas yang sama seperti sebelumnya di `core/online.py`. Mode ini hanya mengubah **tampilan lokal** dan **data lokal Monday**.

## Penyimpanan

| Jenis                    | Lokasi                                          |
| ------------------------ | ----------------------------------------------- |
| State ringkas            | `~/.ai_assisten/data/penyamaran.json`           |
| Laporan perubahan        | `~/.ai_assisten/workspace/penyamaran/laporan/`  |
| File jejak (dibersihkan) | `~/.ai_assisten/workspace/penyamaran/jejak/`    |
| Peluncur samar           | `~/.ai_assisten/workspace/penyamaran/peluncur/` |
| Vault terenkripsi        | `~/.ai_assisten/workspace/penyamaran/vault/`    |

Semua penulisan state memakai `storage.simpan_json` (atomik). Riwayat 100 aksi terakhir tersimpan di field `riwayat`; PIN **tidak pernah** ditulis ke state, laporan, maupun riwayat.

## Izin

Jenis izin baru: `penyamaran` — risiko `tinggi`, kebijakan awal `tanya` (`core/izin.py`). Setiap perubahan mode, PIN, nama, preferensi, dan pembersihan jejak wajib melewati izin. Auto-izin (`-y` / checkbox **Auto-izin** / `"auto": true`) berlaku **per permintaan**, bukan mengubah aturan global.

Membuka chat dengan PIN tidak meminta izin karena hanya membuka tampilan, bukan mengubah data.

## Perintah CLI

```text
penyamaran / privasi / mode spy       status lengkap
penyamaran aktif [PIN]                sembunyikan chat + matikan riwayat saat aktif
penyamaran mati [PIN]                 matikan mode; hapus jejak bila bersih_jejak aktif
atur pin 1234                         pasang/ganti PIN (4–12 digit)
hapus pin                             hapus PIN
buka chat 1234                        buka chat yang terkunci
sembunyikan chat                      sembunyikan panel sekarang
tampilkan chat [PIN]                  tampilkan panel sekarang
bersihkan jejak                       hapus file jejak + riwayat chat lokal
nama samar Catatan                    ganti nama tab + buat peluncur desktop
penyamaran riwayat mati               jangan tulis riwayat chat saat mode aktif
penyamaran riwayat aktif              tulis riwayat chat seperti semula
penyamaran biometrik true             aktifkan tombol biometrik di UI
penyamaran bersih true                hapus jejak otomatis saat mode dimatikan
vault daftar                          daftar item tersamar
vault simpan Catatan isi rahasia      simpan terenkripsi dengan PIN vault
vault buka Catatan 1234               baca isi vault dengan PIN
vault hapus Catatan                   hapus vault setelah izin
rar aman 1234                         arsipkan folder vault dengan kata sandi
```

Contoh lewat registry: `tool penyamaran`, `tool penyamaran_aktif`, `tool atur_pin 1234`, `tool buka_chat 1234`, `tool bersihkan_jejak`, `tool nama_samar Catatan`.

## Antarmuka web

- Tombol **🕶️** di bawah avatar membuka panel penyamaran; `Ctrl+Alt+M` juga membukanya.
- Saat chat terkunci, tombol berubah menjadi **🔒** dan panel chat/restore disembunyikan lewat kelas `body.samar`.
- Judul tab dan favicon diganti mengikuti `nama_tampil` saat mode aktif dan nama bukan `Monday`. Nama pada avatar juga diganti.
- **🔓 Buka** mengirim PIN ke `/api/penyamaran`.
- **👆 Biometrik perangkat** memakai WebAuthn/authenticator browser (`userVerification: "required"`). Ini adalah **kenyamanan lokal** untuk menampilkan chat; PIN tetap diperlukan untuk mengubah keadaan dan perubahan tidak dikirim ke server.
- Tombol **Riwayat chat** dan **Biometrik** mengubah preferensi; tombol aksi lain menjalankan mode, PIN, nama, dan pembersihan jejak.

PIN disimpan sebagai hash PBKDF2-HMAC-SHA256 (200.000 putaran) dengan garam acak 16 byte, dibandingkan memakai `hmac.compare_digest`. Lima kegagalan berturut-turut mengunci percobaan selama 60 detik.

## Vault tersamar & arsip

Vault menyimpan teks sebagai file bernama generik (`catatan-<hash>.vlt`) di folder `workspace/penyamaran/vault/`. Isi dienkripsi dengan kunci turunan PIN (PBKDF2-HMAC-SHA256, 200.000 putaran, `dklen=64`), aliran kunci HMAC-SHA256, dan tag HMAC encrypt-then-MAC. PIN salah atau file rusak ditolak; tidak ada plaintext yang ditulis ke laporan.

Perintah `rar aman <PIN>` mencoba membuat **RAR5 terenkripsi** bila paket Python `rars` tersedia. Bila tidak tersedia, Monday membuat arsip `tar.gz` terenkripsi berekstensi `.vlt` sebagai fallback yang tetap bisa dibuka dengan PIN yang sama. Kata sandi tidak pernah disimpan di state maupun laporan.

Ini adalah **penyimpanan tersamar pada perangkat sendiri**, bukan sistem stealth: tidak ada autostart, tidak ada penyembunyian dari pemilik perangkat, dan tidak ada pengiriman otomatis ke pihak lain.

## API

Semua endpoint memakai token `X-Monday-Token` (atau `?token=`) seperti `/api/chat`. Klien jaringan wajib pairing; `127.0.0.1`/`localhost` dianggap lokal. CORS wildcard **tetap hanya** untuk `/api/pairing*`.

```bash
# Status
curl -H 'X-Monday-Token: <token>' http://127.0.0.1:8765/api/penyamaran

# Buka chat (tidak butuh izin, hanya PIN)
curl -X POST -H 'X-Monday-Token: <token>' -H 'Content-Type: application/json' \
  -d '{"aksi":"buka","pin":"1234"}' http://127.0.0.1:8765/api/penyamaran

# Aktifkan mode (auto-izin per permintaan)
curl -X POST -H 'X-Monday-Token: <token>' -H 'Content-Type: application/json' \
  -d '{"aksi":"aktif","auto":true}' http://127.0.0.1:8765/api/penyamaran

# Aksi lain: mati, atur_pin, hapus_pin, sembunyi, tampil, bersih, nama, atur
curl -X POST -H 'X-Monday-Token: <token>' -H 'Content-Type: application/json' \
  -d '{"aksi":"atur","pengaturan":"riwayat","nilai":true,"auto":true}' \
  http://127.0.0.1:8765/api/penyamaran

# Vault & arsip tersamar lewat endpoint agregat v0.7.0
curl -X POST -H 'X-Monday-Token: <token>' -H 'Content-Type: application/json' \
  -d '{"modul":"penyamaran","aksi":"vault_simpan","nama":"Rahasia","isi":"isi rahasia","pin":"1234","auto":true}' \
  http://127.0.0.1:8765/api/v07

# Aksi vault lain: vault_daftar, vault_buka, vault_hapus, rar_aman
```

Field `pengaturan` yang diterima: `riwayat` (nilai `true` berarti `riwayat_dimatikan = true`), `bersih`, `biometrik`.

## Catatan

- Mode aktif membekukan penulisan riwayat chat (`Otak._tanggapi` melewati `ManajerTugas.simpan_riwayat`). Perintah yang mengandung PIN tetap disamarkan bila riwayat diaktifkan kembali.
- `bersihkan jejak` hanya menghapus `workspace/penyamaran/jejak/`, `data/riwayat-pencarian.json` (bila ada), dan `riwayat` chat. Tidak ada file workspace lain yang dihapus.
- `nama samar` menghasilkan file `.desktop`; pemasangannya ke `~/.local/share/applications` dilakukan manual oleh pengguna. Nama launcher Android tidak diubah karena APK tidak dibangun ulang.
- Laporan mode/PIN/nama/pembersihan selalu ditulis ke `workspace/penyamaran/laporan/` sehingga perubahan bisa ditelusuri.
