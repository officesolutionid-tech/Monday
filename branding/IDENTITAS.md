# Identitas Visual Monday

Dokumen ini menjadi **sumber tunggal** logo dan aturan pemakaiannya di seluruh aplikasi Monday: CLI, antarmuka web, APK Android, peluncur PC, aplikasi hasil generator, dan dokumen/rilis.

## 1. Konsep

Logo berasal langsung dari kata **monday**:

- **Wordmark** — tulisan `monday` (huruf kecil) dengan gradasi ungu, didahului ikon kotak membulat berisi huruf `m` dan sabit bulan. Dipakai di header, dokumen, dan layar yang cukup lebar.
- **Mark** — ikon kotak membulat berisi huruf `m` + sabit bulan. Dipakai di launcher Android, favicon, pintasan desktop, dan tempat sempit.

Sabit bulan melanjutkan identitas lama (`🌙`), huruf `m` mengikat logo ke nama Monday.

## 2. Warna

| Peran                | Warna          | Kode      |
| -------------------- | -------------- | --------- |
| Latar gelap          | biru tua       | `#0b1020` |
| Gradasi awal         | ungu biru      | `#7c8cff` |
| Gradasi akhir        | ungu muda      | `#b06bff` |
| Teks utama           | putih kebiruan | `#e8edff` |
| Garis/panel          | biru abu       | `#2a3558` |
| Aksen hijau (sukses) | hijau          | `#3ddc97` |
| Aksen merah (bahaya) | merah muda     | `#ff6b81` |

Gradasi selalu dari kiri-atas ke kanan-bawah (`x1=0 y1=0 x2=1 y2=1`).

## 3. Tipografi

- Keluarga: `DejaVu Sans` / `system-ui` / `Segoe UI` / `Roboto` (sans-serif).
- Wordmark: huruf kecil, berat `700`, `letter-spacing: -2` pada SVG lebar.
- Mark: huruf `m` berat `700`, white, rata tengah.
- Jangan mengganti huruf besar atau menambah spasi pada wordmark.

## 4. Aset

| File                                           | Ukuran           | Pemakaian                                       |
| ---------------------------------------------- | ---------------- | ----------------------------------------------- |
| `monday-wordmark.svg`                          | 520×140          | header web, README, dokumen, kartu rilis        |
| `monday-mark.svg`                              | 192×192          | sumber ikon, favicon, pintasan desktop          |
| `android/res/drawable-*/ic_launcher.png`       | 48/72/96/144/192 | ikon launcher Android                           |
| `antarmuka/wordmark.svg`, `antarmuka/logo.svg` | salinan aset     | disajikan server web (/wordmark.svg, /logo.svg) |
| `antarmuka/cover-kantor.svg`                   | 1200×800         | cover kantor di antarmuka (/cover.svg)          |

Aturan ruang kosong: minimal 1/4 tinggi logo di sekitarnya. Ukuran minimum wordmark 120×32 px; mark 32×32 px. Jangan meregangkan, memutar, atau mengubah warna gradasi.

## 5. Peta integrasi

| Permukaan                      | Implementasi                                                               |
| ------------------------------ | -------------------------------------------------------------------------- |
| CLI (`assistant.py`)           | banner ASCII `monday` saat mode interaktif                                 |
| Web (`antarmuka/index.html`)   | wordmark + cover `/cover.svg` + avatar kerangka 3D + chat mengambang       |
| Server (`antarmuka/server.py`) | rute `/wordmark.svg` dan `/logo.svg` (tanpa token)                         |
| Android                        | `android:icon="@drawable/ic_launcher"` + wordmark di `offline.html`        |
| PC                             | `scripts/Monday.desktop` memakai `branding/monday-mark.svg`                |
| Generator (`core/builder.py`)  | wordmark_inline di `static/index.html` aplikasi hasil generate             |
| Dokumen                        | `README.md`, `dokumen/ORACLE.md`, paket RAR menyertakan folder `branding/` |

## 6. Turunan

Untuk membuat PNG ikon Android dari sumber SVG:

```bash
for pasangan in mdpi:48 hdpi:72 xhdpi:96 xxhdpi:144 xxxhdpi:192; do
  dpi=${pasangan%%:*}; px=${pasangan##*:}
  rsvg-convert -w "$px" -h "$px" branding/monday-mark.svg \
    -o "android/res/drawable-$dpi/ic_launcher.png"
done
```

Semua perubahan logo harus diperbarui di `branding/`, lalu disalin ke titik integrasi di atas sebelum membuat APK/RAR baru.
