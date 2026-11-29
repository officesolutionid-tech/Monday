# 📱 Monday untuk Android (APK)

APK ini adalah **WebView** dengan kanvas **WebGL** yang menampilkan antarmuka Monday. Mesin/otaknya tetap berjalan di Python (di Termux pada HP yang sama, atau di laptop lewat WiFi). Tanpa API key, lokal oleh default.

APK sekarang punya:

- **Identitas visual** — ikon launcher dari huruf `m` + sabit bulan (`branding/monday-mark.svg`, PNG per densitas di `res/drawable-*`) dan wordmark `monday` di halaman pairing. Versi APK `0.9.0` (`versionCode` 5).
- **Pairing dengan izin** — masukkan alamat laptop + kode 6 digit, lalu setujui dari laptop. Token disimpan di perangkat dan dipakai tiap permintaan.
- **Koneksi WebGL** — latar animasi memakai WebGL; fallback CSS bila tidak tersedia.
- **Latar belakang** — `JobScheduler` mengecek `/api/latar` tiap 15 menit, online maupun offline, lalu menyimpan status terakhir di SharedPreferences. Job dijadwalkan ulang setelah reboot.
- **Izin per tindakan** — dialog izin muncul di antarmuka yang sama (laptop/APK) saat server menunggu persetujuan.
- **Sistem AI** — tombol 🧠 menampilkan 14 sistem (Claude, DeepSeek, Grok, Meta, Canva, Kimi K3, Qwen3, AIpreneur, Chatbot, Video Generator, Summary, Gemini, Mistral, Mermaid); hasil berupa file nyata di sisi server.
- **Registry tools & Perplexity** — perintah `tools`, `tool <nama>`, dan `perplexity <topik>` bekerja juga dari APK; jawaban Perplexity menyertakan tautan sumber bila `PERPLEXITY_API_KEY` dipasang di server. Registry kini **114 tool**, termasuk Asisten Serbaguna.
- **Asisten Serbaguna** — chip `serbaguna`/`pustaka` dan panel 🧩 di server memberi alur baca, buat, bangun, tulis, ekstrak, perbaiki, jalankan, simpan, kunci, compile, bandingkan, dan uji; hasil nyata di workspace server.
- **Koneksi lebih aman** — alamat server divalidasi berdasarkan `scheme + host + port` (bukan prefix string); token tidak lagi dikembalikan ke JavaScript lewat bridge; `localStorage` dibersihkan saat Putus; error halaman utama/401 otomatis kembali ke halaman pairing.
- **Notifikasi latar** — APK memberi notifikasi ringan bila perlu pasang ulang atau ada antrean perintah; WebView dijeda saat aplikasi ke latar untuk menghemat baterai.

## Memakai (APK sudah jadi)

1. Jalankan server. Di HP yang sama:
   ```bash
   cd ~/proyek/ai-assisten
   ./scripts/jalankan.sh --server
   ```
   Di laptop agar bisa diakses HP:
   ```bash
   python3 antarmuka/server.py --host 0.0.0.0
    # bila alamat LAN tidak terdeteksi:
    MONDAY_HOST_DIZINKAN=192.168.1.5 python3 antarmuka/server.py --host 0.0.0.0
   ```
2. Pasang `android/monday.apk` (file manager atau `adb install monday.apk`).
3. Buka aplikasi **Monday**.
   - Belum ada koneksi → halaman pairing muncul. Isi alamat server, kode 6 digit (tampil di antarmuka/terminal laptop), lalu **Pasangkan**.
   - Setujui permintaan di panel laptop. APK otomatis membuka antarmuka dengan token tersimpan.
   - Untuk server di HP yang sama, `http://127.0.0.1:8765` juga bisa langsung dipakai.

Tombol **🔄 Status latar** di halaman pairing menampilkan hasil pengecekan `JobScheduler` terakhir (`online · …` atau `offline · …`).

Memutus koneksi: tombol di antarmuka memanggil `Monday.putus()`, atau di laptop `perangkat hapus <token>`.

## Membangun APK dari sumber

Toolchain native arm64 tersedia lewat apt di lingkungan ini:

```bash
apt-get install -y android-sdk-build-tools android-sdk-platform-23 dalvik-exchange openjdk-17-jdk-headless zip
cd android
chmod +x build.sh
./build.sh
```

Hasil: `android/monday.apk` (sudah di-`zipalign` dan ditandatangani). File `android/sdk/android.jar` (API 24) sudah disertakan supaya build tidak perlu download lagi.

Target SDK = 24 (minimum yang diizinkan Android 15+); min SDK = 21.

Keystore bawaan: `android/monday.keystore` (di luar folder `build/` yang dibersihkan tiap build), alias `monday`, password `monday123`. Keystore lama di `build/` otomatis dipindahkan sekali kali agar sidik tanda tangan tetap sama. Ganti password lewat `KEYSTORE_PASS=... ./build.sh`, dan **ganti keystore untuk distribusi sungguhan**. Jangan menghapus file ini bila ingin update APK tanpa mengganti identitas signing.

## Struktur

```text
android/
  AndroidManifest.xml                  INTERNET + BOOT_COMPLETED, service latar, backup mati
  src/com/monday/assisten/
    MainActivity.java                  WebView + WebGL + pairing + validasi host + suntikan token
    LayananLatar.java                  JobScheduler cek status 15 menit + notifikasi penting
    PenerimaBoot.java                  jadwalkan ulang pekerja latar setelah reboot
  assets/offline.html                  halaman pairing + WebGL bila server mati
  res/values/strings.xml
  sdk/android.jar                      API 24 (bundled, 33 MB)
  build.sh                             build tanpa Gradle
  monday.keystore                      identitas tanda tangan (jangan dihapus)
  monday.apk                           hasil build
```

## Catatan

- `minSdkVersion 21`, `targetSdkVersion 24` (aman untuk Android 15/16 yang menolak target < 24).
- WebView memakai JavaScript, DOM storage, dan WebGL (hardware acceleration disarankan). SpeechSynthesis/SpeechRecognition mengikuti kemampuan perangkat.
- Pairing lintas perangkat butuh persetujuan laptop; klien lokal di HP yang sama tetap diizinkan. Token tidak ditaruh di URL WebView; halaman menyimpannya dari `localStorage` setelah dimuat. Tombol **Putus** di antarmuka menghapus token, membersihkan `localStorage` origin lama, dan kembali ke pairing.
- Bridge `Monday.getToken()` sudah dihapus: kode JavaScript tidak bisa membaca token selain melalui `localStorage` di origin server yang sah.
- Tautan `tel:`, `mailto:`, `sms:`, dan `geo:` diteruskan ke aplikasi sistem; tautan web lain tetap diblokir di WebView.
- Izin sensitif tetap minta konfirmasi. Matikan **Auto-izin** di UI bila ingin izin per tindakan.
- File hasil tetap dibuat nyata di `~/.ai_assisten/workspace/` pada mesin server dan bisa dikoreksi langsung.
