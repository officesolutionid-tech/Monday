# 🧰 Ruang Kerja Monday (Toolchain + Explorer)

Modul `core/ruangkerja.py` menyediakan toolchain lokal dan file explorer “Pro”
untuk Python, Java, C++, JSON, dan Termux. **Offline by default**, tanpa API
key, tanpa dependency pihak ketiga (cukup Python 3 standar).

## Batasan (penting)

- Hanya bekerja di workspace Monday: `~/.ai_assisten/workspace/ruangkerja/`.
- Tidak mengakses path sistem, tidak memakai `sudo`/`su`/root.
- Tidak install otomatis: alat yang belum ada harus dipasang manual.
- Semua path explorer relatif terhadap `ruangkerja/explorer`; `..` dan path
  absolut ditolak.
- Baca file maksimal 200.000 byte; cari maksimal 200 hasil.
- Eksekusi memakai `subprocess.run` dengan list argumen, `shell=False`, `cwd`
  di workspace, `timeout=30`, `capture_output=True`, `text=True`.

## Struktur

```text
~/.ai_assisten/
├── data/ruangkerja.json          # state atomik (riwayat + statistik)
└── workspace/ruangkerja/
    ├── python/                   # .py + stdout/stderr
    ├── java/                     # .java, kelas/, stdout/stderr
    ├── cpp/                      # .cpp, bin/, stdout/stderr
    ├── json/                     # .json hasil format + stdout/stderr
    ├── termux/                   # stdout/stderr perintah Termux
    ├── explorer/                 # satu-satunya area file explorer
    └── laporan/                  # laporan .md nyata untuk setiap aksi
```

## API Python

```python
from pathlib import Path
from core.ruangkerja import RuangKerja

rk = RuangKerja(Path.home() / ".ai_assisten/workspace", lambda prompt: True)

rk.status()                          # ringkasan teks + batasan
rk.ringkasan_api()                   # metadata untuk UI/endpoint (dict)
rk.deteksi()                         # cek python3/java/javac/g++/clang++/json.tool/termux (read-only)

rk.jalankan_python('print("halo")')
rk.kompilasi_java('System.out.println("halo");', nama="Utama")
rk.kompilasi_cpp('#include <iostream>\nint main(){std::cout << 1;}', nama="utama")
rk.json_valid('{"b":2,"a":1}', nama="data")

rk.termux("termux-info")             # hanya allowlist
rk.explorer("daftar")
rk.explorer("tulis", "catatan/halo.txt", "isi")
rk.explorer("baca", "catatan/halo.txt")
rk.explorer("cari", "", "halo")
rk.explorer("hapus", "catatan/halo.txt")
```

Izin memakai `izin.minta("ruangkerja", detail, perangkat="laptop")` bila
manajer izin diberikan, jika tidak memakai `konfirmasi(detail)`. Deteksi versi read-only tanpa
izin; menulis, menyusun, menjalankan, dan menghapus wajib izin.

### Allowlist Termux

`termux-info`, `pkg list-installed`, `termux-battery-status`, `uname -a`,
`whoami`, `pwd`, `ls`. Meta-shell (`; & | > < $()` dan sejenisnya) ditolak.
Di luar Termux, perintah mengembalikan pesan ramah + cara pasang manual dari
F-Droid — tanpa instalasi otomatis.

### Aksi explorer

`daftar`, `baca`, `cari`, `tulis`, `hapus`. Contoh `explorer cari` mencari kata
kunci dari `isi` (nama file dan isi file); `tulis` memakai `isi` sebagai konten.

## Perintah CLI (sudah dipetakan di `brain.py` dan `/api/v07`)

```text
toolchain                         # → status() + deteksi()
python <kode>                     # → jalankan_python(kode)
java <kode>                       # → kompilasi_java(kode)
cpp <kode>                        # → kompilasi_cpp(kode)
json <teks>                       # → json_valid(teks)
termux <perintah>                 # → termux(perintah)
explorer daftar|baca|cari|tulis|hapus [jalur] [isi]
```

## Validasi

```bash
python3 -m py_compile core/ruangkerja.py
```
