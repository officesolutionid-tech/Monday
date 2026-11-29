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
