# Laporan UEFI/BIOS — Monday 0.7.0

Waktu pemeriksaan: 2026-11-29T02:29:46 UTC  
Mode: read-only (tidak ada variabel EFI yang ditulis).

## Hasil

- Mode boot: BIOS/legacy.
- Secure Boot: tidak relevan pada mode BIOS.
- Firmware: tidak tersedia (`dmidecode` tidak dapat dibaca; sysfs kosong pada lingkungan ini).

## Batasan

Pemeriksaan ini hanya membaca status. Monday tidak melakukan rooting, unlock bootloader, OTA, perubahan firmware/UEFI, atau penulisan variabel EFI. Perintah privileged hanya berjalan dengan izin eksplisit bila `sudo`/`su` tersedia.

Perintah pengulangan:

```text
uefi
periksa akses
```
