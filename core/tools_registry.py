"""Registry tools Monday — satu daftar resmi semua kemampuan yang bisa dipanggil.

Modul ini hanya berisi metadata. Eksekusi tetap diarahkan ke method ``Otak``
supaya alur izin, riwayat, dan fallback lokal tidak terlewati.

Contoh:
    tools                         # daftar semua tool
    tools file                    # filter kategori/nama
    tool hitung 25*4              # panggil satu tool
    tool perplexity energi surya  # tool riset Perplexity AI
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Alat:
    nama: str
    kategori: str
    ringkas: str
    contoh: str
    sasaran: str
    butuh_online: bool = False


ALAT: tuple[Alat, ...] = (
    # File & sistem
    Alat(
        "baca_file",
        "file",
        "Baca isi file workspace/path",
        "tool baca_file catatan.txt",
        "_baca_file",
    ),
    Alat(
        "tulis_file",
        "file",
        "Tulis file baru",
        'tool tulis_file ide.txt dengan isi "Halo"',
        "_tulis_file",
    ),
    Alat(
        "edit_file",
        "file",
        "Edit/ganti/sisip baris file",
        'tool edit_file ide.txt ganti "a" dengan "b"',
        "_edit_file",
    ),
    Alat(
        "hapus_file",
        "file",
        "Hapus file setelah konfirmasi",
        "tool hapus_file ide.txt",
        "_hapus_file",
    ),
    Alat(
        "daftar_file",
        "file",
        "Daftar isi workspace",
        "tool daftar_file",
        "_daftar_file",
    ),
    Alat(
        "info_file",
        "file",
        "Info ukuran/waktu file",
        "tool info_file ide.txt",
        "_info_file",
    ),
    Alat("cari", "file", "Cari teks di workspace", "tool cari TODO", "_cari"),
    Alat(
        "ringkas",
        "file",
        "Ringkas dokumen jadi file nyata",
        "tool ringkas laporan.pdf",
        "_ringkas",
    ),
    Alat(
        "shell",
        "sistem",
        "Jalankan perintah shell di workspace",
        "tool shell echo halo",
        "_jalankan",
    ),
    Alat("hitung", "sistem", "Kalkulator aman", "tool hitung 25*4", "_hitung"),
    Alat(
        "pengaturan",
        "sistem",
        "Lihat/ubah pengaturan & env",
        "tool pengaturan",
        "_pengaturan",
    ),
    Alat("izin", "sistem", "Atur izin per tindakan", "tool izin", "_izin"),
    Alat("riwayat", "sistem", "Lihat riwayat percakapan", "tool riwayat", "_riwayat"),
    Alat("statistik", "sistem", "Statistik aktivitas", "tool statistik", "_statistik"),
    Alat("laporan", "sistem", "Buat laporan aktivitas", "tool laporan", "_laporan"),
    Alat("update", "sistem", "Cek/update paket sistem", "tool update", "_update"),
    Alat("mode", "sistem", "Nyalakan/matikan mode online", "tool mode online", "_mode"),
    Alat("nama", "sistem", "Ganti nama pengguna", "tool nama saya Budi", "_nama"),
    # Produktivitas
    Alat(
        "tugas_tambah",
        "produktivitas",
        "Tambah tugas + tenggat",
        "tool tugas_tambah belajar besok jam 9",
        "_tugas_tambah",
    ),
    Alat(
        "tugas_lihat",
        "produktivitas",
        "Lihat daftar tugas",
        "tool tugas_lihat",
        "_tugas_lihat",
    ),
    Alat(
        "tugas_selesai",
        "produktivitas",
        "Tandai tugas selesai",
        "tool tugas_selesai 1",
        "_tugas_selesai",
    ),
    Alat(
        "tugas_pindah",
        "produktivitas",
        "Pindah tugas ke folder/grup lain",
        "tool tugas_pindah 1 ke grup belajar",
        "_tugas_pindah",
    ),
    Alat(
        "tugas_hapus",
        "produktivitas",
        "Hapus tugas",
        "tool tugas_hapus 1",
        "_tugas_hapus",
    ),
    Alat(
        "agenda_tambah",
        "produktivitas",
        "Tambah jadwal/agenda",
        "tool agenda_tambah rapat senin jam 10",
        "_agenda_tambah",
    ),
    Alat(
        "agenda_lihat",
        "produktivitas",
        "Lihat agenda",
        "tool agenda_lihat",
        "_agenda_lihat",
    ),
    Alat(
        "agenda_selesai",
        "produktivitas",
        "Tandai agenda selesai",
        "tool agenda_selesai 1",
        "_agenda_selesai",
    ),
    Alat(
        "catatan_tambah",
        "produktivitas",
        "Simpan catatan",
        "tool catatan_tambah Judul | isi",
        "_catatan_tambah",
    ),
    Alat(
        "catatan_lihat",
        "produktivitas",
        "Lihat daftar catatan",
        "tool catatan_lihat",
        "_catatan_lihat",
    ),
    Alat(
        "catatan_baca",
        "produktivitas",
        "Baca isi catatan",
        "tool catatan_baca 1",
        "_catatan_baca",
    ),
    Alat(
        "catatan_hapus",
        "produktivitas",
        "Hapus catatan",
        "tool catatan_hapus 1",
        "_catatan_hapus",
    ),
    Alat(
        "bangun",
        "produktivitas",
        "Buat script/proyek/konfigurasi",
        "tool bangun script python pengingat",
        "_bangun",
    ),
    Alat(
        "buat_konten",
        "produktivitas",
        "Buat checklist/rencana/template",
        "tool buat_konten checklist rapat",
        "_buat_konten",
    ),
    # Jaringan & perangkat
    Alat(
        "web", "jaringan", "Cari ringkasan web gratis", "tool web batik", "_web", True
    ),
    Alat(
        "wiki", "jaringan", "Cari artikel Wikipedia", "tool wiki python", "_wiki", True
    ),
    Alat(
        "perplexity",
        "jaringan",
        "Riset web + kutipan via Perplexity AI",
        "tool perplexity energi surya",
        "_perplexity",
        True,
    ),
    Alat(
        "perangkat",
        "jaringan",
        "Pairing & daftar perangkat",
        "tool perangkat",
        "_perangkat",
    ),
    Alat("latar", "jaringan", "Status/kendali pekerja latar", "tool latar", "_latar"),
    Alat(
        "antrean",
        "jaringan",
        "Lihat/proses antrean offline",
        "tool antrean",
        "_antrean",
    ),
    # AI
    Alat(
        "ai_sistem",
        "ai",
        "Daftar sistem AI + status key",
        "tool ai_sistem",
        "_ai_sistem",
    ),
    Alat(
        "ai_pakai",
        "ai",
        "Jadikan sistem AI default",
        "tool ai_pakai claude",
        "_ai_pakai",
    ),
    # Ekosistem (konektor, prompt, pengembangan, simpan/hapus)
    Alat(
        "konektor",
        "ekosistem",
        "Daftar/kelola konektor aplikasi lain",
        "tool konektor",
        "_konektor",
    ),
    Alat(
        "prompt",
        "ekosistem",
        "Tulis/pakai/hapus prompt dengan variabel",
        "tool daftar prompt",
        "_prompt",
    ),
    Alat(
        "rancang_data",
        "ekosistem",
        "Buat struktur & CRUD data dengan konfirmasi",
        "tool rancang_data kontak field nama:teks",
        "_rancang_data",
    ),
    Alat(
        "rancang_sistem",
        "ekosistem",
        "Buat kerangka sistem dengan konfirmasi",
        "tool rancang_sistem absensi modul inti",
        "_rancang_sistem",
    ),
    Alat(
        "simpanan",
        "ekosistem",
        "Snapshot state + daftar file ekosistem",
        "tool simpanan",
        "_simpan",
    ),
    Alat(
        "ekosistem",
        "ekosistem",
        "Versi & status seluruh ekosistem",
        "tool ekosistem",
        "_ekosistem",
    ),
    # Kemampuan lanjutan (suara, lampiran, jaringan, riset, keamanan)
    Alat(
        "kemampuan",
        "kemampuan",
        "Status seluruh kemampuan lanjutan",
        "tool kemampuan",
        "_kemampuan_status",
    ),
    Alat("suara", "kemampuan", "Status/dengarkan/bicara suara", "tool suara", "_suara"),
    Alat(
        "lampiran",
        "kemampuan",
        "Daftar/baca lampiran chat",
        "tool lampiran",
        "_lampiran",
    ),
    Alat(
        "cari_data",
        "kemampuan",
        "Cari data lokal + web",
        "tool cari_data kontrak",
        "_cari_data",
    ),
    Alat(
        "jaringan",
        "kemampuan",
        "Pindai/hubungkan perangkat & jaringan",
        "tool jaringan cari perangkat",
        "_jaringan",
    ),
    Alat(
        "pembelajaran",
        "kemampuan",
        "Simpan & ingat perintah pengguna",
        "tool pembelajaran pelajari ringkas laporan",
        "_pembelajaran",
    ),
    Alat(
        "dokumen",
        "kemampuan",
        "Tulis/baca/ringkas catatan & dokumen",
        "tool dokumen catat ide: isi",
        "_dokumen",
    ),
    Alat(
        "ringkas_rapat",
        "kemampuan",
        "Ringkas rapat dari naskah atau suara",
        "tool ringkas_rapat notulen.txt",
        "_ringkas_rapat",
    ),
    Alat(
        "pertanyaan",
        "kemampuan",
        "Buat daftar pertanyaan topik",
        "tool pertanyaan evaluasi vendor",
        "_pertanyaan",
    ),
    Alat(
        "riset_data",
        "kemampuan",
        "Riset lokal + web + rujukan",
        "tool riset_data energi surya",
        "_riset",
    ),
    Alat(
        "dasar_hukum",
        "kemampuan",
        "Cari dasar hukum & rujukan argumen",
        "tool dasar_hukum perlindungan data",
        "_hukum",
    ),
    Alat(
        "rekomendasi",
        "kemampuan",
        "Buat rekomendasi tersimpan",
        "tool rekomendasi proses rekrutmen",
        "_analisis",
    ),
    Alat(
        "kritik",
        "kemampuan",
        "Kritik terstruktur dengan rujukan lokal",
        "tool kritik proses rekrutmen",
        "_analisis",
    ),
    Alat(
        "saran",
        "kemampuan",
        "Saran tindak lanjut yang terukur",
        "tool saran proses rekrutmen",
        "_analisis",
    ),
    Alat(
        "antivirus",
        "kemampuan",
        "Pindai/karantina file mencurigakan",
        "tool antivirus pindai",
        "_keamanan",
    ),
    Alat(
        "adsblock",
        "kemampuan",
        "Atur pemblokiran domain iklan",
        "tool adsblock",
        "_keamanan",
    ),
    # Penyamaran & privasi lokal (bukan anti-deteksi web)
    Alat(
        "penyamaran",
        "penyamaran",
        "Status penyamaran dan privasi lokal",
        "tool penyamaran",
        "_penyamaran",
    ),
    Alat(
        "penyamaran_aktif",
        "penyamaran",
        "Aktifkan mode penyamaran",
        "tool penyamaran_aktif",
        "_penyamaran",
    ),
    Alat(
        "penyamaran_mati",
        "penyamaran",
        "Matikan mode dan bersihkan jejak",
        "tool penyamaran_mati",
        "_penyamaran",
    ),
    Alat(
        "atur_pin",
        "penyamaran",
        "Pasang PIN pembuka tampilan",
        "tool atur_pin 1234",
        "_penyamaran",
    ),
    Alat(
        "buka_chat",
        "penyamaran",
        "Buka chat tersembunyi dengan PIN",
        "tool buka_chat 1234",
        "_penyamaran",
    ),
    Alat(
        "sembunyikan_chat",
        "penyamaran",
        "Sembunyikan panel chat",
        "tool sembunyikan_chat",
        "_penyamaran",
    ),
    Alat(
        "tampilkan_chat",
        "penyamaran",
        "Tampilkan panel chat",
        "tool tampilkan_chat 1234",
        "_penyamaran",
    ),
    Alat(
        "bersihkan_jejak",
        "penyamaran",
        "Hapus jejak dan riwayat lokal",
        "tool bersihkan_jejak",
        "_penyamaran",
    ),
    Alat(
        "nama_samar",
        "penyamaran",
        "Ganti nama tampilan + peluncur",
        "tool nama_samar Catatan",
        "_penyamaran",
    ),
    Alat(
        "vault_daftar",
        "penyamaran",
        "Daftar item vault tersamar",
        "tool vault_daftar",
        "_penyamaran",
    ),
    Alat(
        "vault_simpan",
        "penyamaran",
        "Simpan teks terenkripsi dengan PIN",
        "tool vault_simpan Rahasia isi 1234",
        "_penyamaran",
    ),
    Alat(
        "vault_buka",
        "penyamaran",
        "Baca vault dengan PIN",
        "tool vault_buka Rahasia 1234",
        "_penyamaran",
    ),
    Alat(
        "vault_hapus",
        "penyamaran",
        "Hapus vault setelah izin",
        "tool vault_hapus Rahasia",
        "_penyamaran",
    ),
    Alat(
        "rar_aman",
        "penyamaran",
        "Arsip RAR/.vlt terenkripsi",
        "tool rar_aman 1234",
        "_penyamaran",
    ),
    # Identitas & Nomor (bukan TrueCaller resmi)
    Alat(
        "identitas",
        "identitas",
        "Status kontak/log dan batasan privasi",
        "tool identitas",
        "_identitas",
    ),
    Alat(
        "impor_kontak",
        "identitas",
        "Impor VCF/CSV/JSON ke workspace",
        "tool impor_kontak kontak.vcf",
        "_identitas",
    ),
    Alat(
        "impor_log",
        "identitas",
        "Impor log panggilan JSON/CSV/XML",
        "tool impor_log log.xml",
        "_identitas",
    ),
    Alat(
        "cari_nomor",
        "identitas",
        "Cari nomor offline di kontak/log",
        "tool cari_nomor 08123456789",
        "_identitas",
    ),
    Alat(
        "cari_online_nomor",
        "identitas",
        "Cari nomor lewat web setelah izin",
        "tool cari_online_nomor 08123456789",
        "_identitas",
        True,
    ),
    Alat(
        "github",
        "identitas",
        "Ambil file GitHub publik + cache",
        "tool github officesolutionid-tech/Monday README.md",
        "_identitas",
        True,
    ),
    Alat(
        "aliran",
        "identitas",
        "Laporan web+perangkat+jaringan bertahap",
        "tool aliran listrik padam",
        "_identitas",
        True,
    ),
    # Ruang kerja toolchain & explorer
    Alat(
        "toolchain",
        "ruangkerja",
        "Status Python/Java/JSON/C++/Termux",
        "tool toolchain",
        "_ruangkerja",
    ),
    Alat(
        "deteksi",
        "ruangkerja",
        "Deteksi interpreter/compiler",
        "tool deteksi",
        "_ruangkerja",
    ),
    Alat(
        "python",
        "ruangkerja",
        "Jalankan kode Python di workspace",
        "tool python print(25*4)",
        "_ruangkerja",
    ),
    Alat(
        "java",
        "ruangkerja",
        "Kompilasi kode Java",
        "tool java System.out.println(1)",
        "_ruangkerja",
    ),
    Alat(
        "cpp",
        "ruangkerja",
        "Kompilasi kode C++",
        "tool cpp #include <iostream>",
        "_ruangkerja",
    ),
    Alat(
        "json",
        "ruangkerja",
        "Validasi dan format JSON",
        'tool json {"a":1}',
        "_ruangkerja",
    ),
    Alat(
        "termux",
        "ruangkerja",
        "Perintah Termux allowlist",
        "tool termux termux-info",
        "_ruangkerja",
    ),
    Alat(
        "explorer",
        "ruangkerja",
        "Jelajahi file workspace Monday",
        "tool explorer daftar",
        "_ruangkerja",
    ),
    # Hak akses, UEFI, APK
    Alat(
        "hakakses",
        "hakakses",
        "Status read-only/root/UEFI",
        "tool hakakses",
        "_hakakses",
    ),
    Alat(
        "periksa_akses",
        "hakakses",
        "Periksa uid/sudo/adb/fastboot",
        "tool periksa_akses",
        "_hakakses",
    ),
    Alat(
        "uefi", "hakakses", "Boot mode, Secure Boot, firmware", "tool uefi", "_hakakses"
    ),
    Alat("uji_apk", "hakakses", "Uji statis APK + hash", "tool uji_apk", "_hakakses"),
    Alat(
        "jalankan_root",
        "hakakses",
        "Perintah privileged dengan izin",
        "tool jalankan_root id",
        "_hakakses",
    ),
    # Asisten Serbaguna v0.8.0 (metadata; eksekusi tetap di Otak)
    Alat(
        "serb_baca",
        "serbaguna",
        "Baca semua isi file/dokumen + penjelasan sederhana",
        "tool serb_baca catatan.md",
        "_serbaguna",
    ),
    Alat(
        "serb_buat",
        "serbaguna",
        "Buat file/teks/tabel/gambar/kode baru",
        'tool serb_buat teks ide.md "Halo dunia"',
        "_serbaguna",
    ),
    Alat(
        "serb_bangun",
        "serbaguna",
        "Bangun aplikasi/website/sistem/alur kerja",
        "tool serb_bangun aplikasi web catatan",
        "_serbaguna",
    ),
    Alat(
        "serb_tulis",
        "serbaguna",
        "Tulis artikel/laporan/surat/panduan/cerita/caption",
        "tool serb_tulis laporan evaluasi vendor",
        "_serbaguna",
    ),
    Alat(
        "serb_ekspresikan",
        "serbaguna",
        "Ubah ide menjadi tabel/gambar/cerita/contoh",
        'tool serb_ekspresikan teks ke tabel "satu;dua"',
        "_serbaguna",
    ),
    Alat(
        "serb_ekstrak",
        "serbaguna",
        "Ekstrak data penting dari file/PDF/teks panjang",
        "tool serb_ekstrak laporan.pdf nama",
        "_serbaguna",
    ),
    Alat(
        "serb_perbaiki",
        "serbaguna",
        "Perbaiki tulisan/kode/format + laporan diff",
        "tool serb_perbaiki data.json",
        "_serbaguna",
    ),
    Alat(
        "serb_jalankan",
        "serbaguna",
        "Jalankan kode/perintah untuk membuktikan hasil",
        'tool serb_jalankan python3 -c "print(25*4)"',
        "_serbaguna",
    ),
    Alat(
        "serb_simpan",
        "serbaguna",
        "Simpan hasil ke pustaka berkategori",
        'tool serb_simpan Laporan hasil.md "Ringkas"',
        "_serbaguna",
    ),
    Alat(
        "serb_kunci",
        "serbaguna",
        "Kunci file penting setelah konfirmasi",
        "tool serb_kunci hasil.md",
        "_serbaguna",
    ),
    Alat(
        "serb_buka_kunci",
        "serbaguna",
        "Buka kunci file setelah konfirmasi",
        "tool serb_buka_kunci hasil.md",
        "_serbaguna",
    ),
    Alat(
        "serb_compile",
        "serbaguna",
        "Compile kode + saran perbaikan error",
        "tool serb_compile skrip.py",
        "_serbaguna",
    ),
    Alat(
        "serb_bandingkan",
        "serbaguna",
        "Bandingkan dua file: persamaan, beda, lebih baru/benar",
        "tool serb_bandingkan a.txt b.txt",
        "_serbaguna",
    ),
    Alat(
        "serb_uji",
        "serbaguna",
        "Uji file bisa dibuka, kode jalan, dokumen tidak rusak",
        "tool serb_uji hasil.docx",
        "_serbaguna",
    ),
    Alat(
        "serb_kirim",
        "serbaguna",
        "Siapkan draf kirim tanpa mengirim otomatis",
        "tool serb_kirim rekan 'Isi pesan'",
        "_serbaguna",
    ),
    Alat(
        "serb_format",
        "serbaguna",
        "Daftar semua format dan cara alternatif",
        "tool serb_format",
        "_serbaguna",
    ),
    Alat(
        "serb_percakapan",
        "serbaguna",
        "Aturan jeda 24 jam atau pergantian topik",
        "tool serb_percakapan baru",
        "_serbaguna",
    ),
    Alat(
        "pustaka",
        "serbaguna",
        "Lihat pustaka hasil kerja berkategori",
        "tool pustaka",
        "_serbaguna",
    ),
)

PETA: dict[str, Alat] = {alat.nama: alat for alat in ALAT}

ALIAS: dict[str, str] = {
    "baca": "baca_file",
    "tulis": "tulis_file",
    "simpan": "tulis_file",
    "edit": "edit_file",
    "hapus": "hapus_file",
    "ls": "daftar_file",
    "daftar": "daftar_file",
    "grep": "cari",
    "cari_file": "cari",
    "kalkulator": "hitung",
    "run": "shell",
    "eksekusi": "shell",
    "exec": "shell",
    "config": "pengaturan",
    "settings": "pengaturan",
    "permission": "izin",
    "history": "riwayat",
    "stats": "statistik",
    "task": "tugas_lihat",
    "todo": "tugas_lihat",
    "agenda_baru": "agenda_tambah",
    "note": "catatan_tambah",
    "catat": "catatan_tambah",
    "notes": "catatan_lihat",
    "cari_web": "web",
    "search": "web",
    "riset": "perplexity",
    "cari_perplexity": "perplexity",
    "tanya_perplexity": "perplexity",
    "perplexity_ai": "perplexity",
    "device": "perangkat",
    "pairing": "perangkat",
    "background": "latar",
    "queue": "antrean",
    "ai": "ai_sistem",
    "sistem_ai": "ai_sistem",
    "pakai_ai": "ai_pakai",
    "deteksi_suara": "suara",
    "dengarkan_suara": "suara",
    "bicara": "suara",
    "lampiran_daftar": "lampiran",
    "cari_lokal": "cari_data",
    "pindai": "jaringan",
    "pelajari": "pembelajaran",
    "pelajaran": "pembelajaran",
    "catat_dokumen": "dokumen",
    "ringkas_dokumen": "dokumen",
    "daftar_pertanyaan": "pertanyaan",
    "riset_lokal": "riset_data",
    "rujukan_hukum": "dasar_hukum",
    "rekomendasikan": "rekomendasi",
    "kritikan": "kritik",
    "sarankan": "saran",
    "keamanan": "antivirus",
    "privasi": "penyamaran",
    "mode_spy": "penyamaran",
    "spy": "penyamaran",
    "samaran": "penyamaran",
    "hapus_pin": "atur_pin",
    "hapus_jejak": "bersihkan_jejak",
    "truecaller": "identitas",
    "cari_nomor": "cari_nomor",
    "cari_online": "cari_online_nomor",
    "ruang_kerja": "toolchain",
    "c_plus_plus": "cpp",
    "explorer_pro": "explorer",
    "superuser": "hakakses",
    "root": "jalankan_root",
    "secure_boot": "uefi",
    "uji_apk": "uji_apk",
    "baca_semua": "serb_baca",
    "buat_serbaguna": "serb_buat",
    "bangun_aplikasi": "serb_bangun",
    "tulis_artikel": "serb_tulis",
    "ekspresikan": "serb_ekspresikan",
    "ekstrak": "serb_ekstrak",
    "perbaiki": "serb_perbaiki",
    "jalankan_serbaguna": "serb_jalankan",
    "simpan_serbaguna": "serb_simpan",
    "kunci": "serb_kunci",
    "buka_kunci": "serb_buka_kunci",
    "compile": "serb_compile",
    "bandingkan": "serb_bandingkan",
    "uji_file": "serb_uji",
    "format": "serb_format",
    "format_file": "serb_format",
    "percakapan": "serb_percakapan",
    "pustaka": "pustaka",
}


def normal(nama: str) -> str:
    kunci = " ".join(str(nama or "").strip().lower().split())
    if kunci in PETA:
        return kunci
    return ALIAS.get(kunci, kunci)


def ambil(nama: str) -> Alat | None:
    return PETA.get(normal(nama))


def daftar(filter_nama: str = "") -> str:
    """Daftar semua tool, atau filter berdasarkan nama/kategori."""
    fil = " ".join(str(filter_nama or "").strip().lower().split())
    sesuai = [
        alat
        for alat in ALAT
        if not fil
        or fil in alat.nama
        or fil in alat.kategori
        or fil in alat.ringkas.lower()
    ]
    if not sesuai:
        return f"Tidak ada tool yang cocok dengan '{filter_nama}'. Ketik `tools` untuk daftar lengkap."
    baris = [f"🧰 Registry tools Monday — {len(sesuai)} dari {len(ALAT)} tool", ""]
    kategori_sekarang = ""
    for alat in sesuai:
        if alat.kategori != kategori_sekarang:
            kategori_sekarang = alat.kategori
            baris.append(f"[{kategori_sekarang}]")
        tanda = "🌐" if alat.butuh_online else "🏠"
        baris.append(f"  {tanda} {alat.nama:16} {alat.ringkas}")
        baris.append(f"      contoh: {alat.contoh}")
    baris += [
        "",
        "Panggil dengan: `tool <nama> <argumen>` · Lihat satu: `tools <nama>`",
    ]
    return "\n".join(baris)


def ringkas() -> str:
    kategori: dict[str, int] = {}
    for alat in ALAT:
        kategori[alat.kategori] = kategori.get(alat.kategori, 0) + 1
    bagian = ", ".join(f"{k} {v}" for k, v in sorted(kategori.items()))
    return f"{len(ALAT)} tool terdaftar ({bagian})"


def info(nama: str) -> dict[str, Any]:
    alat = ambil(nama)
    if alat is None:
        return {}
    return {
        "nama": alat.nama,
        "kategori": alat.kategori,
        "ringkas": alat.ringkas,
        "contoh": alat.contoh,
        "butuh_online": alat.butuh_online,
    }
