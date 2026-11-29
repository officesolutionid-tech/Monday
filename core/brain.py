"""Otak lokal: mengenali maksud kalimat, menjawab, dan melakukan aksi nyata."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import docs, storage, tools_registry, waktu
from .tasks import ManajerTugas
from .tools import AlatKerja


@dataclass
class Layanan:
    tugas: ManajerTugas
    alat: AlatKerja
    konfigurasi: dict[str, Any]
    workspace: Path
    konfirmasi: Callable[[str], bool] = field(default=lambda _: False)
    online: Any = None
    pengaturan: Any = None
    suara: Any = None
    pembangun: Any = None
    izin: Any = None
    perangkat: Any = None
    latar: Any = None
    ai: Any = None
    ekosistem: Any = None
    kemampuan: Any = None
    penyamaran: Any = None
    identitas: Any = None
    ruangkerja: Any = None
    hakakses: Any = None
    serbaguna: Any = None
    perintah: Any = None


PENGETAHUAN: list[tuple[tuple[str, ...], str]] = [
    (
        ("halo", "hai", "hi", "assalamualaikum", "salam", "pagi", "siang", "sore"),
        "Halo! 👋 Saya siap membantu. Ketik `bantuan` untuk melihat apa yang bisa saya lakukan.",
    ),
    (
        (
            "siapa kamu",
            "siapa anda",
            "nama kamu",
            "kenalan",
            "tentang kamu",
            "siapakah kamu",
        ),
        "Saya {nama}, asisten pribadi lokal yang berjalan di terminal ini tanpa API key. "
        "Data kamu tersimpan di `{data}`. Ketik `bantuan` untuk daftar perintah.",
    ),
    (
        ("bisa apa", "fitur apa", "apa yang bisa", "kegunaan", "fitur"),
        "Singkatnya saya bisa: tanya-jawab lokal, kelola tugas & jadwal, catatan, "
        "ringkas PDF/teks, Asisten Serbaguna (baca/buat/bangun/tulis/ekstrak/"
        "perbaiki/compile/bandingkan/uji), registry 114 tool, riset Perplexity AI, "
        "dan pekerjaan nyata (menulis file, menghitung, mencari isi file, "
        "menjalankan perintah, membuat laporan). Coba `bantuan`.",
    ),
    (
        ("cara pakai", "bagaimana menggunakan", "cara menggunakan", "panduan"),
        "Cukup menulis kalimat biasa, misalnya:\n"
        "• `tambah tugas belajar besok jam 7 penting`\n"
        "• `jadwalkan rapat senin jam 10`\n"
        "• `ringkas laporan.pdf`\n"
        '• `buat file ide.txt dengan isi "hello dunia"`\n'
        "• `hitung 25 * 4 + 10`\n\nKetik `bantuan` untuk daftar lengkap.",
    ),
    (
        ("terima kasih", "makasih", "thanks", "terimakasih"),
        "Sama-sama! Senang bisa membantu. 😊",
    ),
    (
        ("apa kabar", "bagaimana kabar", "kabar kamu"),
        "Baik dan siap kerja! Kamu sendiri bagaimana? Mau saya bantu apa hari ini?",
    ),
    (
        ("jam berapa", "pukul berapa", "waktu sekarang"),
        "Sekadar info, waktu sistem sekarang {jam} ({tanggal}).",
    ),
    (
        ("tanggal berapa", "hari apa", "tanggal hari ini", "hari ini tanggal"),
        "Hari ini {tanggal}, pukul {jam}.",
    ),
    (
        (
            "apa itu ai",
            "apa itu kecerdasan buatan",
            "tentang ai",
            "artificial intelligence",
        ),
        "AI (kecerdasan buatan) adalah teknologi yang membuat komputer bisa melakukan tugas yang "
        "biasanya membutuhkan kemampuan manusia, seperti memahami teks, mengenali gambar, dan "
        "mengambil keputusan. Saya sendiri versi sederhana yang berjalan lokal dengan aturan "
        "dan pencarian teks, bukan model besar.",
    ),
    (
        ("apa itu python", "tentang python", "python itu apa"),
        "Python adalah bahasa pemrograman yang populer karena sintaksnya mudah dibaca. "
        "Biasanya dipakai untuk otomasi, data, web, dan AI. Assistennya ini juga ditulis dengan Python.",
    ),
    (
        ("apa itu git", "tentang git"),
        "Git adalah sistem kontrol versi untuk menyimpan riwayat perubahan kode. "
        "Perintah dasar: `git init`, `git add .`, `git commit -m 'pesan'`, `git status`.",
    ),
    (
        ("cuaca", "berita", "prediksi", "kurs", "harga saham"),
        "Secara default saya berjalan lokal. Kalau mau data terkini, nyalakan `mode online` "
        "lalu tanya lagi, atau pakai `cari web <topik>` / `wiki <topik>`. "
        "Tanpa API key pun pencarian web gratis tetap bisa dipakai.",
    ),
]


class Otak:
    def __init__(self, layanan: Layanan):
        self.l = layanan

    # =====================================================================
    # Entrypoint
    # =====================================================================
    def tanggapi(self, teks: str) -> str:
        teks = (teks or "").strip()
        if not teks:
            return "Silakan ketik sesuatu. Ketik `bantuan` kalau butuh contoh."
        try:
            return self._tanggapi(teks)
        except Exception as e:  # jangan sampai REPL mati karena satu perintah
            return f"⚠️ Ada masalah saat menjalankan perintah: {type(e).__name__}: {e}"

    def _tanggapi(self, teks: str) -> str:
        t = teks.lower()
        if teks.startswith("/") and self.l.perintah is not None:
            return self.l.perintah.tanggapi(teks)
        if self.l.perintah is not None:
            konfirmasi = self.l.perintah.konfirmasi_kata(teks)
            if konfirmasi is not None:
                return konfirmasi
        if self.l.serbaguna is not None:
            sapa = self.l.serbaguna.sapa(teks)
            if sapa == "__LANJUT__":
                return "Baik, lanjut pembahasan sebelumnya."
            if sapa:
                return sapa
        ni = self._niat(t)

        peta = {
            "bantuan": self._bantuan,
            "mode": self._mode,
            "web": self._web,
            "pengaturan": self._pengaturan,
            "bangun": self._bangun,
            "edit_file": self._edit_file,
            "info_file": self._info_file,
            "update": self._update,
            "tugas_tambah": self._tugas_tambah,
            "tugas_lihat": self._tugas_lihat,
            "tugas_selesai": self._tugas_selesai,
            "tugas_pindah": self._tugas_pindah,
            "tugas_hapus": self._tugas_hapus,
            "agenda_tambah": self._agenda_tambah,
            "agenda_lihat": self._agenda_lihat,
            "agenda_selesai": self._agenda_selesai,
            "catatan_tambah": self._catatan_tambah,
            "catatan_lihat": self._catatan_lihat,
            "catatan_baca": self._catatan_baca,
            "catatan_hapus": self._catatan_hapus,
            "ringkas": self._ringkas,
            "baca_file": self._baca_file,
            "tulis_file": self._tulis_file,
            "daftar_file": self._daftar_file,
            "hapus_file": self._hapus_file,
            "hitung": self._hitung,
            "jalankan": self._jalankan,
            "cari": self._cari,
            "laporan": self._laporan,
            "wiki": self._wiki,
            "riwayat": self._riwayat,
            "statistik": self._statistik,
            "nama": self._nama,
            "buat_konten": self._buat_konten,
            "latar": self._latar,
            "antrean": self._antrean,
            "perangkat": self._perangkat,
            "konektor": self._konektor,
            "prompt": self._prompt,
            "kembangkan": self._kembangkan,
            "simpan": self._simpan,
            "ekosistem_hapus": self._ekosistem_hapus,
            "ekosistem": self._ekosistem,
            "kemampuan": self._kemampuan_status,
            "suara": self._suara,
            "lampiran": self._lampiran,
            "cari_data": self._cari_data,
            "jaringan": self._jaringan,
            "pembelajaran": self._pembelajaran,
            "dokumen": self._dokumen,
            "ringkas_rapat": self._ringkas_rapat,
            "pertanyaan": self._pertanyaan,
            "riset": self._riset,
            "hukum": self._hukum,
            "analisis": self._analisis,
            "keamanan": self._keamanan,
            "penyamaran": self._penyamaran,
            "identitas": self._identitas,
            "ruangkerja": self._ruangkerja,
            "hakakses": self._hakakses,
            "serbaguna": self._serbaguna,
            "izin": self._izin,
            "ai_sistem": self._ai_sistem,
            "ai_pakai": self._ai_pakai,
            "perplexity": self._perplexity,
            "tools": self._tools,
            "tool": self._tool,
            "tanya": self._tanya,
        }
        handler = peta.get(ni, self._tanya)
        hasil = handler(teks)
        pen = self.l.penyamaran
        if pen is not None and not pen.menulis_riwayat():
            return hasil
        aman = re.sub(
            r"^\s*(?:tool\s+)?(atur[\s_]pin|buka[\s_]chat|tampilkan[\s_]chat|"
            r"vault[\s_]simpan|vault[\s_]buka|rar[\s_]aman|cari[\s_]online)\b.*$",
            r"\1 ****",
            teks,
            flags=re.I,
        )
        self.l.tugas.simpan_riwayat("kamu", aman)
        self.l.tugas.simpan_riwayat("assisten", hasil)
        return hasil

    def _minta_izin(self, aksi: str, prompt: str) -> bool:
        """Minta izin lewat manajer izin bila tersedia, jika tidak pakai konfirmasi klasik."""
        if self.l.izin is not None:
            return bool(self.l.izin.minta(aksi, prompt, perangkat="laptop"))
        return bool(self.l.konfirmasi(prompt))

    def _niat(self, t: str) -> str:
        if t in {"?", "/?", "help", "bantuan", "/bantuan"} or re.search(
            r"\b(bantuan|help)\b", t
        ):
            return "bantuan"
        if re.match(r"^\s*(?:tools|daftar\s+tools?|tool\s+list|🧰)\b", t):
            return "tools"
        if re.match(r"^\s*(?:tool|panggil\s+tool|jalankan\s+tool|invoke)\s+\S+", t):
            return "tool"
        if re.match(r"^\s*(?:serbaguna|pustaka)\b", t) or re.match(
            r"^\s*format\s+(?:file|dokumen|info)\s*$", t
        ):
            return "serbaguna"
        if re.search(r"\b(perplexity(?:\s+ai)?|tanya\s+perplexity|riset\s+web)\b", t):
            return "perplexity"
        if re.search(
            r"\b(mode|status)\s+(online|on|lokal|local|offline|off|mati)\b|"
            r"^(online|offline|mode|status)$|"
            r"\b(aktifkan|nyalakan|matikan)\s+(mode\s+)?online\b",
            t,
        ):
            return "mode"
        # "cari online <angka>" adalah pencarian nomor, bukan pencarian web umum.
        if re.match(
            r"^\s*(?:identitas|truecaller|pencarian\s+nomor|cari\s+nomor|"
            r"impor\s+kontak|impor\s+log|cari\s+online\s+\d+|github\s+\S|"
            r"aliran\s+\S)\b",
            t,
        ):
            return "identitas"
        if re.search(
            r"\b(cari web|cari online|cari di web|telusuri|search web|google)\b", t
        ):
            return "web"
        if re.match(r"^\s*(?:kemampuan|status\s+kemampuan|fitur)\s*$", t):
            return "kemampuan"
        if re.match(
            r"^\s*(?:toolchain|ruang\s+kerja|python|java|cpp|c\+\+|json|termux|"
            r"explorer)\b",
            t,
        ):
            return "ruangkerja"
        if re.match(
            r"^\s*(?:hak\s+akses|hakakses|superuser|root|uefi|secure\s+boot|"
            r"uji\s+apk|apk|periksa\s+akses|jalankan\s+root)\b",
            t,
        ):
            return "hakakses"
        if re.match(
            r"^\s*(?:penyamaran|mode\s+spy|spy\s+mode|privasi|mode\s+privasi|"
            r"samaran|status\s+(?:penyamaran|privasi))\b",
            t,
        ):
            return "penyamaran"
        if re.match(
            r"^\s*(?:sembunyikan\s+chat|tampilkan\s+chat|bersihkan\s+jejak|"
            r"hapus\s+jejak|atur\s+pin|hapus\s+pin|buka\s+chat|nama\s+samar|"
            r"vault|rar\s+aman|"
            r"(?:aktifkan|nonaktifkan|nyalakan|matikan)\s+(?:mode\s+)?"
            r"(?:penyamaran|spy|privasi))\b",
            t,
        ):
            return "penyamaran"
        if re.match(
            r"^\s*(?:cari|pindai|scan)\s+(?:perangkat|jaringan)\b|"
            r"^\s*(?:hubungkan|sambungkan)\s+(?:perangkat|jaringan)\s+\S|"
            r"^\s*(?:daftar\s+jaringan|jaringan)\s*$",
            t,
        ):
            return "jaringan"
        if re.match(
            r"^\s*(?:deteksi\s+suara|dengarkan\s+suara|perintah\s+suara|"
            r"status\s+suara|suara|bicara)\b",
            t,
        ):
            return "suara"
        if re.match(r"^\s*(?:lampiran|daftar\s+lampiran|baca\s+lampiran)\b", t):
            return "lampiran"
        if re.match(r"^\s*(?:cari\s+data|cari\s+lokal|telusuri\s+data)\b", t):
            return "cari_data"
        if re.match(
            r"^\s*(?:pelajari|ajarkan|pelajaran|apa\s+yang\s+dipelajari|"
            r"lupa\s+pelajaran|hapus\s+pelajaran)\b",
            t,
        ):
            return "pembelajaran"
        if re.match(
            r"^\s*(?:catat|tulis\s+catatan|buat\s+catatan|tulis\s+dokumen|"
            r"buat\s+dokumen|baca\s+catatan|baca\s+dokumen|daftar\s+dokumen|"
            r"daftar\s+catatan|ringkas\s+dokumen)\b",
            t,
        ):
            return "dokumen"
        if re.match(r"^\s*ringkas\s+rapat\b", t):
            return "ringkas_rapat"
        if re.match(r"^\s*(?:daftar\s+pertanyaan|buat\s+pertanyaan|pertanyaan)\b", t):
            return "pertanyaan"
        if re.match(r"^\s*riset\s+(?!web\b)\S", t):
            return "riset"
        if re.match(r"^\s*(?:dasar\s+hukum|cari\s+hukum|rujukan\s+hukum)\b", t):
            return "hukum"
        if re.match(r"^\s*(?:status\s+keamanan|keamanan|antivirus|adsblock)\b", t):
            return "keamanan"
        if re.match(r"^\s*(?:rekomendasi|saran|kritik)\b", t):
            return "analisis"
        if re.search(
            r"^(pengaturan|atur|set|setting|env)\b|\b(atur|set)\s+env\b|\bhapus\s+env\b",
            t,
        ):
            if re.search(r"\batur\s+izin\b", t):
                return "izin"
            return "pengaturan"
        if re.search(r"\b(izin|permission|persetujuan|setujui|tolak izin)\b", t):
            return "izin"
        if re.search(r"\b(pasang|pasangan|pairing|perangkat|device|hp|android)\b", t):
            return "perangkat"
        if re.match(r"^\s*(?:ekosistem|status\s+ekosistem|versi\s+ekosistem)\s*$", t):
            return "ekosistem"
        if re.match(
            r"^\s*(?:konektor|daftar\s+konektor|hubungkan(?!\s+(?:apk|perangkat|hp|android))|"
            r"sambungkan|tambah\s+konektor|kirim\s+ke|putus\s+konektor|cabut\s+konektor)\b",
            t,
        ):
            return "konektor"
        if re.match(
            r"^\s*(?:tulis\s+prompt\s+.+[:](?:\s|$)|simpan\s+prompt\s+.+[:](?:\s|$)|"
            r"daftar\s+prompt\b|pakai\s+prompt\b|hapus\s+prompt\b)",
            t,
        ):
            return "prompt"
        if re.match(
            r"^\s*(?:rancang\s+data|bangun\s+data|kembangkan\s+data|pratinjau\s+data|"
            r"kembangkan\s+sistem|pratinjau\s+sistem|bangun\s+sistem)\b",
            t,
        ):
            return "kembangkan"
        if re.match(
            r"^\s*(?:simpanan|simpan\s+(?!file\b|berkas\b|catatan\b|tugas\b|env\b).+|"
            r"simpan)\s*$",
            t,
        ):
            return "simpan"
        if re.match(r"^\s*hapus\s+(?:prompt|konektor|data|sistem)\b", t):
            return "ekosistem_hapus"
        if re.search(r"\b(antrean|antrian|queue)\b", t):
            return "antrean"
        if re.search(r"\b(latar belakang|background|pekerja latar|latar)\b", t):
            return "latar"
        if re.match(
            r"^\s*(?:pakai|gunakan|pilih|aktifkan)\s+(?:sistem\s+ai\s+)?"
            r"(?:claude|deepseek|deep seek|grok|x ai|meta(?:\s+ai)?|llama|canva|"
            r"kimi(?:\s+k3)?|moonshot|qwen3?|ai\s*preneur|aipreneur|chatbot|"
            r"video|ringkas\s+ai|summary|gemini(?:\s+ai)?|google\s+ai|bard|"
            r"mistral(?:\s+ai)?|audit\s+kode|review\s+kode|mermaid|diagram(?:\s+ai)?|"
            r"peta\s+alur|flowchart)\b",
            t,
        ):
            return "ai_pakai"
        if re.match(r"^\s*(?:sistem\s+ai|daftar\s+ai|daftar\s+sistem|ai)\s*$", t):
            return "ai_sistem"
        if re.match(
            r"^\s*(?:ai\s+)?(?:claude(?:\s+pro)?|deepseek|deep seek|grok|x ai|"
            r"meta(?:\s+ai)?|llama|canva|desain|poster|kimi(?:\s+k3)?|moonshot|"
            r"qwen3?|ai\s*preneur|aipreneur|preneur|ai\s*chatbot|chatbot|bot|"
            r"ai\s*video\s*generator|video\s*generator|video|ringkas\s+ai|"
            r"summary\s+ai|summary|gemini(?:\s+ai)?|google\s+ai|bard|"
            r"mistral(?:\s+ai)?|audit\s+kode|review\s+kode|mermaid|diagram(?:\s+ai)?|"
            r"peta\s+alur|flowchart)\b",
            t,
        ):
            return "ai_sistem"
        if re.search(
            r"\b(update|upgrade|perbarui|perbaharui)\b|\b(daftar pembaruan|cek update)\b",
            t,
        ):
            return "update"
        if re.search(
            r"^\s*info\s+[\w./~-]+|\b(info|informasi|stat|detail)\b.*\b(file|berkas)\b",
            t,
        ):
            return "info_file"
        if re.search(
            r"\b(edit|ubah|ganti|replace|sisip)\b.*\b(file|berkas)\b|^\s*edit\s+file\b|\bhapus baris\b",
            t,
        ):
            return "edit_file"
        if re.search(r"\b(riwayat|history)\b", t):
            return "riwayat"
        if re.search(r"\b(statistik|ringkasan aktivitas)\b", t):
            return "statistik"
        if re.search(r"\b(nama saya|panggil saya|ganti nama)\b", t):
            return "nama"
        if re.search(r"\b(wiki|wikipedia|cari di internet|search web)\b", t):
            return "wiki"
        if re.search(r"\b(laporan|report|rekap)\b", t):
            return "laporan"
        if re.search(r"\b(ringkas|rangkum|summarize|summary)\b", t):
            return "ringkas"
        if re.search(
            r"\b(buat file|tulis file|simpan (ke )?file|buatkan file|write file|create file)\b",
            t,
        ):
            return "tulis_file"
        if re.search(r"\b(hapus file|delete file|hapus berkas)\b", t):
            return "hapus_file"
        if re.search(r"\b(baca file|baca dokumen|baca berkas|tampilkan isi)\b", t):
            return "baca_file"
        if re.search(r"\b(daftar file|lihat file|list file|isi workspace|ls)\b", t):
            return "daftar_file"
        if re.search(
            r"\b(pindah|pindahkan|pindahin)\b.*\b(tugas|task)\b|\btugas\s+pindah\b", t
        ):
            return "tugas_pindah"
        if re.search(r"\b(hapus|hapuskan)\b.*\b(tugas|task)\b|\bhapus\s*#?\d+\b", t):
            return "tugas_hapus"
        if re.search(
            r"\b(selesaikan|selesai|tandai|done|complete)\b.*\b(tugas|task)\b|^(selesai|done)\s*#?\d+",
            t,
        ):
            return "tugas_selesai"
        if re.search(
            r"\b(tambah|tambahkan|tambahin|buat|buatin|add|new)\b.*\b(tugas|task|todo)\b|^\s*todo\s+add\b",
            t,
        ):
            return "tugas_tambah"
        if re.search(r"\b(agenda|jadwal)\b.*\b(selesai|done)\b", t):
            return "agenda_selesai"
        if re.search(
            r"\b(jadwalkan|jadwalin|agenda baru|tambah agenda|tambah jadwal|ingatkan aku|ingatkan saya|schedule|meeting)\b",
            t,
        ) or (
            re.search(r"\b(agenda|jadwal)\b", t)
            and (waktu.parse_tanggal(t) or waktu.parse_jam(t))
        ):
            return "agenda_tambah"
        if re.search(r"\b(agenda|jadwal)\b", t):
            return "agenda_lihat"
        if re.search(r"\b(baca|lihat|tampilkan|buka)\b.*\b(catatan|note)\b", t):
            return "catatan_baca"
        if re.search(r"\b(hapus)\b.*\b(catatan|note)\b", t):
            return "catatan_hapus"
        if re.search(
            r"^(catatan|notes|daftar catatan|lihat catatan)\s*$|\b(daftar|lihat|tampilkan)\b.*\bcatatan\b",
            t,
        ):
            return "catatan_lihat"
        if re.search(r"\b(catat|catatkan|tulis catatan|note)\b|^\s*note\s+add\b", t):
            return "catatan_tambah"
        if re.search(r"\b(tugas|task|todo)\b", t):
            return "tugas_lihat"
        if re.search(r"\b(jalankan|eksekusi|run|execute|shell)\b", t):
            return "jalankan"
        if re.search(r"\b(cari|search|grep)\b", t):
            return "cari"
        if re.search(r"\b(hitung|kalkulator|calculate)\b|^[\s\d+\-*/().]+$", t):
            return "hitung"
        if re.search(r"\b(berapa)\b.*[\d+\-*/()]", t):
            return "hitung"
        if re.search(
            r"\b(buat|tulis|rancang|bangun|generate|develop|kerjakan|rekomendasikan|sarankan|usulkan|pratinjau|simulasi|dry.?run|timpa)\b.*"
            r"\b(script|prompt|pengaturan|config|konfigurasi|sistem|system|aplikasi|app|"
            r"teknologi|tech|program|kode)\b",
            t,
        ):
            return "bangun"
        if re.search(
            r"\b(buatkan|buat|bikin)\b.*\b(checklist|daftar|rencana|template|outline|kerangka)\b",
            t,
        ):
            return "buat_konten"
        return "tanya"

    # =====================================================================
    # Tugas
    # =====================================================================
    def _tugas_tambah(self, teks: str) -> str:
        t = teks.lower()
        prioritas = "sedang"
        if re.search(r"\b(prioritas tinggi|penting|urgent|mendesak|high)\b", t):
            prioritas = "tinggi"
        elif re.search(r"\b(prioritas rendah|rendah|low)\b", t):
            prioritas = "rendah"

        grup = "umum"
        cocok_grup = re.search(r"\b(?:grup|proyek|folder|kategori)\s+([\w-]+)", t)
        if not cocok_grup:
            cocok_grup = re.search(r"#([\w-]+)", t)
        if cocok_grup:
            grup = storage.slug_grup(cocok_grup.group(1))

        tanggal = waktu.parse_tanggal(t)
        jam = waktu.parse_jam(t)
        tenggat = tanggal if tanggal else None
        if tenggat and jam:
            tenggat = f"{tenggat} {jam}"

        judul = self._bersihkan(
            teks,
            r"^(?:tolong\s+)?(?:tambah|tambahkan|tambahin|buat|buatin|add|new)\s+(?:sebuah\s+)?"
            r"(?:tugas|task|todo)\s+(?:baru\s+)?(?:tentang\s+)?|"
            r"\b(?:grup|proyek|folder|kategori)\s+[\w-]+\b|#[\w-]+\b|"
            r"\b(prioritas\s+(?:tinggi|sedang|rendah)|penting|urgent|mendesak|high|low)\b|"
            r"\b(besok|lusa|hari ini|kemarin|senin|selasa|rabu|kamis|jumat|jum'at|sabtu|minggu|ahad|today|tomorrow)\b|"
            r"\b(jam|pukul)\s*\d{1,2}(?:[.:]\d{2})?\s*(pagi|siang|sore|malam|am|pm)?\b|"
            r"\b\d{1,2}[.:]\d{2}\s*(pagi|siang|sore|malam|am|pm)?\b|"
            r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b",
        )
        judul = judul.strip(" .,:;-")
        if not judul:
            return "Judul tugasnya apa? Contoh: `tambah tugas belajar besok jam 7 penting grup belajar`."

        tugas = self.l.tugas.tambah_tugas(judul, tenggat, prioritas, grup=grup)
        bagian = [f"✅ Tugas #{tugas['id']} tersimpan: **{tugas['judul']}**"]
        bagian.append(f"   Grup/folder: `{tugas['grup']}`")
        if tugas.get("terkait"):
            bagian.append(
                "   Berkaitan dengan: " + ", ".join(f"#{n}" for n in tugas["terkait"])
            )
        if tenggat:
            bagian.append(
                f"   Tenggat: {waktu.format_tanggal(str(tenggat)[:10])} {jam or ''}".rstrip()
            )
        bagian.append(f"   Prioritas: {prioritas}")
        return "\n".join(bagian)

    def _tugas_lihat(self, teks: str) -> str:
        t = teks.lower()
        status = "done" if re.search(r"\b(selesai|done|completed)\b", t) else ""
        grup = ""
        cocok_grup = re.search(r"\b(?:grup|proyek|folder|kategori)\s+([\w-]+)", t)
        if not cocok_grup:
            cocok_grup = re.search(r"#([\w-]+)", t)
        if cocok_grup:
            grup = storage.slug_grup(cocok_grup.group(1))
        daftar = self.l.tugas.daftar_tugas(status, grup)
        if not daftar:
            return (
                "Belum ada tugas"
                + (f" di grup `{grup}`" if grup else "")
                + ". Tambahkan dengan: `tambah tugas <judul> [besok] [jam 9] [grup nama]`."
            )
        judul = f"📋 Daftar tugas ({len(daftar)})" + (" — selesai" if status else "")
        if grup:
            judul += f" — grup `{grup}`"
        baris = [judul]
        grup_sekarang = ""
        for tugas in daftar:
            nama_grup = tugas.get("grup", "umum")
            if not grup and nama_grup != grup_sekarang:
                grup_sekarang = nama_grup
                baris.append(f"[{nama_grup}]")
            centang = "✅" if tugas["status"] == "done" else "⬜"
            tenggat = (
                f" | {waktu.format_tanggal(tugas['tenggat'][:10])}"
                if tugas["tenggat"]
                else ""
            )
            jam = tugas["tenggat"][11:] if len(tugas["tenggat"]) > 10 else ""
            baris.append(
                f"  {centang} #{tugas['id']} {tugas['judul']} [{tugas['prioritas']}]{tenggat} {jam}".rstrip()
            )
        baris.append(
            "Tandai selesai: `selesaikan tugas 1` · Pindah: `tugas pindah 1 ke grup nama`"
        )
        return "\n".join(baris)

    def _tugas_selesai(self, teks: str) -> str:
        angka = re.findall(r"\d+", teks)
        if not angka:
            return "Sebut nomor tugasnya, misalnya: `selesaikan tugas 1`."
        tugas = self.l.tugas.selesaikan_tugas(angka[0])
        if not tugas:
            return f"Tugas #{angka[0]} tidak ditemukan. Cek dengan `tugas`."
        return f"🎉 Tugas #{tugas['id']} — {tugas['judul']} — ditandai selesai."

    def _tugas_hapus(self, teks: str) -> str:
        angka = re.findall(r"\d+", teks)
        if not angka:
            return "Sebut nomor tugasnya, misalnya: `hapus tugas 2`."
        tugas = self.l.tugas.hapus_tugas(angka[0])
        if not tugas:
            return f"Tugas #{angka[0]} tidak ditemukan."
        return f"🗑️ Tugas #{tugas['id']} ({tugas['judul']}) dihapus."

    def _tugas_pindah(self, teks: str) -> str:
        angka = re.findall(r"\d+", teks)
        cocok_grup = re.search(r"\b(?:ke|menjadi)\s+(?:grup\s+)?([\w-]+)", teks, re.I)
        if not cocok_grup:
            cocok_grup = re.search(r"#([\w-]+)", teks)
        if not angka or not cocok_grup:
            return "Contoh: `tugas pindah 1 ke grup belajar`."
        tugas = self.l.tugas.pindah_tugas(angka[0], cocok_grup.group(1))
        if not tugas:
            return f"Tugas #{angka[0]} tidak ditemukan."
        return f"📁 Tugas #{tugas['id']} ({tugas['judul']}) dipindah ke folder `{tugas['grup']}`."

    # =====================================================================
    # Agenda
    # =====================================================================
    def _agenda_tambah(self, teks: str) -> str:
        t = teks.lower()
        tanggal = waktu.parse_tanggal(t) or waktu.hari_ini()
        jam = waktu.parse_jam(t) or ""
        kegiatan = self._bersihkan(
            teks,
            r"^(?:tolong\s+)?(?:jadwalkan|jadwalin|agenda baru|tambah agenda|tambah jadwal|ingatkan aku|ingatkan saya|schedule|meeting)\s+|"
            r"\b(jadwalkan|jadwalin|ingatkan aku|ingatkan saya|agenda baru|tambah agenda|tambah jadwal)\b|"
            r"\b(besok|lusa|hari ini|kemarin|senin|selasa|rabu|kamis|jumat|jum'at|sabtu|minggu|ahad|today|tomorrow)\b|"
            r"\b(jam|pukul)\s*\d{1,2}(?:[.:]\d{2})?\s*(pagi|siang|sore|malam|am|pm)?\b|"
            r"\b\d{1,2}[.:]\d{2}\s*(pagi|siang|sore|malam|am|pm)?\b|"
            r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b|"
            r"\b(penting|urgent|mendesak)\b",
        ).strip(" .,:;-")
        if not kegiatan:
            return "Acara apa yang ingin dijadwalkan? Contoh: `jadwalkan rapat besok jam 10`."
        item = self.l.tugas.tambah_agenda(kegiatan, tanggal, jam)
        kapan = waktu.format_tanggal(tanggal)
        return (
            f"📅 Agenda #{item['id']} tersimpan: {item['kegiatan']}\n"
            f"   {kapan} {jam}".rstrip()
        )

    def _agenda_lihat(self, teks: str) -> str:
        t = teks.lower()
        if re.search(r"\b(minggu ini|7 hari|pekan ini)\b", t):
            daftar = self.l.tugas.agenda_terdekat(7)
        else:
            daftar = self.l.tugas.daftar_agenda()
        if not daftar:
            return "Belum ada agenda. Contoh: `jadwalkan rapat senin jam 10`."
        baris = [f"📅 Agenda ({len(daftar)})"]
        for a in daftar:
            centang = "✅" if a["status"] == "done" else "⬜"
            baris.append(
                f"  {centang} #{a['id']} {waktu.format_tanggal(a['tanggal'])} {a['jam'] or ''} — {a['kegiatan']}".rstrip()
            )
        return "\n".join(baris)

    def _agenda_selesai(self, teks: str) -> str:
        angka = re.findall(r"\d+", teks)
        if not angka:
            return "Sebut nomor agenda, misalnya: `agenda 1 selesai`."
        item = self.l.tugas.selesaikan_agenda(angka[0])
        return (
            f"✅ Agenda #{angka[0]} ditandai selesai."
            if item
            else f"Agenda #{angka[0]} tidak ditemukan."
        )

    # =====================================================================
    # Catatan
    # =====================================================================
    def _catatan_tambah(self, teks: str) -> str:
        isi = re.sub(
            r"^\s*(?:tolong\s+)?(?:catat|catatkan|tulis catatan|note(?:\s+add)?)\s*",
            "",
            teks,
            flags=re.I,
        ).strip()
        if not isi:
            return "Isi catatannya apa? Contoh: `catat judul | isi catatan`."
        if "|" in isi:
            judul, isi = (bagian.strip() for bagian in isi.split("|", 1))
        elif ":" in isi[:80]:
            judul, isi = (bagian.strip() for bagian in isi.split(":", 1))
        else:
            kata = isi.split()
            judul = " ".join(kata[:5]) + ("…" if len(kata) > 5 else "")
        if not judul or not isi:
            return "Gunakan format: `catat Judul | isi catatan`."
        catatan = self.l.tugas.tambah_catatan(judul, isi)
        return f"📝 Catatan #{catatan['id']} tersimpan: **{catatan['judul']}**"

    def _catatan_lihat(self, teks: str) -> str:
        daftar = self.l.tugas.daftar_catatan()
        if not daftar:
            return "Belum ada catatan. Contoh: `catat Ide project | tulis pojok kanan atas`."
        baris = [f"📝 Catatan ({len(daftar)})"]
        for c in daftar:
            potong = c["isi"].replace("\n", " ")[:70]
            baris.append(
                f"  #{c['id']} {c['judul']} — {potong}{'…' if len(c['isi']) > 70 else ''}"
            )
        baris.append("Baca isi: `baca catatan 1`")
        return "\n".join(baris)

    def _catatan_baca(self, teks: str) -> str:
        angka = re.findall(r"\d+", teks)
        if not angka:
            return "Sebut nomor catatan, misalnya: `baca catatan 1`."
        c = self.l.tugas.baca_catatan(angka[0])
        if not c:
            return f"Catatan #{angka[0]} tidak ditemukan."
        return f"📝 **{c['judul']}** (#{c['id']})\n\n{c['isi']}"

    def _catatan_hapus(self, teks: str) -> str:
        angka = re.findall(r"\d+", teks)
        if not angka:
            return "Sebut nomor catatan, misalnya: `hapus catatan 1`."
        c = self.l.tugas.hapus_catatan(angka[0])
        return (
            f"🗑️ Catatan #{angka[0]} dihapus."
            if c
            else f"Catatan #{angka[0]} tidak ditemukan."
        )

    # =====================================================================
    # Dokumen
    # =====================================================================
    def _cari_path(self, teks: str, utamakan_ekstensi: bool = False) -> str:
        berkas = re.search(
            r"([\w./\\-]+\.(?:pdf|txt|md|csv|json|html?|py|log|yaml|yml))\b", teks, re.I
        )
        if utamakan_ekstensi and berkas:
            return berkas.group(1)
        kuot = re.search(r"[\"']([^\"']{1,200})[\"']", teks)
        if kuot:
            return kuot.group(1)
        if berkas:
            return berkas.group(1)
        return ""

    def _resolusi_dokumen(self, nama: str) -> Path:
        p = Path(nama).expanduser()
        if p.exists():
            return p
        for dasar in [
            Path.cwd(),
            self.l.workspace,
            self.l.workspace / "dokumen",
            self.l.workspace / "catatan",
            Path.home(),
        ]:
            calon = (dasar / nama).expanduser()
            if calon.exists():
                return calon
        return p

    def _ringkas(self, teks: str) -> str:
        nama = self._cari_path(teks)
        if not nama:
            return "Sebut file yang ingin diringkas. Contoh: `ringkas laporan.pdf`."
        if not self._minta_izin(
            "baca_file", f"Baca file untuk diringkas: {nama[:120]}"
        ):
            return "Dibatalkan (izin baca file ditolak)."
        try:
            path = self.l.alat.resolusi(nama)
            self.l.alat._izin(path, "Membaca")
            isi = docs.baca_dokumen(path)
            jumlah = int(self.l.konfigurasi.get("maks_kalimat_ringkas", 5))
            ringkasan = docs.ringkas(isi, jumlah)
            statistik = docs.statistik_teks(isi)
            target = docs.simpan_ringkasan(path, ringkasan, statistik, self.l.workspace)
            return (
                f"📄 Ringkasan `{path.name}` ({statistik['kata']} kata):\n\n{ringkasan}\n\n"
                f"💾 Disimpan ke: `{self._tampil(target)}`"
            )
        except (
            FileNotFoundError,
            IsADirectoryError,
            PermissionError,
            ValueError,
            OSError,
        ) as e:
            return f"⚠️ {e}"

    def _baca_file(self, teks: str) -> str:
        nama = self._cari_path(teks)
        if not nama:
            return "Sebut file yang ingin dibaca. Contoh: `baca file catatan/ide.txt`."
        try:
            path = self.l.alat.resolusi(nama)
            self.l.alat._izin(path, "Membaca")
            if not self._minta_izin("baca_file", f"Baca file: {nama[:120]}"):
                return "Dibatalkan (izin baca file ditolak)."
            isi = docs.baca_dokumen(path)
            if len(isi) > 6000:
                return f"{isi[:6000]}\n\n… (dipotong, {len(isi)} karakter total). Gunakan `ringkas {nama}` untuk ringkasan."
            return isi or "(file kosong)"
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"

    # =====================================================================
    # Aksi nyata
    # =====================================================================
    def _tulis_file(self, teks: str) -> str:
        nama = re.search(r"(?:file\s+)?([\w./\\-]+\.[a-zA-Z0-9]{1,8})\b", teks, re.I)
        if not nama:
            return 'Sebut nama file, misalnya: `buat file ide.txt dengan isi "hello dunia"`.'
        target_nama = nama.group(1)
        isi = ""
        kuot = re.search(
            r"(?:isi|berisi|berikut)\s*[:=]?\s*[\"']([^\"']*)[\"']", teks, re.I
        )
        if kuot:
            isi = kuot.group(1)
        elif ":" in teks:
            sesudah = teks.split(":", 1)[1]
            if re.search(r"\b(isi|berisi)\b", sesudah, re.I):
                isi = re.sub(r"^\s*(?:isi|berisi)\s*", "", sesudah, flags=re.I)
            elif len(sesudah.split()) > 1:
                isi = sesudah
        if not isi:
            isi = "# Catatan\n\n(tulis isi di sini)\n"
        # Kata "update"/"replace" di dalam isi file bukan perintah timpa.
        bagian_perintah = re.split(
            r"\b(?:dengan\s+isi|isi|berisi)\b", teks, maxsplit=1, flags=re.I
        )[0]
        timpa = bool(re.search(r"\b(timpa|replace|update)\b", bagian_perintah, re.I))
        try:
            path = self.l.alat.tulis(target_nama, isi, timpa=timpa)
            return (
                f"🛠️ File ditulis: `{self._tampil(path)}`\n"
                f"   {len(isi)} karakter ditulis. Buka dan koreksi langsung di file tersebut."
            )
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"

    def _daftar_file(self, teks: str) -> str:
        nama = (
            self._cari_path(teks)
            or re.sub(
                r"^\s*(?:daftar file|lihat file|list file|isi workspace|ls)\s*",
                "",
                teks,
                flags=re.I,
            ).strip()
        )
        try:
            target = self.l.alat.resolusi(nama or ".")
            baris = self.l.alat.daftar(nama or ".")
            return f"📁 Isi `{target}`: \n\n" + "\n".join(baris)
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"

    def _hapus_file(self, teks: str) -> str:
        nama = self._cari_path(teks)
        if not nama:
            return "Sebut file yang dihapus. Contoh: `hapus file ide.txt`."
        try:
            path = self.l.alat.hapus(nama)
            return f"🗑️ File dihapus: `{self._tampil(path)}`"
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"

    def _hitung(self, teks: str) -> str:
        ekspresi = re.sub(
            r"^\s*(?:tolong\s+)?(?:hitung(?:kan)?|kalkulator|calculate|berapa\s*(itu)?)\s*",
            "",
            teks,
            flags=re.I,
        ).strip(" =?")
        if not ekspresi:
            return "Apa yang dihitung? Contoh: `hitung 25 * 4 + 10`."
        try:
            hasil = self.l.alat.hitung(ekspresi)
            return f"🧮 {ekspresi} = **{hasil}**"
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError) as e:
            return f"⚠️ Tidak bisa menghitung: {e}"

    def _jalankan(self, teks: str) -> str:
        perintah = re.sub(
            r"^\s*(?:tolong\s+)?(?:jalankan|eksekusi|run|execute|shell)\s+",
            "",
            teks,
            flags=re.I,
        ).strip()
        if not perintah:
            return "Perintah apa? Contoh: `jalankan echo halo > out.txt`."
        if not self._minta_izin(
            "jalankan", f"Jalankan perintah di workspace? `{perintah}` [y/N] "
        ):
            return "Dibatalkan (perintah tidak dijalankan)."
        try:
            hasil = self.l.alat.jalankan(perintah)
            bagian = [f"⚙️ Perintah selesai (kode {hasil['kode']})."]
            if hasil["stdout"]:
                bagian.append("Output:\n" + hasil["stdout"][:4000])
            if hasil["stderr"]:
                bagian.append("Error:\n" + hasil["stderr"][:2000])
            return "\n\n".join(bagian)
        except (ValueError, TimeoutError) as e:
            return f"⚠️ {e}"

    def _cari(self, teks: str) -> str:
        query = re.sub(r"^\s*(?:cari|search|grep)\s+", "", teks, flags=re.I).strip()
        if not query:
            return "Cari apa? Contoh: `cari TODO`."
        path = None
        cocok = re.search(r"\s+(?:di|dalam)\s+([\w./~\\-]+)\s*$", query)
        if cocok:
            path = cocok.group(1)
            query = query[: cocok.start()].strip()
        try:
            hasil = self.l.alat.cari(query, path)
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"
        data = self.l.tugas.cari(query)
        baris = [
            f"🔎 Hasil pencarian '{query}'" + (f" di `{path}`" if path else "") + ":"
        ]
        if data:
            baris.append("\nData pribadi:")
            baris += [f"  [{jenis} #{id}] {ringkas}" for jenis, id, ringkas in data]
        if hasil:
            baris.append("\nFile:")
            baris += ["  " + h for h in hasil]
        if len(baris) == 1:
            baris.append("  (tidak ditemukan)")
        return "\n".join(baris)

    def _laporan(self, teks: str) -> str:
        try:
            path = self.l.alat.laporan(self.l.tugas)
            return f"📊 Laporan dibuat: `{self._tampil(path)}`\n   Berisi tugas, agenda, dan catatan terbaru."
        except OSError as e:
            return f"⚠️ Gagal membuat laporan: {e}"

    def _riwayat(self, teks: str) -> str:
        angka = re.findall(r"\d+", teks)
        jumlah = min(int(angka[0]), 50) if angka else 8
        items = self.l.tugas.riwayat(jumlah)
        if not items:
            return "Belum ada riwayat percakapan."
        baris = ["🕘 Riwayat terakhir:"]
        for item in items:
            peran = "Kamu" if item["peran"] == "kamu" else "Saya"
            potong = item["teks"].replace("\n", " ")[:80]
            baris.append(f"  {peran}: {potong}")
        return "\n".join(baris)

    def _statistik(self, teks: str) -> str:
        s = self.l.tugas.statistik()
        return (
            "📈 Statistik:\n"
            f"  Tugas: {s['tugas_selesai']} selesai / {s['tugas']} total\n"
            f"  Agenda: {s['agenda']}\n"
            f"  Catatan: {s['catatan']}"
        )

    # =====================================================================
    # Sistem AI (Claude, DeepSeek, Grok, Meta, Canva, Kimi, Qwen3, dll.)
    # =====================================================================
    def _ai_sistem(self, teks: str) -> str:
        if self.l.ai is None:
            return "Sistem AI tidak tersedia pada sesi ini."
        t = teks.strip()
        if re.match(r"^\s*(?:sistem\s+ai|daftar\s+ai|daftar\s+sistem|ai)\s*$", t, re.I):
            return self.l.ai.daftar()
        return self.l.ai.jalankan(t, t)

    def _ai_pakai(self, teks: str) -> str:
        if self.l.ai is None:
            return "Sistem AI tidak tersedia pada sesi ini."
        nama = re.sub(
            r"^\s*(?:pakai|gunakan|pilih|aktifkan)\s+(?:sistem\s+ai\s+)?",
            "",
            teks,
            flags=re.I,
        ).strip(" .,!")
        return self.l.ai.pilih(nama)

    # =====================================================================
    # Ekosistem: konektor, prompt, pengembangan, simpan/hapus
    # =====================================================================
    def _eks(self) -> Any | None:
        return self.l.ekosistem

    def _kem(self) -> Any | None:
        return self.l.kemampuan

    def _pen(self) -> Any | None:
        return self.l.penyamaran

    def _konektor(self, teks: str) -> str:
        eks = self._eks()
        if eks is None:
            return "Ekosistem tidak tersedia pada sesi ini."
        t = teks.strip()
        if re.match(
            r"^\s*(?:konektor|daftar\s+konektor|konektor\s+daftar)\s*$", t, re.I
        ):
            return eks.konektor_daftar()
        cocok = re.match(
            r"^\s*(?:hubungkan|sambungkan|tambah\s+konektor|konektor\s+tambah)\s+"
            r"(.+?)\s+(file|http)\s+(.+)$",
            t,
            re.I | re.S,
        )
        if cocok:
            return eks.konektor_tambah(cocok.group(1), cocok.group(2), cocok.group(3))
        cocok = re.match(
            r"^\s*(?:kirim\s+ke|konektor\s+kirim)\s+(.+?)\s*:\s*(.+)$", t, re.I | re.S
        )
        if cocok:
            return eks.konektor_kirim(cocok.group(1), cocok.group(2))
        cocok = re.match(
            r"^\s*(?:putus\s+konektor|cabut\s+konektor|hapus\s+konektor)\s+(.+)$",
            t,
            re.I,
        )
        if cocok:
            return eks.konektor_hapus(cocok.group(1))
        return (
            eks.konektor_daftar()
            + "\nContoh: `hubungkan aplikasi kasir file /tmp/kasir-inbox`, "
            "`kirim ke aplikasi kasir: tes pesan`, `putus konektor aplikasi kasir`."
        )

    def _prompt(self, teks: str) -> str:
        eks = self._eks()
        if eks is None:
            return "Ekosistem tidak tersedia pada sesi ini."
        t = teks.strip()
        if re.match(r"^\s*(?:daftar\s+prompt|prompt)\s*$", t, re.I):
            return eks.prompt_daftar()
        cocok = re.match(
            r"^\s*(?:tulis|simpan|buat)\s+prompt\s+(.+?)\s*[:]\s*(.+)$", t, re.I | re.S
        )
        if cocok:
            return eks.prompt_tulis(cocok.group(1), cocok.group(2))
        cocok = re.match(
            r"^\s*pakai\s+prompt\s+(.+?)(?:\s+(?:dengan\s+tugas|untuk)\s+(.+))?$",
            t,
            re.I,
        )
        if cocok:
            return eks.prompt_pakai(cocok.group(1), cocok.group(2) or "")
        cocok = re.match(r"^\s*hapus\s+prompt\s+(.+)$", t, re.I)
        if cocok:
            return eks.prompt_hapus(cocok.group(1))
        return (
            eks.prompt_daftar()
            + "\nContoh: `tulis prompt reviewer: ...`, `pakai prompt reviewer ...`."
        )

    def _kembangkan(self, teks: str) -> str:
        eks = self._eks()
        if eks is None:
            return "Ekosistem tidak tersedia pada sesi ini."
        t = teks.strip()
        pratinjau = bool(re.search(r"\bpratinjau\b", t, re.I))
        cocok = re.match(
            r"^\s*(?:rancang|bangun|kembangkan|pratinjau)\s+data\s+(.+?)"
            r"(?:\s+(?:dengan\s+field|field)\s+(.+))?$",
            t,
            re.I | re.S,
        )
        if cocok:
            return eks.data_rancang(cocok.group(1), cocok.group(2) or "", pratinjau)
        cocok = re.match(
            r"^\s*(?:rancang|bangun|kembangkan|pratinjau)\s+sistem\s+(.+?)"
            r"(?:\s+(?:dengan\s+modul|modul)\s+(.+))?$",
            t,
            re.I | re.S,
        )
        if cocok:
            return eks.sistem_rancang(cocok.group(1), cocok.group(2) or "", pratinjau)
        return "Mau mengembangkan apa? Contoh: `rancang data kontak field nama:teks, telepon:teks`."

    def _rancang_data(self, teks: str) -> str:
        return self._kembangkan("rancang data " + teks)

    def _rancang_sistem(self, teks: str) -> str:
        return self._kembangkan("rancang sistem " + teks)

    def _simpan(self, teks: str) -> str:
        eks = self._eks()
        if eks is None:
            return "Ekosistem tidak tersedia pada sesi ini."
        label = re.sub(
            r"^\s*(?:simpanan|simpan\s+state|simpan\s+ekosistem|simpan\s+versi|"
            r"simpan\s+sekarang|simpan)\s*",
            "",
            teks,
            flags=re.I,
        ).strip()
        return eks.simpan(label)

    def _ekosistem_hapus(self, teks: str) -> str:
        eks = self._eks()
        if eks is None:
            return "Ekosistem tidak tersedia pada sesi ini."
        cocok = re.match(
            r"^\s*hapus\s+(prompt|konektor|data|sistem)\s+(.+)$", teks.strip(), re.I
        )
        if not cocok:
            return "Contoh: `hapus prompt reviewer`, `hapus data kontak`."
        jenis, nama = cocok.group(1).lower(), cocok.group(2)
        return {
            "prompt": eks.prompt_hapus,
            "konektor": eks.konektor_hapus,
            "data": eks.data_hapus,
            "sistem": eks.sistem_hapus,
        }[jenis](nama)

    def _ekosistem(self, teks: str) -> str:
        eks = self._eks()
        return (
            eks.status()
            if eks is not None
            else "Ekosistem tidak tersedia pada sesi ini."
        )

    # =====================================================================
    # Kemampuan lanjutan: suara, lampiran, jaringan, riset, keamanan
    # =====================================================================
    def _kemampuan_status(self, teks: str) -> str:
        kem = self._kem()
        return (
            kem.status()
            if kem is not None
            else "Kemampuan lanjutan tidak tersedia pada sesi ini."
        )

    def _suara(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Kemampuan suara tidak tersedia pada sesi ini."
        t = teks.strip()
        if re.match(r"^\s*(?:deteksi\s+suara|suara\s+deteksi)\b", t, re.I):
            return kem.suara_deteksi()
        if re.match(
            r"^\s*(?:dengarkan\s+suara|perintah\s+suara|suara\s+perintah)\b", t, re.I
        ):
            return kem.suara_perintah()
        if re.match(r"^\s*bicara\b", t, re.I):
            isi = re.sub(r"^\s*bicara\s*", "", t, flags=re.I).strip()
            return kem.suara_bicara(isi)
        return kem.suara_status()

    def _lampiran(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Kemampuan lampiran tidak tersedia."
        t = teks.strip()
        cocok = re.match(r"^\s*(?:baca|lihat)\s+lampiran\s+(.+)$", t, re.I)
        if cocok:
            return kem.lampiran_baca(cocok.group(1))
        if re.match(r"^\s*(?:hapus\s+)?lampiran\s*$", t, re.I):
            return kem.lampiran_daftar()
        if re.match(r"^\s*daftar\s+lampiran\s*$", t, re.I):
            return kem.lampiran_daftar()
        return kem.lampiran_daftar()

    def _cari_data(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Pencarian data tidak tersedia."
        kata = re.sub(
            r"^\s*(?:cari\s+data|cari\s+lokal|telusuri\s+data)\s*",
            "",
            teks,
            flags=re.I,
        ).strip()
        return kem.cari_data(kata)

    def _jaringan(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Pemindaian jaringan tidak tersedia."
        t = teks.strip()
        pindai = re.match(
            r"^\s*(?:cari|pindai|scan)\s+(?:perangkat|jaringan)(?:\s+(.+))?$",
            t,
            re.I,
        )
        if pindai:
            return kem.jaringan_cari((pindai.group(1) or "").strip())
        hubung = re.match(
            r"^\s*(?:hubungkan|sambungkan)\s+(?:perangkat|jaringan)\s+(.+)$", t, re.I
        )
        if hubung:
            return kem.jaringan_hubungkan(hubung.group(1).strip())
        return kem.jaringan_daftar()

    def _pembelajaran(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Pembelajaran tidak tersedia."
        t = teks.strip()
        lupa = re.match(r"^\s*(?:lupa|hapus)\s+pelajaran\s+(.+)$", t, re.I)
        if lupa:
            return kem.pembelajaran_hapus(lupa.group(1))
        if re.match(
            r"^\s*(?:pelajaran|apa\s+yang\s+dipelajari|daftar\s+pelajaran)\s*$",
            t,
            re.I,
        ):
            return kem.pembelajaran_daftar()
        return kem.pembelajaran_tambah(t)

    def _dokumen(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Pengelolaan dokumen tidak tersedia."
        t = teks.strip()
        ringkas = re.match(r"^\s*ringkas\s+dokumen\s+(.+)$", t, re.I)
        if ringkas:
            return kem.ringkas_dokumen(ringkas.group(1))
        baca = re.match(r"^\s*baca\s+(?:catatan|dokumen)\s+(.+)$", t, re.I)
        if baca:
            return kem.catat_baca(baca.group(1))
        if re.match(
            r"^\s*(?:daftar\s+dokumen|daftar\s+catatan|dokumen|catatan)\s*$", t, re.I
        ):
            return kem.catat_daftar()
        return kem.catat_tulis(t)

    def _ringkas_rapat(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Ringkasan rapat tidak tersedia."
        sumber = re.sub(
            r"^\s*ringkas\s+rapat(?:\s+dari)?\s*", "", teks, flags=re.I
        ).strip()
        return kem.ringkas_rapat(sumber)

    def _pertanyaan(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Pembuat daftar pertanyaan tidak tersedia."
        topik = re.sub(
            r"^\s*(?:daftar\s+pertanyaan|buat\s+pertanyaan|pertanyaan)\s*",
            "",
            teks,
            flags=re.I,
        ).strip()
        return kem.pertanyaan_buat(topik)

    def _riset(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Riset tidak tersedia."
        topik = re.sub(r"^\s*riset(?:kan)?\s*", "", teks, flags=re.I).strip()
        return kem.riset_jalankan(topik)

    def _hukum(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Pencarian rujukan hukum tidak tersedia."
        topik = re.sub(
            r"^\s*(?:dasar\s+hukum|cari\s+hukum|rujukan\s+hukum)\s*",
            "",
            teks,
            flags=re.I,
        ).strip()
        return kem.dasar_hukum(topik)

    def _analisis(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Analisis tidak tersedia."
        jenis = "rekomendasi"
        if re.match(r"^\s*kritik\b", teks, re.I):
            jenis = "kritik"
        elif re.match(r"^\s*saran\b", teks, re.I):
            jenis = "saran"
        topik = re.sub(
            r"^\s*(?:rekomendasi|saran|kritik)(?:kan)?\s*", "", teks, flags=re.I
        ).strip()
        topik = re.sub(r"^(?:untuk|tentang|terhadap)\s+", "", topik, flags=re.I)
        return kem.analisis_buat(jenis, topik)

    def _keamanan(self, teks: str) -> str:
        kem = self._kem()
        if kem is None:
            return "Sistem keamanan tidak tersedia."
        t = teks.strip()
        if re.match(r"^\s*(?:status\s+keamanan|keamanan)\s*$", t, re.I):
            return kem.keamanan_status()
        pindai = re.match(r"^\s*antivirus\s+pindai(?:\s+(.+))?$", t, re.I)
        if pindai:
            return kem.antivirus_pindai((pindai.group(1) or "").strip())
        karantina = re.match(r"^\s*antivirus\s+karantina\s+(.+)$", t, re.I)
        if karantina:
            return kem.antivirus_karantina(karantina.group(1))
        pulih = re.match(r"^\s*antivirus\s+pulihkan\s+(.+)$", t, re.I)
        if pulih:
            return kem.antivirus_pulihkan(pulih.group(1))
        aktif = re.match(r"^\s*antivirus\s+aktif\s+(true|false|1|0)\s*$", t, re.I)
        if aktif:
            return kem.antivirus_atur(aktif.group(1).lower() in {"true", "1"})
        if re.match(r"^\s*(?:antivirus|status\s+antivirus)\s*$", t, re.I):
            return kem.antivirus_status()
        tambah = re.match(r"^\s*adsblock\s+tambah\s+(.+)$", t, re.I)
        if tambah:
            return kem.adsblock_atur(tambah=tambah.group(1))
        hapus = re.match(r"^\s*adsblock\s+hapus\s+(.+)$", t, re.I)
        if hapus:
            return kem.adsblock_atur(hapus=hapus.group(1))
        ads_aktif = re.match(r"^\s*adsblock\s+aktif\s+(true|false|1|0)\s*$", t, re.I)
        if ads_aktif:
            return kem.adsblock_atur(aktif=ads_aktif.group(1).lower() in {"true", "1"})
        return kem.adsblock_status()

    # =====================================================================
    # Penyamaran tampilan & privasi lokal
    # =====================================================================
    def _penyamaran(self, teks: str) -> str:
        pen = self._pen()
        if pen is None:
            return "Sistem penyamaran tidak tersedia pada sesi ini."
        mentah = " ".join(str(teks or "").strip().lower().split())
        pin = re.search(r"\b\d{4,12}\b", mentah)
        angka = pin.group(0) if pin else ""

        if mentah in {
            "penyamaran",
            "privasi",
            "samaran",
            "spy",
            "mode spy",
            "mode penyamaran",
            "mode privasi",
            "status penyamaran",
            "status privasi",
            "penyamaran_status",
        }:
            return pen.status()
        if mentah in {
            "penyamaran aktif",
            "penyamaran_aktif",
            "aktifkan penyamaran",
            "nyalakan penyamaran",
            "mode spy aktif",
            "aktifkan mode spy",
            "aktifkan privasi",
        }:
            return pen.aktifkan(angka)
        if mentah in {
            "penyamaran mati",
            "penyamaran_mati",
            "nonaktifkan penyamaran",
            "matikan penyamaran",
            "mode spy mati",
            "matikan mode spy",
        }:
            return pen.nonaktifkan(angka)
        if re.match(r"^(atur\s+pin|atur_pin)\b", mentah):
            return pen.atur_pin(angka)
        if mentah in {"hapus pin", "hapus_pin"}:
            return pen.atur_pin("")
        if re.match(r"^(buka\s+chat|buka_chat)\b", mentah):
            return pen.buka(angka)
        if mentah in {"sembunyikan chat", "sembunyikan_chat"}:
            return pen.sembunyikan()
        if re.match(r"^(tampilkan\s+chat|tampilkan_chat)\b", mentah):
            return pen.tampilkan(angka)
        if mentah in {
            "bersihkan jejak",
            "hapus jejak",
            "bersihkan_jejak",
            "hapus_jejak",
        }:
            return pen.bersihkan()
        if re.match(r"^(nama\s+samar|nama_samar)\b", mentah):
            nama = re.sub(r"^nama[\s_]+samar\s*", "", teks.strip(), flags=re.I).strip()
            return pen.nama_samar(nama)
        if mentah in {"vault", "vault daftar", "daftar vault", "vault_daftar"}:
            return pen.vault_daftar()
        simpan = re.match(
            r"^vault[\s_]+simpan\s+(\S+)\s+(.+?)\s+(\d{4,12})$",
            teks.strip(),
            flags=re.I | re.S,
        )
        if simpan:
            return pen.vault_simpan(simpan.group(1), simpan.group(2), simpan.group(3))
        buka = re.match(
            r"^vault[\s_]+buka\s+(\S+)\s+(\d{4,12})$", teks.strip(), flags=re.I
        )
        if buka:
            return pen.vault_buka(buka.group(1), buka.group(2))
        hapus = re.match(r"^vault[\s_]+hapus\s+(\S+)$", teks.strip(), flags=re.I)
        if hapus:
            return pen.vault_hapus(hapus.group(1))
        rar = re.match(
            r"^rar[\s_]+aman\s+(\d{4,12})(?:\s+(.+))?$", teks.strip(), flags=re.I
        )
        if rar:
            return pen.rar_aman("aman", rar.group(1), rar.group(2) or "")
        atur = re.match(
            r"^(?:penyamaran[\s_]+)?(riwayat|bersih|biometrik)[\s_]+"
            r"(true|false|1|0|aktif|mati|iya|tidak)$",
            mentah,
        )
        if atur:
            kunci, nilai = atur.group(1), atur.group(2)
            nyala = nilai in {"true", "1", "aktif", "iya"}
            # "riwayat mati" berarti penulisan riwayat dimatikan.
            return pen.atur(kunci, (not nyala) if kunci == "riwayat" else nyala)
        return (
            "Perintah penyamaran tidak dikenal. Contoh: `penyamaran`, "
            "`penyamaran aktif`, `atur pin 1234`, `vault simpan Catatan isi 1234`, "
            "`vault buka Catatan 1234`, `rar aman 1234`."
        )

    # =====================================================================
    # Identitas & Nomor (lokal + konektor GitHub/web opsional)
    # =====================================================================
    def _ident(self) -> Any | None:
        return self.l.identitas

    def _identitas(self, teks: str) -> str:
        ident = self._ident()
        if ident is None:
            return "Sistem identitas tidak tersedia pada sesi ini."
        t = str(teks or "").strip()
        if re.match(
            r"^(?:identitas|truecaller|pencarian\s+nomor|status\s+identitas)\s*$",
            t,
            flags=re.I,
        ):
            return ident.status()
        kontak = re.match(r"^impor\s+kontak\s+(.+)$", t, flags=re.I | re.S)
        if kontak:
            return ident.impor_kontak(kontak.group(1).strip())
        log = re.match(r"^impor\s+log\s+(.+)$", t, flags=re.I | re.S)
        if log:
            return ident.impor_log(log.group(1).strip())
        lokal = re.match(r"^cari\s+nomor\s+(\d+)$", t, flags=re.I)
        if lokal:
            return ident.cari(lokal.group(1))
        online = re.match(r"^cari\s+online\s+(\d+)$", t, flags=re.I)
        if online:
            return ident.cari_online(online.group(1))
        github = re.match(r"^github\s+(\S+)\s+(.+)$", t, flags=re.I | re.S)
        if github:
            return ident.github(github.group(1), github.group(2).strip())
        aliran = re.match(r"^aliran\s+(.+)$", t, flags=re.I | re.S)
        if aliran:
            return ident.aliran(aliran.group(1).strip())
        return (
            "Perintah identitas tidak dikenal. Contoh: `identitas`, "
            "`impor kontak kontak.vcf`, `cari nomor 08123456789`, "
            "`cari online 08123456789`, `github officesolutionid-tech/Monday README.md`, "
            "`aliran listrik padam`."
        )

    # =====================================================================
    # Ruang Kerja: Python, Java, JSON, C++, Termux, Explorer
    # =====================================================================
    def _rk(self) -> Any | None:
        return self.l.ruangkerja

    def _ruangkerja(self, teks: str) -> str:
        rk = self._rk()
        if rk is None:
            return "Ruang kerja tidak tersedia pada sesi ini."
        t = str(teks or "").strip()
        if re.match(
            r"^(?:toolchain|ruang\s+kerja|status\s+toolchain)\s*$", t, flags=re.I
        ):
            return rk.status()
        if re.match(r"^(?:deteksi|cek\s+toolchain)\s*$", t, flags=re.I):
            return rk.deteksi()
        python = re.match(r"^python\s+(.+)$", t, flags=re.I | re.S)
        if python:
            return rk.jalankan_python(python.group(1).strip())
        java = re.match(r"^java\s+(.+)$", t, flags=re.I | re.S)
        if java:
            return rk.kompilasi_java(java.group(1).strip())
        cpp = re.match(r"^(?:cpp|c\+\+)\s+(.+)$", t, flags=re.I | re.S)
        if cpp:
            return rk.kompilasi_cpp(cpp.group(1).strip())
        json = re.match(r"^json\s+(.+)$", t, flags=re.I | re.S)
        if json:
            return rk.json_valid(json.group(1).strip())
        termux = re.match(r"^termux\s+(.+)$", t, flags=re.I | re.S)
        if termux:
            return rk.termux(termux.group(1).strip())
        explorer = re.match(r"^explorer\s+(.+)$", t, flags=re.I | re.S)
        if explorer:
            bagian = explorer.group(1).strip().split(None, 2)
            aksi = bagian[0].lower()
            jalur = bagian[1] if len(bagian) > 1 else ""
            isi = bagian[2] if len(bagian) > 2 else ""
            return rk.explorer(aksi, jalur, isi)
        return (
            "Perintah ruang kerja tidak dikenal. Contoh: `toolchain`, `deteksi`, "
            '`python print(25*4)`, `json {"a":1}`, `termux termux-info`, '
            "`explorer daftar`."
        )

    # =====================================================================
    # Hak akses: root/superuser, UEFI, uji APK
    # =====================================================================
    def _ha(self) -> Any | None:
        return self.l.hakakses

    def _hakakses(self, teks: str) -> str:
        ha = self._ha()
        if ha is None:
            return "Sistem hak akses tidak tersedia pada sesi ini."
        t = str(teks or "").strip()
        if re.match(
            r"^(?:hak\s*akses|hakakses|superuser|root|status\s+akses)\s*$",
            t,
            flags=re.I,
        ):
            return ha.status()
        if re.match(r"^(?:periksa\s+akses|periksa|cek\s+akses)\s*$", t, flags=re.I):
            return ha.periksa()
        if re.match(r"^(?:uefi|secure\s+boot|status\s+uefi)\s*$", t, flags=re.I):
            return ha.uefi()
        apk = re.match(r"^(?:uji\s+apk|apk)(?:\s+(.+))?$", t, flags=re.I | re.S)
        if apk:
            return ha.apk((apk.group(1) or "").strip())
        root = re.match(r"^jalankan\s+root\s+(.+)$", t, flags=re.I | re.S)
        if root:
            return ha.jalankan(root.group(1).strip(), privileged=True)
        biasa = re.match(r"^jalankan\s+(.+)$", t, flags=re.I | re.S)
        if biasa:
            return ha.jalankan(biasa.group(1).strip(), privileged=False)
        return (
            "Perintah hak akses tidak dikenal. Contoh: `hakakses`, `periksa akses`, "
            "`uefi`, `uji apk`, `jalankan root id`."
        )

    # =====================================================================
    # Asisten Serbaguna: baca, buat, bangun, tulis, ekspresikan, ekstrak,
    # perbaiki, jalankan, simpan, kunci, compile, bandingkan, dan uji.
    # =====================================================================
    def _serb(self) -> Any | None:
        return self.l.serbaguna

    @staticmethod
    def _serb_args(teks: str) -> list[str]:
        try:
            return shlex.split(teks)
        except ValueError:
            return str(teks or "").split()

    def _serbaguna(self, teks: str) -> str:
        s = self._serb()
        if s is None:
            return "Asisten Serbaguna tidak tersedia pada sesi ini."
        t = str(teks or "").strip()
        if not t or re.match(r"^(?:serbaguna|status\s+serbaguna)\s*$", t, re.I):
            return s.status()
        pustaka = re.match(r"^pustaka(?:\s+(.+))?$", t, re.I | re.S)
        if pustaka:
            return s.pustaka((pustaka.group(1) or "").strip().strip('"'))
        if re.match(r"^format(?:\s+(?:file|dokumen|info))?\s*$", t, re.I):
            return s.format_info()
        percakapan = re.match(
            r"^(?:serbaguna\s+)?percakapan(?:\s+(.+))?$", t, re.I | re.S
        )
        if percakapan:
            return s.percakapan((percakapan.group(1) or "").strip().strip('"'))

        bersih = re.sub(r"^serbaguna\s+", "", t, flags=re.I).strip()
        args = self._serb_args(bersih)
        if not args:
            return s.status()
        alur = args[0].lower()
        sisa = args[1:]
        gabung = " ".join(sisa).strip()

        if alur in {"status", "bantuan", "bantu"}:
            return s.status()
        if alur in {"format", "format_file"}:
            return s.format_info()
        if alur in {"baca", "baca_file"} and sisa:
            return s.baca(sisa[0])
        if alur == "buat" and len(sisa) >= 2:
            return s.buat(sisa[0], sisa[1], " ".join(sisa[2:]))
        if alur == "bangun":
            jenis = "aplikasi"
            topik = gabung
            if sisa and sisa[0].lower() in {
                "aplikasi",
                "app",
                "website",
                "web",
                "sistem",
                "system",
                "teknologi",
                "prompt",
                "pengaturan",
                "config",
                "script",
                "kode",
            }:
                jenis = sisa[0].lower()
                topik = " ".join(sisa[1:])
            return s.bangun(jenis, topik, pratinjau="pratinjau" in sisa)
        if alur == "tulis" and len(sisa) >= 2:
            return s.tulis(sisa[0], sisa[1], " ".join(sisa[2:]))
        if alur in {"ekspresikan", "ubah"}:
            pola = re.match(
                r"^(?:(\S+)\s+(?:ke|jadi)\s+(\S+)|(.+?)\s+jadi\s+(\S+))\s+(.+)$",
                gabung,
                re.I | re.S,
            )
            if not pola:
                return s.ekspresikan("teks", "tabel", gabung)
            dari = pola.group(1) or "teks"
            ke = pola.group(2) or pola.group(4)
            isi = pola.group(3) or pola.group(5)
            return s.ekspresikan(dari, ke, isi)
        if alur in {"ekstrak", "ekstraksi"} and sisa:
            return s.ekstrak(sisa[0], " ".join(sisa[1:]))
        if alur == "perbaiki" and sisa:
            return s.perbaiki(sisa[0], " ".join(sisa[1:]))
        if alur == "jalankan" and gabung:
            return s.jalankan(gabung)
        if alur == "simpan" and len(sisa) >= 3:
            return s.simpan(sisa[0], sisa[1], " ".join(sisa[2:]))
        if alur == "kunci" and sisa:
            return s.kunci(sisa[0])
        if alur == "buka" and len(sisa) >= 2 and sisa[0].lower() == "kunci":
            return s.buka_kunci(sisa[1])
        if alur == "compile" and sisa:
            return s.compile(sisa[0], final="final" in [x.lower() for x in sisa[1:]])
        if alur in {"bandingkan", "compare"} and len(sisa) >= 2:
            return s.bandingkan(sisa[0], sisa[1])
        if alur in {"uji", "test", "tes"} and sisa:
            return s.uji(sisa[0])
        if alur == "kirim" and len(sisa) >= 2:
            return s.kirim(sisa[0], " ".join(sisa[1:]))
        return (
            "Perintah serbaguna tidak dikenal. Contoh: `serbaguna`, "
            "`serbaguna baca catatan.md`, `serbaguna buat teks ide.md isi`, "
            "`serbaguna ekstrak laporan.pdf nama`, `serbaguna bandingkan a.txt b.txt`, "
            "`serbaguna uji hasil.docx`, `pustaka`."
        )

    # =====================================================================
    # Registry tools terpusat (termasuk Perplexity AI)
    # =====================================================================
    def _tools(self, teks: str) -> str:
        filter_nama = re.sub(
            r"^\s*(?:tools|daftar\s+tools?|tool\s+list|🧰)\s*", "", teks, flags=re.I
        ).strip()
        return tools_registry.daftar(filter_nama)

    def _tool(self, teks: str) -> str:
        cocok = re.match(
            r"^\s*(?:tool|panggil\s+tool|jalankan\s+tool|invoke)\s+(\S+)\s*(.*)$",
            teks,
            flags=re.I | re.S,
        )
        if not cocok:
            return "Tool apa? Contoh: `tool hitung 25*4` atau `tool perplexity energi surya`."
        nama, argumen = cocok.group(1), cocok.group(2).strip()
        alat = tools_registry.ambil(nama)
        if alat is None:
            mirip = [
                item.nama
                for item in tools_registry.ALAT
                if nama in item.nama or item.nama.startswith(nama)
            ][:5]
            saran = f" Mungkin maksudmu: {', '.join(mirip)}." if mirip else ""
            return f"Tool '{nama}' tidak terdaftar.{saran} Ketik `tools` untuk daftar lengkap."
        metode = getattr(self, alat.sasaran, None)
        if metode is None:
            return f"Tool '{alat.nama}' terdaftar tapi pelaksananya tidak tersedia."
        # Handler kelompok menerima perintah lengkap, bukan argumen mentah.
        # Contoh: `tool python print(25*4)` diteruskan sebagai `python print(25*4)`.
        if alat.sasaran in {
            "_penyamaran",
            "_identitas",
            "_ruangkerja",
            "_hakakses",
            "_serbaguna",
        }:
            kunci = tools_registry.normal(nama)
            prefiks = {
                "atur_pin": "atur pin",
                "buka_chat": "buka chat",
                "tampilkan_chat": "tampilkan chat",
                "hapus_pin": "hapus pin",
                "bersihkan_jejak": "bersihkan jejak",
                "nama_samar": "nama samar",
                "vault_simpan": "vault simpan",
                "vault_buka": "vault buka",
                "vault_hapus": "vault hapus",
                "rar_aman": "rar aman",
                "truecaller": "identitas",
                "impor_kontak": "impor kontak",
                "impor_log": "impor log",
                "cari_nomor": "cari nomor",
                "cari_online_nomor": "cari online",
                "periksa_akses": "periksa akses",
                "uji_apk": "uji apk",
                "jalankan_root": "jalankan root",
                "serb_baca": "serbaguna baca",
                "serb_buat": "serbaguna buat",
                "serb_bangun": "serbaguna bangun",
                "serb_tulis": "serbaguna tulis",
                "serb_ekspresikan": "serbaguna ekspresikan",
                "serb_ekstrak": "serbaguna ekstrak",
                "serb_perbaiki": "serbaguna perbaiki",
                "serb_jalankan": "serbaguna jalankan",
                "serb_simpan": "serbaguna simpan",
                "serb_kunci": "serbaguna kunci",
                "serb_buka_kunci": "serbaguna buka kunci",
                "serb_compile": "serbaguna compile",
                "serb_bandingkan": "serbaguna bandingkan",
                "serb_uji": "serbaguna uji",
                "serb_kirim": "serbaguna kirim",
                "serb_format": "serbaguna format",
                "serb_percakapan": "serbaguna percakapan",
                "pustaka": "pustaka",
            }.get(kunci, kunci.replace("_", " "))
            if not argumen.lower().startswith(prefiks.lower()):
                argumen = (prefiks + (" " + argumen if argumen else "")).strip()
        try:
            # Kembalikan hasil apa adanya supaya perilaku perintah lama tidak berubah.
            return str(metode(argumen))
        except Exception as e:
            return f"⚠️ Tool {alat.nama} gagal ({type(e).__name__}: {e})."

    def _perplexity(self, teks: str) -> str:
        pertanyaan = re.sub(
            r"^\s*(?:perplexity\s+ai|perplexity|tanya\s+perplexity|riset\s+web|"
            r"cari_perplexity|tanya_perplexity)\s*",
            "",
            teks,
            flags=re.I,
        ).strip()
        if not pertanyaan:
            return (
                "🔎 Tool Perplexity AI — riset dengan kutipan sumber.\n"
                "Contoh: `perplexity energi surya di Indonesia`\n"
                "Pasang key: `atur env PERPLEXITY_API_KEY <key>` (atau gunakan `tool perplexity ...`)."
            )
        online = self.l.online
        if online is None:
            return "Tool Perplexity tidak tersedia pada sesi ini."
        try:
            hasil = online.tanya_perplexity(pertanyaan)
        except Exception as e:
            ringkas = ""
            try:
                ringkas = (
                    online.cari_web(pertanyaan) if hasattr(online, "cari_web") else ""
                )
            except Exception:
                pass
            pesan = (
                f"⚠️ Perplexity belum bisa dipakai ({type(e).__name__}). "
                "Pasang dengan `atur env PERPLEXITY_API_KEY <key>`."
            )
            if ringkas:
                pesan += "\n\n🔎 Sementara ini, ringkasan web gratis:\n" + ringkas
            return pesan
        jawaban = str(
            hasil.get("jawaban", "") if isinstance(hasil, dict) else hasil
        ).strip()
        if not jawaban:
            return "Perplexity mengembalikan jawaban kosong. Coba kata kunci lain."
        baris = [f"🔎 Perplexity AI — {pertanyaan}", "", jawaban]
        sumber = hasil.get("sumber", []) if isinstance(hasil, dict) else []
        if sumber:
            baris += ["", "Sumber:"]
            baris += [f"  • {str(s).strip()}" for s in sumber[:10] if str(s).strip()]
        return "\n".join(baris)

    # =====================================================================
    # Latar belakang, perangkat & izin
    # =====================================================================
    def _latar(self, teks: str) -> str:
        if self.l.latar is None:
            return "Pekerja latar tidak tersedia pada sesi ini."
        t = teks.lower()
        if re.search(r"\b(mati|stop|nonaktif|hentikan)\b", t):
            return self.l.latar.aktifkan(False)
        if re.search(r"\b(aktif|nyala|start|jalankan|hidupkan)\b", t):
            return self.l.latar.aktifkan(True)
        if re.search(r"\b(interval|tiap|setiap)\b", t):
            angka = re.findall(r"\d+", t)
            if angka:
                return self.l.latar.atur_interval(int(angka[0]))
            return "Contoh: `latar interval 30` (detik)."
        if re.search(r"\b(proses|sinkron|flush)\b", t):
            return self.l.latar.proses_antrean()
        return self.l.latar.ringkas()

    def _antrean(self, teks: str) -> str:
        if self.l.latar is None:
            return "Antrean latar tidak tersedia pada sesi ini."
        t = teks.lower()
        if re.search(r"\b(proses|jalankan|sinkron|flush)\b", t):
            return self.l.latar.proses_antrean()
        items = self.l.latar.state.get("antrean", [])
        if not items:
            return "📥 Antrean latar kosong."
        baris = [f"📥 Antrean latar ({len(items)})"]
        for item in items:
            baris.append(f"  • {item.get('perintah', '')[:90]}")
        baris.append("Proses dengan: `proses antrean`")
        return "\n".join(baris)

    def _perangkat(self, teks: str) -> str:
        if self.l.perangkat is None:
            return "Manajer perangkat tidak tersedia pada sesi ini."
        t = teks.lower()
        if re.search(r"\b(kode|baru|ganti)\b", t):
            return f"🔑 Kode pasangan baru: **{self.l.perangkat.kode_baru()}**"
        if re.search(r"\b(hapus|putus|cabut)\b", t):
            token = re.search(r"\b(mny_[\w-]+)", teks)
            if not token:
                return "Sebut token perangkat, misalnya: `perangkat hapus mny_xxxx`."
            return (
                "✅ Perangkat diputus."
                if self.l.perangkat.hapus(token.group(1))
                else "Token perangkat tidak ditemukan."
            )
        if re.search(r"\b(setujui|terima)\b", t):
            ident = re.search(r"\b(pas_[\w]+)", teks)
            if not ident:
                return "Sebut id permintaan, misalnya: `perangkat setujui pas_xxxx`."
            hasil = self.l.perangkat.setujui(ident.group(1))
            return (
                f"✅ Perangkat tersambung. Token: {hasil.get('token', '-')}"
                if hasil.get("ok")
                else hasil.get("error", "Gagal")
            )
        return self.l.perangkat.ringkas()

    def _izin(self, teks: str) -> str:
        if self.l.izin is None:
            return "Manajer izin tidak tersedia pada sesi ini."
        t = teks.strip()
        cocok = re.match(r"^atur\s+izin\s+(\S+)\s*(.*)$", t, re.I)
        if cocok and cocok.group(2).strip():
            return self.l.izin.atur(cocok.group(1), cocok.group(2))
        if re.search(r"\b(aktif|nyala|on)\b", t.lower()) and re.search(
            r"\bizin\b", t.lower()
        ):
            return self.l.izin.aktifkan(True)
        if re.search(r"\b(mati|off)\b", t.lower()) and re.search(
            r"\bizin\b", t.lower()
        ):
            return self.l.izin.aktifkan(False)
        if re.search(r"\b(ketat)\b", t.lower()):
            nilai = bool(re.search(r"\b(true|ya|aktif|on)\b", t.lower()))
            self.l.izin.ketat(nilai)
            return f"✅ Mode izin ketat {'AKTIF' if nilai else 'MATI'}."
        if re.search(r"\b(riwayat|log)\b", t.lower()):
            baris = ["🕘 Riwayat izin:"]
            for item in self.l.izin.riwayat(10):
                baris.append(
                    f"  {item['label']} — {item['keputusan']} ({item['perangkat']})"
                )
            return "\n".join(baris)
        return self.l.izin.daftar()

    def _nama(self, teks: str) -> str:
        nama = re.sub(
            r"^\s*(?:nama saya|panggil saya|ganti nama)\s*(?:adalah\s*)?",
            "",
            teks,
            flags=re.I,
        ).strip(" .,!")
        if not nama:
            return "Mau saya panggil apa? Contoh: `panggil saya Budi`."
        self.l.konfigurasi["nama_pengguna"] = nama
        from .storage import simpan_konfigurasi

        simpan_konfigurasi(self.l.konfigurasi)
        return f"Sip, {nama}! Saya akan mengingatnya. 😊"

    def _wiki(self, teks: str) -> str:
        topik = re.sub(
            r"^\s*(?:wiki|wikipedia|cari di internet|search web)\s*",
            "",
            teks,
            flags=re.I,
        ).strip()
        if not topik:
            return "Topik apa? Contoh: `wiki python`."
        if self.l.online is None:
            return "Pencarian Wikipedia tidak tersedia pada sesi ini."
        try:
            judul, ringkasan = self.l.online.artikel_wikipedia(topik)
        except Exception as e:
            return f"⚠️ Tidak bisa mengakses Wikipedia ({type(e).__name__}). Perintah ini butuh internet."
        if not ringkasan:
            return f"Tidak ada artikel Wikipedia untuk '{topik}'."
        potong = " ".join(ringkasan.split()[:110])
        return f"🌐 Wikipedia — {judul}\n\n{potong}…"

    # =====================================================================
    # Generator konten (pekerjaan nyata)
    # =====================================================================
    def _buat_konten(self, teks: str) -> str:
        t = teks.lower()
        if re.search(r"\b(checklist|daftar)\b", t):
            jenis = "checklist"
        elif re.search(r"\b(rencana|outline|kerangka)\b", t):
            jenis = "rencana"
        else:
            jenis = "template"
        topik = (
            re.sub(
                r"^\s*(?:tolong\s+)?(?:buatkan|buat|bikin)\s+(?:sebuah\s+)?"
                r"(?:checklist|daftar|rencana|template|outline|kerangka)\s+(?:tentang|untuk|seputar|dari)?\s*",
                "",
                teks,
                flags=re.I,
            ).strip(" .,!")
            or "pekerjaan"
        )

        if jenis == "checklist":
            langkah = [
                "Tentukan tujuan akhir dan kriteria selesai",
                "Kumpulkan informasi dan referensi yang dibutuhkan",
                "Bagi pekerjaan menjadi bagian-bagian kecil",
                "Tentukan urutan dan perkiraan waktu tiap bagian",
                "Siapkan alat, file, dan template yang diperlukan",
                "Kerjakan bagian prioritas tinggi terlebih dahulu",
                "Uji hasil dan perbaiki kesalahan",
                "Simpan hasil akhir di workspace dan minta review",
            ]
            isi = (
                f"# Checklist: {topik}\n\n"
                + "\n".join(f"- [ ] {item}" for item in langkah)
                + "\n"
            )
        elif jenis == "rencana":
            hari = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
            fokus = [
                "Riset dan kumpulkan referensi",
                "Susun kerangka dan struktur",
                "Tulis draf awal",
                "Perbaiki isi dan alur",
                "Review serta uji coba",
                "Finalisasi dan rapikan",
                "Evaluasi dan catat pembelajaran",
            ]
            isi = (
                f"# Rencana 7 Hari: {topik}\n\n"
                "| Hari | Fokus | Target | Status |\n|------|-------|--------|--------|\n"
                + "\n".join(
                    f"| {h} | {f} | Selesai 1 bagian | ⬜ |"
                    for h, f in zip(hari, fokus, strict=False)
                )
                + "\n"
            )
        else:
            isi = (
                f"# {topik}\n\n## Tujuan\n\n(tulis tujuan di sini)\n\n"
                "## Langkah\n\n1. \n2. \n3. \n\n"
                "## Catatan\n\n- \n\n## Hasil Akhir\n\n(tulis hasil di sini)\n"
            )
        try:
            path = self.l.alat.tulis(f"catatan/{self._slug(topik)}_{jenis}.md", isi)
            return (
                f"🛠️ {jenis.capitalize()} tentang **{topik}** dibuat di "
                f"`{self._tampil(path)}`.\nSilakan dibuka dan dikoreksi."
            )
        except OSError as e:
            return f"⚠️ {e}"

    @staticmethod
    def _slug(teks: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", teks.lower()).strip("_")[:28] or "catatan"

    # =====================================================================
    # Pengaturan, edit file lanjutan & pembaruan sistem
    # =====================================================================
    def _tampil(self, path: Any) -> str:
        try:
            return str(Path(path).resolve().relative_to(self.l.workspace))
        except (ValueError, TypeError):
            return str(path)

    @staticmethod
    def _lepas(teks: str) -> str:
        nilai = teks.strip()
        nilai = re.sub(r"\s+(?:pada|di)\s+file\s+.+$", "", nilai, flags=re.I)
        if len(nilai) >= 2 and nilai[0] == nilai[-1] and nilai[0] in "\"'":
            return nilai[1:-1]
        return nilai.strip(" .,;:")

    def _bangun(self, teks: str) -> str:
        if self.l.pembangun is None:
            return "Pembangun tidak tersedia pada sesi ini."
        t = teks.lower()
        jenis = "proyek"
        for kunci, nama in (
            ("aplikasi", "aplikasi"),
            ("application", "aplikasi"),
            ("app", "aplikasi"),
            ("sistem", "sistem"),
            ("system", "sistem"),
            ("teknologi", "teknologi"),
            ("tech", "teknologi"),
            ("prompt", "prompt"),
            ("pengaturan", "pengaturan"),
            ("konfigurasi", "pengaturan"),
            ("config", "pengaturan"),
            ("script", "script"),
            ("program", "script"),
            ("kode", "script"),
        ):
            if re.search(rf"\b{kunci}\b", t):
                jenis = nama
                break
        cocok_bahasa = re.search(
            r"\b(python|bash|shell|javascript|js|node|go|php)\b", t
        )
        bahasa = cocok_bahasa.group(1) if cocok_bahasa else "python"
        topik = re.sub(
            r"^\s*(?:tolong\s+)?(?:buat|tulis|rancang|bangun|generate|develop|kerjakan|rekomendasikan|sarankan|usulkan|pratinjau|simulasi|timpa)\s+"
            r"(?:sebuah\s+)?(?:script|prompt|pengaturan|config|konfigurasi|sistem|system|"
            r"aplikasi|app|teknologi|tech|program|kode)?\s*"
            r"(?:tentang|untuk|seputar|dari|nama|dengan bahasa)?\s*",
            "",
            teks,
            flags=re.I,
        )
        topik = re.sub(
            r"\s+(?:dengan bahasa|menggunakan)\s+\w+\s*$", "", topik, flags=re.I
        )
        topik = re.sub(
            r"^\s*(?:python|bash|shell|javascript|js|node|go|php|web|desktop|mobile)\s+",
            "",
            topik,
            flags=re.I,
        )
        pratinjau = bool(re.search(r"\b(pratinjau|dry.?run|simulasi)\b", t))
        timpa = bool(re.search(r"\btimpa\b", t))
        topik = re.sub(
            r"\b(?:pratinjau|dry.?run|simulasi|timpa|lengkap|template|kerangka)\b",
            "",
            topik,
            flags=re.I,
        )
        topik = topik.strip(" .,!:") or "proyek baru"
        setuju = (
            (lambda _: True)
            if not self.l.konfigurasi.get("konfirmasi_bangun", True)
            else (lambda prompt: self._minta_izin("bangun", prompt))
        )
        return self.l.pembangun.bangun(
            jenis,
            topik,
            bahasa,
            konfirmasi=setuju,
            pratinjau=pratinjau,
            timpa=timpa,
        )

    def _pengaturan(self, teks: str) -> str:
        if self.l.pengaturan is None:
            return "Manajer pengaturan tidak tersedia pada sesi ini."
        t = teks.strip()
        if re.match(r"^(?:hapus env|atur env|set env|env\s+\S+\s+\S)", t, re.I) or (
            re.match(r"^(?:atur|set)\s+\S+\s+\S", t, re.I)
        ):
            if not self._minta_izin("pengaturan", f"Ubah pengaturan: {t[:120]}"):
                return "Dibatalkan (izin pengaturan ditolak)."
        if re.match(r"^hapus env\b", t, re.I):
            return self.l.pengaturan.env_hapus(
                re.sub(r"^hapus env\s*", "", t, flags=re.I)
            )
        if re.match(r"^(?:atur\s+|set\s+)?env\b", t, re.I):
            cocok = re.match(r"^(?:atur\s+|set\s+)?env\s+(\S+)\s*(.*)$", t, re.I)
            if cocok and cocok.group(2).strip():
                return self.l.pengaturan.env_set(cocok.group(1), cocok.group(2))
            return self.l.pengaturan.daftar()
        cocok = re.match(r"^(?:pengaturan|atur|set|setting)\s+(\S+)\s*(.*)$", t, re.I)
        if cocok and cocok.group(2).strip():
            return self.l.pengaturan.atur(cocok.group(1), cocok.group(2))
        return self.l.pengaturan.daftar()

    def _edit_file(self, teks: str) -> str:
        nama = self._cari_path(teks, utamakan_ekstensi=True)
        if not nama:
            return 'Sebut file, misalnya: `edit file catatan/ide.txt ganti "lama" dengan "baru"`.'
        opsi: dict[str, Any] = {}
        ganti = re.search(
            r"\bganti\s+(\"[^\"]*\"|'[^']*'|\S+)\s*(?:dengan|jadi|menjadi)\s+(\"[^\"]*\"|'[^']*'|.+)$",
            teks,
            re.I,
        )
        if ganti:
            opsi.update(
                ganti=self._lepas(ganti.group(1)),
                dengan=self._lepas(ganti.group(2)),
                regex=bool(re.search(r"\bregex\b", teks, re.I)),
                semua=not bool(re.search(r"\b(pertama|sekali|hanya)\b", teks, re.I)),
            )
        else:
            sisip = re.search(
                r"(?:sisip|tambah baris)\s+(\"[^\"]*\"|'[^']*'|.+?)\s*(?:pada baris|di baris|baris)\s*(\d+)",
                teks,
                re.I,
            )
            if sisip:
                opsi.update(sisip=self._lepas(sisip.group(1)), pada=int(sisip.group(2)))
            else:
                hapus = re.search(r"hapus baris\s*(\d+)", teks, re.I)
                if hapus:
                    opsi["hapus_baris"] = int(hapus.group(1))
                else:
                    return (
                        'Format edit: `edit file X ganti "lama" dengan "baru"`, '
                        '`edit file X sisip "teks" pada baris 3`, atau `edit file X hapus baris 3`.'
                    )
        opsi["backup"] = not bool(re.search(r"\btanpa backup\b", teks, re.I))
        try:
            hasil = self.l.alat.edit(nama, **opsi)
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"
        pesan = f"✏️ File diedit: `{self._tampil(hasil['path'])}` ({hasil['perubahan']} perubahan)\n"
        pesan += "```diff\n" + hasil["diff"][:3000] + "\n```"
        if hasil["backup"]:
            pesan += f"\n💾 Backup: `{self._tampil(hasil['backup'])}`"
        return pesan

    def _info_file(self, teks: str) -> str:
        nama = (
            self._cari_path(teks)
            or re.sub(
                r"^\s*(?:info|informasi|stat|detail)\s+(?:file\s+)?",
                "",
                teks,
                flags=re.I,
            ).strip()
        )
        try:
            info = self.l.alat.info(nama)
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"
        return "ℹ️ Informasi file:\n" + "\n".join(
            f"  {k}: {v}" for k, v in info.items()
        )

    def _update(self, teks: str) -> str:
        t = teks.lower()
        if re.search(r"\b(file|berkas)\b", t) and not re.search(
            r"\b(paket|package|pip)\b", t
        ):
            return self._tulis_file(teks)
        if re.search(r"\b(daftar|cek|list)\b", t):
            try:
                return self.l.alat.daftar_pembaruan()
            except (ValueError, OSError) as e:
                return f"⚠️ {e}"
        if not self._minta_izin("update", "Perbarui/upgrade sistem sekarang? [y/N] "):
            return "Dibatalkan (tidak ada yang diperbarui)."
        cocok = re.search(r"\b(?:paket|package)\s+([\w.+-]+)", t)
        cocok_pip = re.search(r"\bpip\s+([\w.+-]+)", t)
        paket = (cocok_pip or cocok).group(1) if (cocok_pip or cocok) else ""
        try:
            hasil = self.l.alat.perbarui(
                mode="upgrade" if re.search(r"\bupgrade\b", t) else "update",
                paket=paket,
                pip=bool(cocok_pip),
            )
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"
        pesan = f"📦 `{hasil['perintah']}` ({hasil['manajer']}, kode {hasil['kode']})"
        if hasil["stdout"]:
            pesan += "\n\n" + hasil["stdout"][:3000]
        if hasil["stderr"]:
            pesan += "\n\nError:\n" + hasil["stderr"][:1500]
        return pesan

    # =====================================================================
    # Mode online
    # =====================================================================
    def _mode(self, teks: str) -> str:
        online = self.l.online
        if online is None:
            return "Mode online tidak tersedia pada sesi ini."
        t = teks.lower()
        if re.search(r"\b(online|aktif|nyala|on)\b", t) and not re.search(
            r"\b(lokal|local|offline|mati|off)\b", t
        ):
            online.aktif = True
            online.simpan_ke_konfigurasi(self.l.konfigurasi)
            return "🌐 Mode online dinyalakan.\n" + online.status()
        if re.search(r"\b(lokal|local|offline|mati|off)\b", t):
            online.aktif = False
            online.simpan_ke_konfigurasi(self.l.konfigurasi)
            return (
                "🏠 Mode online dimatikan. Semua jawaban kembali lokal.\n"
                + online.status()
            )
        return online.status()

    def _web(self, teks: str) -> str:
        online = self.l.online
        query = re.sub(
            r"^\s*(?:cari web|cari online|cari di web|telusuri|search web|google)\s*",
            "",
            teks,
            flags=re.I,
        ).strip()
        if not query:
            return "Cari apa di web? Contoh: `cari web sejarah batik`."
        if online is None:
            return "Pencarian web tidak tersedia pada sesi ini."
        try:
            hasil = online.cari_web(query)
        except Exception as e:
            return f"⚠️ Pencarian web gagal ({type(e).__name__}). Cek koneksi internet."
        if not hasil:
            return f"Tidak ada ringkasan web untuk '{query}'. Coba kata kunci lain atau `wiki {query}`."
        return f"🔎 Hasil web untuk **{query}**:\n\n{hasil}"

    # =====================================================================
    # Tanya-jawab
    # =====================================================================
    def _tanya(self, teks: str) -> str:
        t = teks.lower().strip()
        from .storage import lokasi_data

        sekarang = datetime.now()
        konteks = {
            "nama": self.l.konfigurasi.get("nama_assisten", "Arga"),
            "data": lokasi_data(),
            "jam": sekarang.strftime("%H:%M"),
            "tanggal": waktu.format_tanggal(sekarang),
        }

        for kunci, jawaban in PENGETAHUAN:
            if any(k in t for k in kunci):
                return jawaban.format(**konteks)

        online = self.l.online
        petunjuk_online = (
            "Ketik `mode online` untuk jawaban dari AI/internet."
            if online and not online.aktif
            else ""
        )
        if online and online.aktif:
            awalan = ""
            if online.punya_llm():
                try:
                    jawaban = online.tanya_llm(teks, self.l.tugas.riwayat(8))
                    return f"🌐 {jawaban}"
                except Exception as e:
                    awalan = (
                        f"⚠️ LLM gagal ({type(e).__name__}), saya coba web dulu.\n\n"
                    )
            try:
                hasil_web = online.cari_web(teks)
            except Exception:
                hasil_web = ""
            if hasil_web:
                return f"{awalan}🔎 {hasil_web}"

        m = re.search(r"apa itu\s+(.+?)\s*[?]?$", t)
        if m:
            topik = m.group(1).strip()
            return (
                f"Saya belum punya penjelasan lokal soal **{topik}**. "
                f"Bisa coba `wiki {topik}` atau minta saya ringkas dokumen tentang topik itu."
                + (f" {petunjuk_online}" if petunjuk_online else "")
            )

        kem = self._kem()
        saran_belajar = kem.pembelajaran_saran(teks) if kem is not None else ""
        return (
            "Saya belum yakin maksudnya 🤔. Saya bisa membantu dengan:\n"
            "• Menjawab pertanyaan umum (fitur, Python, AI, git, dll.)\n"
            "• `tambah tugas <judul> [besok] [jam 9] [penting]`\n"
            "• `jadwalkan <acara> <hari> jam <jam>`\n"
            "• `ringkas <file.pdf|file.txt>`\n"
            '• `buat file <nama.txt> dengan isi "..."`\n'
            f"• `hitung <ekspresi>` / `cari <kata>` / `laporan`\n\n"
            f"Coba ubah kalimatnya, atau ketik `bantuan` untuk daftar lengkap, {self.l.konfigurasi.get('nama_pengguna', 'kamu')}!"
            + (f"\n\n{petunjuk_online}" if petunjuk_online else "")
            + saran_belajar
        )

    # =====================================================================
    # Bantuan
    # =====================================================================
    def _bantuan(self, teks: str) -> str:
        return """🤖 MONDAY — ASISTEN PRIBADI (lokal + online opsional)

SUARA & PANGGILAN
  ./scripts/jalankan.sh --voice         dengar perintah & jawab dengan suara perempuan
  atur suara_rate 175           tempo bicara (kata/menit, normal ≈ 175)
  atur suara_voice female       varian suara
  ucapkan: "Monday, tambah tugas besok jam 9"

ANDROID & LAPTOP (terhubung dengan izin)
  ./scripts/jalankan.sh --server         antarmuka web di http://127.0.0.1:8765
  ./scripts/jalankan-laptop.sh           buka antarmuka di browser laptop
  android/monday.apk             aplikasi Android (lihat android/README.md)
  perangkat                      kode pairing + daftar perangkat tersambung
  perangkat kode                 buat kode pasangan baru (ganti tiap 10 menit)
  Setujui pairing & izin lewat panel antarmuka web (laptop/APK).

WEBGL & LATAR BELAKANG
  Antarmuka memakai kanvas WebGL (tetap ada layout fallback tanpa WebGL).
  latar                          status pekerja latar belakang
  latar aktif / latar mati       nyalakan/matikan pekerja latar
  latar interval 30              interval putaran (detik, 10–3600)
  antrean                        lihat perintah yang diantre saat offline
  proses antrean                 jalankan antrean setelah koneksi kembali
  Pekerja latar tetap jalan offline untuk pengingat agenda; perintah online
  diantre lalu diproses otomatis saat koneksi tersedia.

IZIN PER TINDAKAN
  izin                           lihat aturan & permintaan yang menunggu
  atur izin tulis_file selalu    ubah aturan (selalu/tanya/tolak)
  izin ketat true                tanya semua tindakan, termasuk obrolan
  izin riwayat / izin aktif/mati lihat riwayat / matikan sistem izin

SISTEM AI (Claude · DeepSeek · Grok · Meta · Canva · Kimi K3 · Qwen3 · Gemini · dll.)
  sistem ai                     daftar semua sistem + status API key
  claude <topik>                analisis mendalam (file .md)
  deepseek <fungsi>             kerangka modul/aksi + tes (.py)
  grok <topik>                  riset + sudut pandang alternatif (.md)
  meta <nama>                   persona percakapan (.json)
  canva poster <topik>          desain SVG + pratinjau HTML
  kimi ringkas <file>           ringkasan konteks panjang (.md)
  qwen3 <topik>                 catatan multibahasa (.md)
  aipreneur <ide>               rencana bisnis & validasi (.md)
  chatbot <nama>                konfigurasi persona bot (.json)
  video generator <topik>       storyboard + frame + MP4 (FFmpeg)
  ringkas ai <file>             ringkasan eksekutif + poin (.md)
  gemini <file.csv>             grafik SVG + tabel CSV + pratinjau HTML
  audit kode <file.py>          laporan audit AST (.json + .html)
  peta alur <langkah>           diagram Mermaid (.mmd + .svg + .html)
  pakai claude                  jadikan sistem default untuk perintah AI
  Tanpa API key pun semua menghasilkan file nyata di workspace/ai/.
  Dengan mode online + API key terkait, jawaban diambil dari penyedia aslinya.

TANYA & JAWAB
  apa itu AI / python / git     tanya pengetahuan lokal
  wiki <topik>                  cari artikel Wikipedia (butuh internet)

MODE ONLINE
  mode online / mode lokal      nyalakan atau matikan mode online
  status                        lihat status mode & API key
  cari web <topik>              ringkasan web (DuckDuckGo/Wikipedia)
  perplexity <topik>            riset AI + kutipan sumber (PERPLEXITY_API_KEY)
  atur env PERPLEXITY_API_KEY … pasang key Perplexity; tanpa key jatuh ke web gratis
  Pertanyaan umum otomatis pakai AI/internet saat mode online aktif,
  lalu jatuh ke jawaban lokal bila gagal.

TUGAS & JADWAL
  tambah tugas <judul> [besok] [jam 9] [penting] [grup nama]
  tugas                         lihat semua tugas, dikelompokkan per folder
  tugas grup nama / tugas #nama  lihat tugas dalam satu grup
  tugas pindah 1 ke grup nama   pindahkan tugas ke folder lain
  selesaikan tugas 1            tandai selesai
  hapus tugas 2                 hapus tugas
  Tugas berbeda tidak digabung; yang berkaitan hanya ditautkan (terkait).
  jadwalkan rapat senin jam 10  tambah agenda
  agenda                        lihat jadwal
  agenda 1 selesai              tandai agenda selesai

CATATAN
  catat Judul | isi catatan     simpan catatan
  catatan / baca catatan 1      lihat / baca catatan
  buatkan checklist <topik>     buat file checklist nyata

DOKUMEN & FILE (path absolut / ~ juga bisa)
  ringkas laporan.pdf           ringkas PDF/teks + simpan .md
  baca file catatan/ide.txt     baca isi file
  buat file ide.txt dengan isi "..."
  daftar file                   lihat isi folder
  hapus file ide.txt            hapus (konfirmasi untuk path sensitif)
  laporan                       buat laporan.md berisi tugas+agenda+catatan

BUAT SCRIPT / PROMPT / APLIKASI (dengan konfirmasi)
  buat script python pengingat harian
  tulis prompt untuk review kode
  buat pengaturan aplikasi kasir
  rancang sistem absensi karyawan
  buat aplikasi web catatan       proyek CRUD lengkap + tes otomatis
  pratinjau aplikasi web catatan  lihat rencana file tanpa menulis
  timpa aplikasi web catatan      generate ulang tanpa prompt timpa
  rekomendasikan teknologi untuk toko online

EKOSISTEM & KONEKTOR (semua perubahan minta konfirmasi)
  konektor                      daftar konektor aplikasi lain
  hubungkan <nama> file <path>  konektor tulis pesan ke folder/inbox
  hubungkan <nama> http <url>   konektor kirim JSON ke aplikasi lain
  kirim ke <nama>: <pesan>      kirim pesan lewat konektor
  putus konektor <nama>         cabut konektor
  tulis prompt <nama>: <isi>    simpan prompt (variabel {{tugas}}, {{konteks}})
  daftar prompt / pakai prompt <nama> [tugas]
  hapus prompt <nama>           hapus prompt
  rancang data <nama> field a:teks,b:angka
  kembangkan sistem <nama> modul a,b
  pratinjau data <nama> ...     lihat rencana tanpa menulis
  simpan / simpanan             snapshot ekosistem + state
  hapus data|sistem <nama>      hapus hasil pengembangan
  ekosistem                     versi & jumlah objek ekosistem

KEMAMPUAN LANJUTAN (file nyata + konfirmasi)
  kemampuan                     status seluruh kemampuan lanjutan
  bicara <teks> / suara         bacakan jawaban / status suara wanita
  deteksi suara / dengarkan suara  cek mic atau dengar satu perintah
  📎 di chat web                lampirkan dokumen, gambar, atau video
  lampiran / baca lampiran <nama>  daftar / baca lampiran
  cari data <kata>              cari di workspace + web tanpa API key
  cari perangkat / cari jaringan [CIDR]  pindai perangkat/HTTP
  hubungkan jaringan <url>      simpan & uji target jaringan
  pelajari <perintah>           simpan perintah agar disarankan lagi
  pelajaran / lupa pelajaran <nama>
  catat <judul>: <isi>          tulis catatan/dokumen
  baca catatan <nama> / daftar dokumen
  ringkas dokumen <nama>        ringkas lampiran/catatan ke file
  ringkas rapat [dari naskah]   ringkas rapat dari teks atau suara
  daftar pertanyaan <topik>     buat daftar pertanyaan
  riset <topik>                 riset lokal + web + rujukan
  dasar hukum <topik>           cari dasar hukum/rujukan argumen
  rekomendasi|saran|kritik <topik>  analisis tersimpan
  antivirus pindai|karantina|pulihkan|status
  adsblock / adsblock aktif true|false
  status keamanan               ringkasan antivirus + adsblock

PENYAMARAN & PRIVASI LOKAL (perangkat sendiri, bukan anti-deteksi web)
  penyamaran / privasi / mode spy  status penyamaran
  penyamaran aktif / mati [PIN]  nyalakan/matikan mode + bersihkan jejak saat mati
  atur pin 1234 / hapus pin     pasang/hapus PIN pembuka tampilan
  buka chat 1234                buka chat yang tersembunyi
  sembunyikan chat / tampilkan chat [PIN]  sembunyikan/tampilkan panel
  bersihkan jejak               hapus riwayat chat + jejak lokal
  nama samar Catatan            ganti nama tampilan + buat peluncur desktop
  penyamaran riwayat mati       jangan tulis riwayat chat saat mode aktif
  penyamaran biometrik true     pakai authenticator perangkat di browser (UI)
  vault daftar                  lihat item vault tersamar
  vault simpan <nama> <isi> <PIN>  simpan terenkripsi (tanpa plaintext di laporan)
  vault buka <nama> <PIN>       baca isi vault
  vault hapus <nama>            hapus vault setelah izin
  rar aman <PIN> [sumber]       arsip terenkripsi RAR/.vlt
  Tidak mengganti User-Agent, tidak menghindari deteksi/CAPTCHA/robots.txt,
  dan tidak mengawasi perangkat atau percakapan pihak lain.

IDENTITAS & NOMOR (bukan TrueCaller resmi; data lokal + web opsional)
  identitas / truecaller        status kontak, log, dan batasan
  impor kontak <path.vcf|.csv|.json>  salin + indeks kontak ke workspace
  impor log <path.json|.csv|.xml>  salin + indeks log panggilan
  cari nomor <angka>            cari offline di kontak/log (tanpa jaringan)
  cari online <angka>           izin dulu, lalu web + laporan (nomor disamarkan)
  github <repo> <jalur>         ambil file GitHub publik + cache lokal
  aliran <topik>                laporan bertahap web + perangkat + jaringan

Ruang Kerja: PYTHON / JAVA / JSON / C++ / TERMUX / EXPLORER
  toolchain / deteksi           cek interpreter & compiler yang tersedia
  python <kode>                 tulis .py, jalankan, simpan output
  java <kode> / cpp <kode>      tulis, kompilasi, dan jalankan bila memungkinkan
  json <teks>                   validasi + format + tulis .json
  termux <perintah>             perintah Termux allowlist (di luar Termux: panduan)
  explorer daftar|baca|cari|tulis|hapus [jalur] [isi]  file di workspace saja

HAK AKSES & DIAGNOSTIK (read-only by default; root hanya dengan izin)
  hakakses / periksa akses      status izin, uid, sudo/su, adb/fastboot
  uefi / secure boot            boot mode, Secure Boot, vendor firmware
  uji apk [path]                uji ZIP/manifest/tanda tangan/hash APK
  jalankan root <perintah>      hanya bila sudo/su tersedia + izin eksplisit

PENGATURAN & SISTEM
  pengaturan                    lihat semua pengaturan + env var
  atur <kunci> <nilai>          ubah pengaturan, mis. atur mode_online true
  atur env NAMA nilai           simpan environment variable
  hapus env NAMA                hapus env var
  info file /etc/hosts          info file (bisa path absolut / ~)
  edit file X ganti "lama" dengan "baru"
  edit file X sisip "teks" pada baris 3
  edit file X hapus baris 3     (backup otomatis + diff)
  cek update                    daftar paket yang bisa diperbarui
  update / upgrade              update/upgrade paket sistem
  update pip nama_paket         upgrade paket Python

PERINTAH SLASH LENGKAP (/...)
  /MULAI /STOP /MODE LATAR BELAKANG /MODE VIDEO CALL /MODE CHAT SAJA /MODE SUARA
  /JAWAB YA TOPIK /JAWAB TIDAK TOPIK /AGENDA YA /AGENDA TIDAK
  /AGENDA HARI INI /AGENDA BESOK /TAMBAH AGENDA /UBAH AGENDA /HAPUS AGENDA /CEK AGENDA
  /TELEPON PENTING /TELEPON TELEGRAM /CHAT AGENDA /INGATKAN SAYA
  /BACA FILE /EKSTRAK DATA /BUAT DOKUMEN /PERBAIKI FILE /COMPARE /COMPILE /TES FILE
  /BUAT LAPORAN /KONFIRMASI LAPORAN /KIRIM LAPORAN
  /BANGUN APLIKASI /BUAT WEBSITE /BUAT DESAIN /UBAH BENTUK
  /PELAJARI /JALANKAN TUGAS /KIRIM BUKTI /KIRIM LINK /CEK BUKTI
  /SIMPAN /KUNCI FILE /BUKA KUNCI /HAPUS FILE /UPDATE LOKASI /BAGIKAN LOKASI /KIRIM FILE
  /BARU /LANJUT /RINGKAS /REKOMENDASI /BANTUAN PERINTAH
  /SCAN VIRUS /BLOKIR IKLAN /CEK KEAMANAN /KARANTINA /BUKA BLOKIR /LAPORAN KEAMANAN
  Kata kunci: YA HAPUS, YA KIRIM, YA KUNCI, YA JALANKAN, YA BAGIKAN, YA BUKA BLOKIR, V2, TIMPA.

ASISTEN SERBAGUNA (dari awal sampai selesai; semua hasil file nyata)
  serbaguna / status serbaguna  status alur, pustaka, dan format
  serbaguna baca <path>         baca semua isi lalu jelaskan sederhana
  serbaguna buat <jenis> <nama> [isi]  buat teks/dokumen/tabel/gambar/kode
  serbaguna bangun [jenis] <topik>  bangun aplikasi/website/sistem/alur kerja
  serbaguna tulis <jenis> <topik> [isi]  artikel/laporan/surat/panduan/cerita/caption
  serbaguna ekspresikan <dari> ke <ke> <isi>  ubah bentuk ide/data
  serbaguna ekstrak <path> [fokus]  ambil data penting, buang yang tidak perlu
  serbaguna perbaiki <path> [masalah]  perbaiki tulisan/kode/format + diff
  serbaguna jalankan <perintah>  jalankan kode/perintah untuk membuktikan hasil
  serbaguna simpan <kategori> <nama> <isi>  simpan ke pustaka berkategori
  serbaguna kunci <path>        kunci file penting (konfirmasi wajib)
  serbaguna buka kunci <path>   buka kunci setelah konfirmasi
  serbaguna compile <path> [final] compile + laporkan error/cara memperbaikinya
  serbaguna bandingkan <a> <b>  persamaan, perbedaan, lebih baru/lebih benar
  serbaguna uji <path>          cek file bisa dibuka, kode jalan, dokumen tidak rusak
  serbaguna format              daftar semua format + cara alternatif
  serbaguna percakapan [baru|lanjut]  aturan jeda 24 jam / topik berbeda
  pustaka [filter]              lihat [Tanggal]-[Kategori]-[Nama]-[Ringkasan]-[Lokasi]
  format file                   daftar PDF/DOCX/XLSX/CSV/PPTX/HTML/ZIP/RAR/gambar/video/kode

REGISTRY TOOLS (satu daftar untuk semua kemampuan)
  tools                         daftar semua tool + kategori + contoh
  tools file / tools jaringan   filter berdasarkan nama/kategori
  tool <nama> <argumen>         panggil tool tanpa mengubah perintah lama
  tool perplexity energi surya  riset Perplexity AI + daftar sumber
  Contoh lain: tool hitung 25*4, tool web batik, tool tugas_lihat

ALAT
  hitung 25 * 4 + 10            kalkulator aman
  cari <kata> [di <path>]       cari di data & file
  jalankan echo halo            jalankan perintah (tanpa batas waktu)
  statistik / riwayat           info aktivitas

LAINNYA
  panggil saya <nama>           ganti panggilan
  bantuan / keluar

Tips: semua kalimat bisa ditulis natural, misalnya
"ingatkan aku belajar besok jam 7 penting".

Akses sistem aktif; file sensitif (~/.ssh, ~/.config, /etc, dll.) tetap
meminta konfirmasi. Matikan dengan `atur akses_sistem false`.
"""

    @staticmethod
    def _bersihkan(teks: str, pola: str) -> str:
        # Tanpa re.X: spasi literal pada frasa seperti "ingatkan aku" tetap bermakna.
        return re.sub(pola, " ", teks, flags=re.I)
