# Hak akses, UEFI, dan uji APK

Modul `core/hakakses.py` (v0.7.0) menyediakan diagnostik akses superuser/root, pemeriksaan UEFI/Secure Boot, dan uji statis APK. Semua hasil ditulis sebagai laporan nyata dan state ringkas.

## Batasan keamanan

Modul ini sengaja **tidak**:

- melakukan rooting, memberi akses root, atau unlock bootloader;
- melakukan flash firmware/OTA atau mengganti partisi sistem;
- menulis variabel EFI/UEFI (`efivar`, `bcfg`, dan sejenisnya);
- menjalankan perintah dengan meta shell (`;`, `&`, `|`, `>`, `<`, `$(`, backtick);
- menghindari CAPTCHA, pembatasan, atau lisensi apa pun.

`status`, `ringkasan_api`, `periksa`, dan `uefi` bersifat **read-only** dan tidak meminta izin. Uji APK dan `jalankan` meminta izin `hakakses` lewat `izin.minta("hakakses", detail, perangkat="laptop")`, atau `konfirmasi(detail)` bila sistem izin tidak tersedia. Hak elevated (`sudo`/`su`) hanya dipakai bila sudah tersedia di perangkat dan disetujui **per aksi**. Perintah berbahaya ditolak lebih dulu, sebelum izin diminta.

## Penyimpanan

| Jenis               | Lokasi                                       |
| ------------------- | -------------------------------------------- |
| State ringkas       | `~/.ai_assisten/data/hakakses.json`          |
| Laporan pemeriksaan | `~/.ai_assisten/workspace/hakakses/laporan/` |
| Salinan APK ujian   | `~/.ai_assisten/workspace/hakakses/apk/`     |

State ditulis atomik memakai `storage.simpan_json`. Riwayat 100 aksi terakhir, 20 uji APK terakhir, dan 50 eksekusi terakhir tersimpan di state.

## API ringkas

| Metode                                 | Fungsi                                                                                                                                                  |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `status()`                             | Ringkasan modus, izin, jumlah uji/eksekusi, dan batasan                                                                                                 |
| `ringkasan_api()`                      | Versi dan ringkasan untuk dipetakan ke endpoint JSON                                                                                                    |
| `periksa()`                            | `id -u`, `whoami`, `uname -a`, `command -v sudo/su`, `adb`/`fastboot devices`, `getprop`, `dmidecode`, `fwupdmgr`, `bootctl`, `lsblk` (timeout 5 detik) |
| `uefi()`                               | Mode EFI/BIOS, Secure Boot dari sysfs/efivar, vendor dan versi firmware                                                                                 |
| `apk(apk_path="")`                     | Uji statis APK: ZIP/CRC, manifest biner atau `aapt`, `apksigner`, SHA-256                                                                               |
| `jalankan(perintah, privileged=False)` | Perintah `shell=False` dengan daftar arg, timeout 30 detik, audit                                                                                       |

Bila `apk_path` kosong, modul mencoba `android/monday.apk` di akar proyek. Alat yang tidak tersedia dilaporkan dengan ramah, bukan dianggap kesalahan.

## Perintah CLI (sudah dipetakan di `brain.py` dan `/api/v07`)

```text
hakakses                    status modul hak akses
periksa akses               pemeriksaan sistem read-only
uefi                        mode boot, Secure Boot, firmware
uji apk [path]              uji statis APK (tanpa path → android/monday.apk)
jalankan root <perintah>    jalankan perintah dengan sudo/su (izin per aksi)
```

`izin.py` memuat aksi `hakakses` dengan risiko tinggi dan kebijakan `tanya`; `tools_registry.py` mendaftarkan tool hak akses sebagai metadata, eksekusi tetap lewat handler `Otak`.
