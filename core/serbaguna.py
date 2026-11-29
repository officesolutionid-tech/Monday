"""Kemampuan Asisten Serbaguna Monday (v0.9.0).

Modul ini membaca, membuat, membangun, menulis, mengekspresikan, mengekstrak,
memperbaiki, menjalankan, menyimpan, mengunci, compile, membandingkan, dan
mengetes hasil kerja. Semua hasil berupa file nyata di workspace dan dicatat
di pustaka penyimpanan berkategori.

Tidak ada API key, tidak ada dependency pihak ketiga, dan tidak ada aksi
krusial tanpa konfirmasi/izin eksplisit.
"""

from __future__ import annotations

import ast
import csv
import difflib
import hashlib
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import threading
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from xml.etree import ElementTree as ET

from . import storage

VERSI_SERBAGUNA = "0.9.0"

KATEGORI = (
    "Dokumen",
    "Kode",
    "Data",
    "Desain",
    "Panduan",
    "Laporan",
    "Agenda",
    "Arsip",
)

FORMAT_DIDUKUNG = {
    "teks": (".txt", ".md", ".csv", ".json", ".html", ".htm", ".xml", ".svg"),
    "kode": (
        ".py",
        ".js",
        ".ts",
        ".html",
        ".css",
        ".sh",
        ".java",
        ".cpp",
        ".cc",
        ".c",
        ".go",
        ".rs",
        ".php",
        ".rb",
    ),
    "dokumen": (".pdf", ".docx", ".xlsx", ".pptx", ".txt", ".md", ".html", ".json"),
    "gambar": (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"),
    "video": (".mp4", ".webm", ".mov", ".mkv"),
    "arsip": (".zip", ".rar", ".7z", ".tar", ".gz", ".tgz"),
}

BATASAN = (
    "Aksi krusial (hapus, timpa, kunci, ubah struktur besar, jalankan kode sistem, "
    "kirim/publikasikan, compile final) wajib konfirmasi/izin eksplisit.",
    "File di luar workspace hanya dibaca; menulis tetap di workspace Monday.",
    "Gambar dibaca lewat metadata/OCR bila tersedia; tanpa OCR, isi visual tidak ditebak.",
    "DOCX/XLSX dibaca dan dibuat memakai ZIP+XML standar; PPTX dibaca, pembuatan "
    "disediakan sebagai slide SVG/Markdown bila konverter tidak ada.",
    "RAR dibaca lewat modul rars atau unrar bila tersedia; ZIP memakai stdlib.",
    "Tidak mengirim atau mempublikasikan apa pun tanpa konfirmasi.",
    "Tidak mengubah timeout_perintah, keystore, atau perilaku perintah lama.",
)

ALUR = {
    "baca": "Baca isi file/dokumen lalu jelaskan dengan bahasa sederhana.",
    "buat": "Buat file, dokumen, teks, gambar, tabel, atau kode baru.",
    "bangun": "Bangun aplikasi/website/sistem/alur kerja yang bisa dipakai.",
    "tulis": "Tulis artikel, laporan, surat, panduan, cerita, atau caption.",
    "ekspresikan": "Ubah ide menjadi bentuk lain: teks/tabel/gambar/cerita.",
    "ekstrak": "Ambil data penting dari file, gambar, PDF, atau teks panjang.",
    "perbaiki": "Perbaiki tulisan, kode, format, dan isi yang berantakan.",
    "jalankan": "Jalankan kode/perintah untuk membuktikan hasil.",
    "simpan": "Simpan hasil ke pustaka dengan klasifikasi rapi.",
    "kunci": "Kunci file penting agar tidak diubah/hapus sembarangan.",
    "compile": "Ubah kode jadi program siap jalan; laporkan error + perbaikannya.",
    "bandingkan": "Bandingkan 2+ file: persamaan, perbedaan, lebih baru, lebih benar.",
    "uji": "Tes file/kode/dokumen: bisa dibuka, jalan, dan tidak rusak.",
    "pustaka": "Lihat daftar hasil tersimpan dengan format klasifikasi.",
    "percakapan": "Tandai pembahasan baru atau lanjut setelah jeda/topic change.",
}

PERINTAH_BERBAHAYA = re.compile(
    r"(^|\s)(sudo|su|rm|rmdir|mv|cp|chmod|chown|dd|mkfs|apt|apt-get|yum|dnf|"
    r"pip|pip3|npm|yarn|pkg|curl|wget|shutdown|reboot|systemctl|service|"
    r"iptables|ufw)\b|(?:\||;|&&|\|\||>|>>|<|\$\(|`|&&&)",
    re.I,
)


def _waktu() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cap(tanggal: str) -> str:
    return tanggal[:10]


def _slug(teks: Any) -> str:
    return (
        re.sub(r"[^a-z0-9]+", "-", str(teks or "").lower()).strip("-")[:48] or "hasil"
    )


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hash_file(path: Path) -> str:
    return _sha256(path.read_bytes())


def _ukuran(path: Path) -> str:
    nilai = float(path.stat().st_size)
    for satuan in ("B", "KB", "MB", "GB"):
        if nilai < 1024 or satuan == "GB":
            return f"{nilai:.0f} {satuan}" if satuan == "B" else f"{nilai:.1f} {satuan}"
        nilai /= 1024
    return f"{nilai:.1f} GB"


def _baris_ringkas(teks: str, batas: int = 240) -> str:
    bersih = " ".join(str(teks or "").split())
    return bersih[:batas] + ("…" if len(bersih) > batas else "")


def _escape_xml(teks: Any) -> str:
    return html.escape(str(teks if teks is not None else ""), quote=True)


class Serbaguna:
    """Otak serbaguna yang bekerja di workspace Monday."""

    def __init__(
        self,
        workspace: Path,
        konfirmasi: Callable[[str], bool],
        *,
        izin: Any = None,
        pembangun: Any = None,
        pengaturan: Any = None,
    ) -> None:
        if storage is None:
            raise RuntimeError("core.storage tidak tersedia.")
        self.workspace = Path(workspace)
        self.akar = self.workspace / "serbaguna"
        self.jalur_pustaka = self.akar / "pustaka"
        self.laporan = self.akar / "laporan"
        self.konfirmasi = konfirmasi
        self.izin = izin
        self.pembangun = pembangun
        self.pengaturan = pengaturan
        self.kemampuan = None  # dihubungkan oleh assistant.py setelah inisialisasi
        self.berkas = Path(storage.DATA_DIR) / "serbaguna.json"
        self._kunci = threading.RLock()
        self.berkas.parent.mkdir(parents=True, exist_ok=True)
        for folder in (self.akar, self.jalur_pustaka, self.laporan):
            folder.mkdir(parents=True, exist_ok=True)
        for kategori in KATEGORI:
            (self.jalur_pustaka / kategori).mkdir(parents=True, exist_ok=True)
        if not self.berkas.exists():
            storage.simpan_json(self.berkas, self._awal())
        self.state = storage.baca_json(self.berkas, self._awal())
        for kunci, nilai in self._awal().items():
            self.state.setdefault(kunci, nilai)

    @staticmethod
    def _awal() -> dict[str, Any]:
        return {
            "versi": VERSI_SERBAGUNA,
            "pustaka": [],
            "kunci": {},
            "percakapan": {
                "topik": "umum",
                "waktu_terakhir": "",
                "status": "aktif",
                "pertanyaan": "",
            },
            "statistik": {},
            "perintah": {
                "mode": "chat",
                "harian": {"tanggal": "", "status": "", "topik": ""},
                "menunggu": None,
                "laporan": None,
                "telepon_ditolak": 0,
            },
            "bukti": [],
            "pembelajaran": [],
        }

    def _simpan(self) -> None:
        self.state["versi"] = VERSI_SERBAGUNA
        storage.simpan_json(self.berkas, self.state)

    def _catat(self, aksi: str, detail: str) -> None:
        with self._kunci:
            hitung = dict(self.state.get("statistik") or {})
            hitung[aksi] = int(hitung.get(aksi, 0)) + 1
            self.state["statistik"] = hitung
            self._simpan()

    def _setuju(self, detail: str) -> bool:
        try:
            if self.izin is not None and hasattr(self.izin, "minta"):
                return bool(self.izin.minta("serbaguna", detail, perangkat="laptop"))
            return bool(self.konfirmasi(detail))
        except Exception:
            return False

    def _resolusi(
        self, path: Any, *, tulis: bool = False, izin_luar: bool = False
    ) -> Path:
        teks = str(path if path is not None else "").strip()
        if not teks:
            raise ValueError("Nama/path tidak boleh kosong.")
        p = Path(teks).expanduser()
        if not p.is_absolute():
            p = self.workspace / p
        p = p.resolve()
        if self.workspace.resolve() in p.parents or p == self.workspace.resolve():
            return p
        if tulis and not izin_luar:
            raise ValueError(
                "Penulisan hanya di workspace Monday. Berikan path relatif atau "
                "konfirmasi eksplisit untuk path luar."
            )
        if izin_luar and not self._setuju(
            f"Izinkan aksi di luar workspace: {p}? [y/N] "
        ):
            raise PermissionError("Akses path luar workspace ditolak.")
        return p

    def _tulis(self, relasi: str, isi: str) -> Path:
        target = (self.akar / relasi).resolve()
        if self.akar.resolve() not in target.parents:
            raise ValueError("Path laporan keluar dari workspace.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(isi, encoding="utf-8")
        return target

    def _laporan(self, nama: str, isi: str) -> Path:
        return self._tulis(f"laporan/{nama}-{datetime.now():%Y%m%d-%H%M%S}.md", isi)

    def _simpan_ke_pustaka(
        self,
        kategori: str,
        nama: str,
        sumber: Path,
        ringkasan: str,
    ) -> dict[str, Any]:
        kat = str(kategori or "Dokumen").strip().title()
        if kat not in KATEGORI:
            kat = "Dokumen"
        sekarang = datetime.now(timezone.utc)
        tanggal = sekarang.strftime("%Y-%m-%d")
        cap = _cap(tanggal)
        slug = _slug(nama)
        dengan_cap = f"{cap} - {kat} - {slug}"
        target = self.jalur_pustaka / kat / f"{dengan_cap}{sumber.suffix}"
        with self._kunci:
            if target.exists():
                if not self._setuju(
                    f"File pustaka sudah ada dan akan ditimpa: {target}. Lanjut? [y/N] "
                ):
                    raise PermissionError("Penimpaan pustaka ditolak.")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sumber, target)
            entri = {
                "tanggal": tanggal,
                "kategori": kat,
                "nama": target.name,
                "ringkasan": _baris_ringkas(ringkasan),
                "lokasi": str(target),
                "sha256": _hash_file(target),
                "ukuran": _ukuran(target),
            }
            self.state["pustaka"].append(entri)
            self._simpan()
        return entri

    @staticmethod
    def _format_baris(entri: dict[str, Any]) -> str:
        return (
            f"[{entri['tanggal']}] - [{entri['kategori']}] - [{entri['nama']}] - "
            f"[{entri['ringkasan']}] - [{entri['lokasi']}]"
        )

    def _periksa_keamanan(self, path: Any, aksi: str) -> str:
        km = getattr(self, "kemampuan", None)
        if km is None or not hasattr(km, "antivirus_periksa_akses"):
            return ""
        try:
            return str(km.antivirus_periksa_akses(str(path), aksi) or "")
        except Exception:  # noqa: BLE001 — keamanan tidak boleh menggagalkan alur lain
            return ""

    # ------------------------------------------------------------------
    # Status & API
    # ------------------------------------------------------------------
    def status(self) -> str:
        dengan_kunci = len(self.state.get("kunci") or {})
        return "\n".join(
            [
                "🧩 Asisten Serbaguna — versi " + VERSI_SERBAGUNA,
                f"   Workspace: {self.akar}",
                f"   Pustaka: {len(self.state['pustaka'])} entri · terkunci: {dengan_kunci}",
                "   Alur: " + ", ".join(ALUR),
                "   Perintah: `serbaguna <alur> ...` atau `pustaka [filter]`",
                "   " + BATASAN[0],
            ]
        )

    def ringkasan_api(self) -> dict[str, Any]:
        return {
            "versi": VERSI_SERBAGUNA,
            "tanpa_api_key": True,
            "workspace": str(self.akar),
            "pustaka": str(self.jalur_pustaka),
            "entri_pustaka": len(self.state["pustaka"]),
            "file_terkunci": len(self.state.get("kunci") or {}),
            "kategori": list(KATEGORI),
            "format": FORMAT_DIDUKUNG,
            "alur": ALUR,
            "batasan": list(BATASAN),
            "aksi": list(ALUR),
            "izin": "serbaguna",
        }

    def format_info(self) -> str:
        baris = ["📂 Format yang didukung Monday:"]
        for kelompok, ekstensi in FORMAT_DIDUKUNG.items():
            baris.append(f"   • {kelompok}: " + ", ".join(ekstensi))
        baris += ["", "Bila ada format yang tidak bisa dibuka:"]
        baris += [f"   - {batasan}" for batasan in BATASAN[2:6]]
        return "\n".join(baris)

    def pustaka(self, filter_nama: str = "") -> str:
        fil = str(filter_nama or "").strip().lower()
        entri = [
            e
            for e in self.state["pustaka"]
            if not fil
            or fil in e["kategori"].lower()
            or fil in e["nama"].lower()
            or fil in e["ringkasan"].lower()
        ]
        if not entri:
            return "Pustaka kosong" + (
                f" untuk filter '{filter_nama}'." if fil else "."
            )
        return "\n".join(
            [f"📚 Pustaka — {len(entri)} entri"]
            + [self._format_baris(e) for e in entri]
        )

    # ------------------------------------------------------------------
    # Aturan percakapan: jeda 24 jam atau pergantian topik
    # ------------------------------------------------------------------
    def percakapan(self, pernyataan: str = "") -> str:
        teks = " ".join(str(pernyataan or "").lower().split())
        pc = self.state["percakapan"]
        if re.search(r"\b(baru|topik\s+baru|pembahasan\s+baru|ganti\s+topik)\b", teks):
            pc.update(
                {
                    "topik": "baru",
                    "waktu_terakhir": _waktu(),
                    "status": "aktif",
                    "pertanyaan": "",
                }
            )
            self._simpan()
            return "Baik, pembahasan baru dimulai. Percakapan lama tidak digabungkan."
        if re.search(r"\b(lanjut|lanjutkan|ya\s*,\s*lanjut|iya\s+lanjut)\b", teks):
            pc.update(
                {
                    "waktu_terakhir": _waktu(),
                    "status": "aktif",
                    "pertanyaan": "",
                }
            )
            self._simpan()
            return "Baik, lanjut pembahasan sebelumnya."
        pc["waktu_terakhir"] = _waktu()
        self._simpan()
        return (
            "Status percakapan: "
            + str(pc["status"])
            + " · topik: "
            + str(pc["topik"])
            + " · terakhir: "
            + str(pc["waktu_terakhir"])
        )

    def sapa(self, teks: str = "") -> str:
        """Gate otomatis. Dipanggil Otak sebelum memproses perintah."""
        dengan = str(teks or "").strip()
        rendah = dengan.lower()
        pc = self.state["percakapan"]
        if re.search(
            r"\b(pembahasan\s+baru|topik\s+baru|ganti\s+topik|mulai\s+baru)\b", rendah
        ):
            return self.percakapan(rendah)
        if re.search(r"\b(lanjut|lanjutkan|ya\s*,\s*lanjut|iya\s+lanjut)\b", rendah):
            menunggu = pc.get("status") == "menunggu"
            self.percakapan(rendah)
            return "__LANJUT__" if menunggu else ""
        if pc.get("status") == "menunggu":
            return str(
                pc.get("pertanyaan") or "Ini pembahasan baru atau lanjut yang kemarin?"
            )
        terakhir = str(pc.get("waktu_terakhir") or "")
        if terakhir:
            try:
                lampau = datetime.fromisoformat(terakhir.replace("Z", "+00:00"))
                jeda = (datetime.now(timezone.utc) - lampau).total_seconds()
                if jeda > 24 * 60 * 60:
                    pertanyaan = "Ini pembahasan baru atau lanjut yang kemarin?"
                    pc.update({"status": "menunggu", "pertanyaan": pertanyaan})
                    self._simpan()
                    return pertanyaan
            except ValueError:
                pass
        if "serbaguna" in rendah or "pustaka" in rendah:
            pc["topik"] = "serbaguna"
        pc["waktu_terakhir"] = _waktu()
        self._simpan()
        return ""

    # ------------------------------------------------------------------
    # Perintah harian, bukti nyata, dan pembelajaran
    # ------------------------------------------------------------------
    def tanya_harian(self) -> str:
        """Tanya konfirmasi topik sekali setiap hari (WIB)."""
        sekarang = datetime.now(timezone(timedelta(hours=7)))
        hari = sekarang.strftime("%Y-%m-%d")
        harian = self.state["perintah"].setdefault("harian", {})
        if harian.get("tanggal") == hari:
            return ""
        harian.update({"tanggal": hari, "status": "menunggu", "topik": ""})
        self._simpan()
        return "Hari ini mau membahas sesuatu?"

    def jawab_harian(self, jawaban: str, topik: str = "") -> str:
        harian = self.state["perintah"].setdefault("harian", {})
        rendah = " ".join(str(jawaban or "").lower().split())
        if re.search(r"\b(ya|iya|iyaa|yes)\b", rendah):
            harian.update({"status": "topik", "topik": topik.strip() or "umum"})
            self._simpan()
            return (
                "Baik. Apa yang mau dibahas hari ini?"
                if not topik.strip()
                else f"Baik, hari ini kita bahas {topik.strip()}."
            )
        harian["status"] = "agenda"
        self._simpan()
        return (
            "Baik, tidak saya paksa. Apakah ada agenda yang perlu dicatat atau dibuat?"
        )

    def simpan_bukti(
        self, nama: str, ringkasan: str, lokasi: str = "", kategori: str = "Laporan"
    ) -> dict[str, Any]:
        bukti = {
            "waktu": _waktu(),
            "nama": str(nama or "tugas").strip(),
            "ringkasan": _baris_ringkas(ringkasan, 200),
            "lokasi": str(lokasi or "-"),
            "kategori": str(kategori or "Laporan").strip().title(),
            "terkirim": False,
        }
        with self._kunci:
            self.state.setdefault("bukti", []).append(bukti)
            self._simpan()
        return bukti

    def daftar_bukti(self, nama: str = "") -> list[dict[str, Any]]:
        fil = str(nama or "").lower().strip()
        return [
            b
            for b in self.state.get("bukti", [])
            if not fil or fil in b.get("nama", "").lower()
        ]

    def tandai_bukti_terkirim(self, nama: str) -> dict[str, Any] | None:
        fil = str(nama or "").lower().strip()
        with self._kunci:
            for bukti in reversed(self.state.get("bukti", [])):
                if not fil or fil in bukti.get("nama", "").lower():
                    bukti["terkirim"] = True
                    self._simpan()
                    return bukti
        return None

    def catat_pembelajaran(self, contoh: str, pola: str = "") -> dict[str, Any]:
        item = {
            "waktu": _waktu(),
            "contoh": _baris_ringkas(contoh, 240),
            "pola": _baris_ringkas(pola or contoh, 240),
        }
        with self._kunci:
            self.state.setdefault("pembelajaran", []).append(item)
            self._simpan()
        return item

    def daftar_pembelajaran(self) -> list[dict[str, Any]]:
        return list(self.state.get("pembelajaran", []))

    # ------------------------------------------------------------------
    # Pembaca format
    # ------------------------------------------------------------------
    def _dari_docx(self, path: Path) -> str:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml")
        akar = ET.fromstring(xml)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        keluaran: list[str] = []
        for paragraf in akar.findall(".//w:p", ns):
            teks = "".join((t.text or "") for t in paragraf.findall(".//w:t", ns))
            if teks.strip():
                keluaran.append(teks.strip())
        return "\n".join(keluaran)

    def _dari_xlsx(self, path: Path) -> str:
        dengan: list[str] = []
        with zipfile.ZipFile(path) as z:
            nama = z.namelist()
            bersama: list[str] = []
            if "xl/sharedStrings.xml" in nama:
                akar = ET.fromstring(z.read("xl/sharedStrings.xml"))
                ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                for item in akar.findall(".//m:si", ns):
                    bersama.append(
                        "".join((t.text or "") for t in item.findall(".//m:t", ns))
                    )
            lembar = sorted(
                n for n in nama if re.match(r"xl/worksheets/sheet\d+\.xml$", n)
            )
            for idx, sheet in enumerate(lembar, 1):
                dengan.append(f"# Lembar {idx}: {sheet}")
                akar = ET.fromstring(z.read(sheet))
                ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                for baris in akar.findall(".//m:row", ns):
                    sel: list[str] = []
                    for c in baris.findall("m:c", ns):
                        jenis = c.attrib.get("t", "")
                        v = c.find("m:v", ns)
                        nilai = "" if v is None else str(v.text or "")
                        if jenis == "s" and nilai.isdigit():
                            nilai = (
                                bersama[int(nilai)] if int(nilai) < len(bersama) else ""
                            )
                        elif jenis == "inlineStr":
                            nilai = "".join(
                                (t.text or "") for t in c.findall(".//m:t", ns)
                            )
                        sel.append(nilai)
                    dengan.append("\t".join(sel))
        return "\n".join(dengan)

    def _dari_pptx(self, path: Path) -> str:
        dengan: list[str] = []
        with zipfile.ZipFile(path) as z:
            slide = sorted(
                n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)
            )
            for idx, nama in enumerate(slide, 1):
                akar = ET.fromstring(z.read(nama))
                ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
                teks = [
                    (t.text or "").strip()
                    for t in akar.findall(".//a:t", ns)
                    if (t.text or "").strip()
                ]
                dengan.append(f"# Slide {idx}\n" + "\n".join(teks))
        return "\n\n".join(dengan)

    def _dari_rar(self, path: Path) -> str:
        try:
            import rars  # type: ignore

            with rars.RarFile(str(path)) as arsip:
                return "\n".join(
                    f"{m.filename}\t{m.size if hasattr(m, 'size') else '-'}"
                    for m in arsip
                )
        except Exception:
            pass
        alat = shutil.which("unrar")
        if alat:
            hasil = subprocess.run(
                [alat, "lb", str(path)],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if hasil.returncode == 0 and hasil.stdout.strip():
                return hasil.stdout.strip()
        raise ValueError(
            "RAR tidak bisa dibaca: modul 'rars' dan perintah 'unrar' tidak tersedia. "
            "Cara lain: pasang unrar atau ekstrak dengan 7-Zip lalu baca isinya."
        )

    def _info_gambar(self, path: Path) -> str:
        data = path.read_bytes()[:128]
        ekstensi = path.suffix.lower()
        if ekstensi == ".png" and data[:8] == b"\x89PNG\r\n\x1a\n":
            lebar = int.from_bytes(data[16:20], "big")
            tinggi = int.from_bytes(data[20:24], "big")
            return f"Gambar PNG {lebar}×{tinggi} piksel."
        if ekstensi in {".jpg", ".jpeg"} and data[:2] == b"\xff\xd8":
            for idx in range(2, len(data) - 9):
                if data[idx] == 0xFF and data[idx + 1] in {
                    0xC0,
                    0xC1,
                    0xC2,
                    0xC3,
                }:
                    tinggi = int.from_bytes(data[idx + 5 : idx + 7], "big")
                    lebar = int.from_bytes(data[idx + 7 : idx + 9], "big")
                    return f"Gambar JPEG {lebar}×{tinggi} piksel."
            return "Gambar JPEG terdeteksi, ukuran tidak terbaca dari header pendek."
        if ekstensi == ".gif" and data[:6] in {b"GIF87a", b"GIF89a"}:
            return f"Gambar GIF {int.from_bytes(data[6:8], 'little')}×{int.from_bytes(data[8:10], 'little')} piksel."
        if ekstensi == ".svg":
            return "Gambar SVG (vektor). Teks di dalamnya bisa dibaca langsung."
        ocr = shutil.which("tesseract")
        if ocr:
            hasil = subprocess.run(
                [ocr, str(path), "stdout", "-l", "ind+eng"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if hasil.returncode == 0 and hasil.stdout.strip():
                return "Hasil OCR: " + _baris_ringkas(hasil.stdout, 4000)
        return (
            "Format gambar dikenali, tetapi isi visual tidak bisa dibaca otomatis "
            "tanpa OCR. Cara lain: pasang tesseract atau berikan keterangan tertulis."
        )

    def _info_video(self, path: Path) -> str:
        alat = shutil.which("ffprobe")
        if not alat:
            return (
                "Video dikenali, tetapi ffprobe tidak tersedia untuk membaca "
                "durasi/resolusi. Cara lain: pasang FFmpeg."
            )
        hasil = subprocess.run(
            [
                alat,
                "-v",
                "error",
                "-show_entries",
                "format=duration,size:stream=width,height,codec_name",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if hasil.returncode != 0:
            return "Video tidak bisa dibaca ffprobe: " + _baris_ringkas(hasil.stderr)
        return _baris_ringkas(hasil.stdout, 1200)

    def _baca_mentah(self, path: Path) -> str:
        ekstensi = path.suffix.lower()
        if ekstensi == ".docx":
            return self._dari_docx(path)
        if ekstensi == ".xlsx":
            return self._dari_xlsx(path)
        if ekstensi == ".pptx":
            return self._dari_pptx(path)
        if ekstensi in {".zip", ".7z", ".tar", ".gz", ".tgz"}:
            if ekstensi == ".zip":
                with zipfile.ZipFile(path) as z:
                    return "\n".join(
                        f"{i.filename}\t{i.file_size}" for i in z.infolist()
                    )
            if tarfile_ok(path):
                import tarfile

                with tarfile.open(path, "r:*") as t:
                    return "\n".join(f"{m.name}\t{m.size}" for m in t.getmembers())
            raise ValueError("Arsip tidak bisa dibaca dengan stdlib.")
        if ekstensi == ".rar":
            return self._dari_rar(path)
        if ekstensi in FORMAT_DIDUKUNG["gambar"] and ekstensi != ".svg":
            return self._info_gambar(path)
        if ekstensi in FORMAT_DIDUKUNG["video"]:
            return self._info_video(path)
        if ekstensi == ".pdf":
            alat = shutil.which("pdftotext")
            if alat:
                hasil = subprocess.run(
                    [alat, str(path), "-"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if hasil.returncode == 0 and hasil.stdout.strip():
                    return hasil.stdout
            try:
                from .docs import baca_dokumen

                return baca_dokumen(path)
            except Exception as galat:
                raise ValueError(
                    "PDF tidak bisa dibaca: "
                    + str(galat)
                    + ". Cara lain: pasang pdftotext atau pypdf."
                ) from galat
        try:
            from .docs import baca_dokumen

            return baca_dokumen(path)
        except Exception as galat:
            raise ValueError(f"File tidak bisa dibaca: {galat}") from galat

    def _jelaskan(self, isi: str, nama: str) -> str:
        try:
            from .docs import ringkas

            pokok = ringkas(isi, 5)
        except Exception:
            kalimat = re.split(r"(?<=[.!?])\s+", " ".join(isi.split()))
            pokok = "\n".join("- " + k for k in kalimat[:5])
        return "\n".join(
            [
                f"📖 Penjelasan sederhana — {nama}",
                "",
                "Isi file (dibaca semua, ringkasan di bawah):",
                _baris_ringkas(isi, 12000) or "(kosong)",
                "",
                "Poin penting:",
                pokok or "- Tidak ada kalimat penting yang terdeteksi.",
            ]
        )

    # ------------------------------------------------------------------
    # Alur utama
    # ------------------------------------------------------------------
    def baca(self, path: str) -> str:
        p = self._resolusi(path)
        if not p.exists() or not p.is_file():
            raise FileNotFoundError(f"File tidak ditemukan: {p}")
        aman = self._periksa_keamanan(p, "baca")
        if aman:
            return aman
        isi = self._baca_mentah(p)
        hasil = self._jelaskan(isi, p.name)
        laporan = self._laporan("baca-" + _slug(p.stem), hasil)
        self._catat("baca", str(p))
        return hasil + f"\n\nLaporan: `{laporan}`"

    def buat(self, jenis: str, nama: str, isi: str = "") -> str:
        j = str(jenis or "teks").strip().lower()
        nama = str(nama or "").strip() or "hasil"
        ekstensi = Path(nama).suffix.lower() or None
        if not ekstensi:
            peta = {
                "teks": ".md",
                "dokumen": ".docx",
                "tabel": ".csv",
                "gambar": ".svg",
                "kode": ".py",
                "json": ".json",
                "html": ".html",
                "css": ".css",
                "javascript": ".js",
            }
            ekstensi = peta.get(j, ".md")
        target = self._resolusi(nama, tulis=True)
        if target.suffix.lower() != ekstensi:
            target = target.with_suffix(ekstensi)
        if target.exists() and not self._setuju(
            f"File sudah ada dan akan ditimpa: {target}. Lanjut? [y/N] "
        ):
            return "Dibatalkan — file lama tidak ditimpa."
        target.parent.mkdir(parents=True, exist_ok=True)
        isi = str(isi or "")
        if ekstensi == ".pdf":
            self._tulis_pdf(
                target,
                target.stem.replace("-", " ").title(),
                datetime.now().strftime("%Y-%m-%d"),
                [isi or "Laporan dibuat oleh Monday."],
                _baris_ringkas(isi, 120),
            )
        elif ekstensi == ".docx":
            self._tulis_docx(target, [isi or f"# {nama}"])
        elif ekstensi == ".xlsx":
            baris: list[list[str]] = []
            for baris_mentah in isi.splitlines():
                sel = [x.strip() for x in re.split(r"[,\t]", baris_mentah) if x.strip()]
                if sel:
                    baris.append(sel)
            self._tulis_xlsx(target, baris or [["Kolom 1", "Kolom 2"], ["Isi", "-"]])
        elif ekstensi == ".svg":
            target.write_text(self._svg_teks(nama, isi), encoding="utf-8")
            self._svg_ke_png(target)
        elif ekstensi == ".csv":
            self._tulis_csv(target, isi)
        else:
            target.write_text(
                isi or f"# {nama}\n\nDibuat oleh Monday.\n", encoding="utf-8"
            )
        kategori = (
            "Desain"
            if ekstensi in {".svg", ".png"}
            else (
                "Data"
                if ekstensi in {".csv", ".json", ".xlsx"}
                else "Kode" if ekstensi in FORMAT_DIDUKUNG["kode"] else "Dokumen"
            )
        )
        entri = self._simpan_ke_pustaka(
            kategori, target.stem, target, f"Dibuat: {j} {nama}."
        )
        self._catat("buat", str(target))
        return (
            f"✅ Dibuat: `{target}` ({_ukuran(target)})\n"
            f"   Pustaka: {self._format_baris(entri)}"
        )

    @staticmethod
    def _teks_pdf(teks: Any) -> str:
        """Amankan teks untuk string literal PDF (ASCII/WinAnsi)."""
        hasil: list[str] = []
        for huruf in str(teks if teks is not None else ""):
            kode = ord(huruf)
            if huruf in ("\\", "(", ")"):
                hasil.append("\\" + huruf)
            elif 32 <= kode < 127:
                hasil.append(huruf)
            elif huruf in "“”‘’":
                hasil.append('"' if huruf in "“”" else "'")
            elif huruf == "–" or huruf == "—":
                hasil.append("-")
            else:
                hasil.append("?")
        return "".join(hasil)

    def _tulis_pdf(
        self,
        target: Path,
        judul: str,
        tanggal: str,
        paragraf: list[str],
        ringkasan: str = "",
    ) -> None:
        """Buat PDF text-only siap baca memakai Python stdlib, tanpa dependency."""
        baris: list[str] = []

        def tambah(teks: str, ukuran: int = 11, atas: int = 0) -> None:
            potong = _baris_ringkas(teks, 92)
            for i, bagian in enumerate(
                [potong[j : j + 92] for j in range(0, len(potong), 92)] or [""]
            ):
                y = 790 - atas - i * 16
                baris.append(
                    f"BT /F1 {ukuran} Tf 52 {y} Td ({self._teks_pdf(bagian)}) Tj ET"
                )

        tambah(judul, 18)
        tambah("Tanggal: " + tanggal, 11, 28)
        tambah("Ringkasan: " + (ringkasan or "-"), 11, 48)
        posisi = 76
        for isi in paragraf:
            for kalimat in re.split(r"(?<=[.!?])\s+", " ".join(isi.split())):
                if not kalimat.strip():
                    continue
                tambah(kalimat, 11, posisi)
                posisi += 32
        aliran = "\n".join(baris).encode("latin-1", "replace")
        objek = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Length "
            + str(len(aliran)).encode()
            + b" >>\nstream\n"
            + aliran
            + b"\nendstream",
        ]
        isi = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offset = [0]
        for nomor, badan in enumerate(objek, 1):
            offset.append(len(isi))
            isi += f"{nomor} 0 obj\n".encode() + badan + b"\nendobj\n"
        xref = len(isi)
        isi += f"xref\n0 {len(objek) + 1}\n".encode()
        isi += b"0000000000 65535 f \n"
        for ofs in offset[1:]:
            isi += f"{ofs:010d} 00000 n \n".encode()
        isi += (
            f"trailer\n<< /Size {len(objek) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
        ).encode()
        target.write_bytes(bytes(isi))

    def _tulis_docx(self, target: Path, paragraf: list[str]) -> None:
        isi_paragraf = "".join(
            f"<w:p><w:r><w:t>{_escape_xml(x)}</w:t></w:r></w:p>" for x in paragraf
        )
        dokumen = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body>{isi_paragraf}</w:body></w:document>"
        )
        types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>"
        )
        rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>"
        )
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", types)
            z.writestr("_rels/.rels", rels)
            z.writestr("word/document.xml", dokumen)

    def _tulis_xlsx(self, target: Path, baris: list[list[Any]]) -> None:
        def sel(value: Any) -> str:
            return f'<c t="inlineStr"><is><t>{_escape_xml(value)}</t></is></c>'

        isi_baris = "".join(
            f'<row r="{i}">{"" .join(sel(x) for x in row)}</row>'
            for i, row in enumerate(baris, 1)
        )
        sheet = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f"<sheetData>{isi_baris}</sheetData></worksheet>"
        )
        types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            "</Types>"
        )
        rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        )
        workbook = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
        )
        wrels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            "</Relationships>"
        )
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", types)
            z.writestr("_rels/.rels", rels)
            z.writestr("xl/workbook.xml", workbook)
            z.writestr("xl/_rels/workbook.xml.rels", wrels)
            z.writestr("xl/worksheets/sheet1.xml", sheet)

    def _tulis_csv(self, target: Path, isi: str) -> None:
        baris: list[list[str]] = []
        for baris_mentah in str(isi or "").splitlines():
            if "," in baris_mentah or "\t" in baris_mentah:
                baris.append(
                    [x.strip() for x in re.split(r"[,\t]", baris_mentah) if x.strip()]
                )
            elif baris_mentah.strip():
                baris.append([baris_mentah.strip()])
        with target.open("w", encoding="utf-8", newline="") as f:
            penulis = csv.writer(f)
            penulis.writerows(baris or [["Kolom 1"], ["Isi"]])

    def _svg_teks(self, judul: str, isi: str) -> str:
        potongan = [
            f'<text x="24" y="64" font-size="28" fill="#4f46e5">{_escape_xml(judul)}</text>'
        ]
        for idx, baris in enumerate(_baris_ringkas(isi, 900).splitlines()[:12], 1):
            potongan.append(
                f'<text x="24" y="{100 + idx * 28}" font-size="18" fill="#111827">{_escape_xml(baris)}</text>'
            )
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="520" viewBox="0 0 900 520">'
            '<rect width="900" height="520" rx="24" fill="#f8fafc"/>'
            + "".join(potongan)
            + "</svg>"
        )

    def _svg_ke_png(self, svg: Path) -> Path | None:
        alat = shutil.which("rsvg-convert")
        if not alat:
            return None
        png = svg.with_suffix(".png")
        hasil = subprocess.run(
            [alat, "-w", "900", "-o", str(png), str(svg)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return png if hasil.returncode == 0 and png.exists() else None

    def _tulis_gambar_tabel(
        self, nama: str, baris: list[list[str]]
    ) -> tuple[Path, Path]:
        svg = self._resolusi(nama + ".svg", tulis=True)
        lebar = max(520, min(1200, 160 * max(1, len(baris[0]) if baris else 1)))
        tinggi = max(260, 60 + 34 * max(1, len(baris)))
        badan: list[str] = []
        for r, row in enumerate(baris[:18]):
            for c, nilai in enumerate(row[:6]):
                x = 20 + c * ((lebar - 40) / max(1, len(row[:6])))
                y = 56 + r * 30
                warna = "#e0e7ff" if r == 0 else "#ffffff"
                badan.append(
                    f'<rect x="{x:.0f}" y="{y}" width="{(lebar-40)/max(1,len(row[:6]))-6:.0f}" height="26" rx="6" fill="{warna}" stroke="#cbd5e1"/>'
                    f'<text x="{x+6:.0f}" y="{y+18}" font-size="13" fill="#0f172a">{_escape_xml(nilai)[:40]}</text>'
                )
        svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="'
            + str(lebar)
            + '" height="'
            + str(tinggi)
            + '"><rect width="100%" height="100%" fill="#f8fafc"/>'
            + "".join(badan)
            + "</svg>",
            encoding="utf-8",
        )
        png = self._svg_ke_png(svg)
        return svg, png or svg

    def bangun(self, jenis: str, topik: str, *, pratinjau: bool = False) -> str:
        j = str(jenis or "aplikasi").strip().lower()
        topik = str(topik or "").strip() or "proyek baru"
        if self.pembangun is not None and hasattr(self.pembangun, "bangun"):
            hasil = self.pembangun.bangun(
                j,
                topik,
                konfirmasi=self._setuju,
                pratinjau=pratinjau,
            )
        else:
            hasil = self.buat("dokumen", f"{_slug(topik)}/README.md", f"# {topik}\n")
        if pratinjau:
            return hasil
        self._catat("bangun", topik)
        return hasil + "\n   Catatan: diuji dengan `serbaguna uji <path>`."

    def tulis(self, jenis: str, topik: str, isi: str = "") -> str:
        j = str(jenis or "artikel").strip().lower()
        topik = str(topik or "").strip() or "topik"
        isi = str(isi or "").strip()
        judul = topik[:80]
        if j == "surat":
            isi = isi or "Isi surat ditulis di sini."
        templat = {
            "artikel": f"# {judul}\n\n## Pendahuluan\n\n{isi or topik}\n\n## Poin utama\n\n1. \n2. \n3. \n\n## Penutup\n\nRingkas pesan untuk pembaca.\n",
            "laporan": f"# Laporan — {judul}\n\nTanggal: {_waktu()}\n\n## Ringkasan\n\n{isi or topik}\n\n## Temuan\n\n- \n\n## Rekomendasi\n\n1. \n",
            "surat": f"Kepada Yth.,\n\nPerihal: {judul}\n\n{isi}\n\nHormat saya,\nMonday\n",
            "panduan": f"# Panduan — {judul}\n\n## Tujuan\n\n{isi or topik}\n\n## Langkah\n\n1. Siapkan bahan.\n2. Ikuti prosedur.\n3. Uji hasil.\n\n## Catatan\n\n- \n",
            "cerita": f"# {judul}\n\n{isi or 'Di sebuah ruang kerja kecil, sebuah ide mulai tumbuh.'}\n\nPada akhirnya, ide itu menjadi langkah nyata.\n",
            "caption": f"{judul}: {isi or 'Cerita singkat untuk media sosial.'} #Monday\n",
        }.get(j, f"# {judul}\n\n{isi or topik}\n")
        return self.buat("teks", f"{_slug(j)}-{_slug(topik)}.md", templat)

    def ekspresikan(self, dari: str, ke: str, isi: str) -> str:
        d = str(dari or "teks").lower()
        k = str(ke or "tabel").lower()
        isi = str(isi or "")
        nama = f"{_slug(d)}-ke-{_slug(k)}"
        if k in {"tabel", "csv"}:
            baris = [["No", "Isi"]]
            for idx, bagian in enumerate(
                [x.strip() for x in re.split(r"[\n;]", isi) if x.strip()][:40], 1
            ):
                baris.append([str(idx), bagian])
            return self.buat(
                "tabel", nama + ".csv", "\n".join(",".join(b) for b in baris)
            )
        if k in {"gambar", "png", "svg"} and d in {"tabel", "csv", "data"}:
            baris = []
            for baris_mentah in isi.splitlines():
                sel = [x.strip() for x in re.split(r"[,\t]", baris_mentah) if x.strip()]
                if sel:
                    baris.append(sel)
            svg, gambar = self._tulis_gambar_tabel(nama, baris or [["Kolom 1"]])
            entri = self._simpan_ke_pustaka(
                "Desain", nama, gambar, "Tabel diubah jadi gambar."
            )
            return (
                f"🖼️ Gambar: `{gambar}` (SVG: `{svg}`)\n   {self._format_baris(entri)}"
            )
        if k in {"cerita", "narasi"}:
            kalimat = [x.strip() for x in re.split(r"(?<=[.!?])\s+", isi) if x.strip()][
                :8
            ]
            cerita = (
                "# "
                + nama.replace("-", " ").title()
                + "\n\n"
                + "\n\n".join(f"{i}. {x}" for i, x in enumerate(kalimat, 1))
            )
            return self.buat("teks", nama + ".md", cerita)
        if k in {"contoh", "ide"}:
            contoh = (
                f"# Contoh — {d} ke {k}\n\n## Ide\n\n{isi or 'Belum ada isi.'}\n\n"
                "## Contoh penerapan\n\n1. Siapkan data.\n2. Terapkan ide.\n3. Uji hasil.\n"
            )
            return self.buat("teks", nama + ".md", contoh)
        return (
            f"Bentuk '{k}' belum didukung. Cara lain: pilih tabel, gambar, cerita, "
            "atau contoh. " + self.format_info()
        )

    def ekstrak(self, path: str, fokus: str = "") -> str:
        p = self._resolusi(path)
        if not p.exists():
            raise FileNotFoundError(f"File tidak ditemukan: {p}")
        aman = self._periksa_keamanan(p, "ekstrak")
        if aman:
            return aman
        isi = self._baca_mentah(p)
        kata = [x.strip().lower() for x in re.split(r"[,\s]+", fokus) if x.strip()]
        kalimat = [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", isi) if x.strip()]
        if kata:
            kalimat = [
                k for k in kalimat if any(w in k.lower() for w in kata)
            ] or kalimat
        pokok = kalimat[:12]
        poin = [f"- {_baris_ringkas(x, 300)}" for x in pokok] or ["- Tidak ada."]
        hasil = "\n".join(
            [
                f"🔎 Ekstraksi data — {p.name}",
                f"   Fokus: {fokus or 'poin penting'}",
                f"   Ukuran sumber: {_ukuran(p)}",
                "",
                "Data penting:",
                *poin,
                "",
                "Yang dibuang: pembukaan berulang, baris kosong, dan kalimat tidak relevan.",
            ]
        )
        laporan = self._laporan("ekstrak-" + _slug(p.stem), hasil)
        entri = self._simpan_ke_pustaka("Laporan", "ekstrak-" + p.stem, laporan, hasil)
        self._catat("ekstrak", str(p))
        return hasil + f"\n\nLaporan: `{laporan}`\nPustaka: {self._format_baris(entri)}"

    def perbaiki(self, path: str, masalah: str = "") -> str:
        p = self._resolusi(path)
        if not p.exists():
            raise FileNotFoundError(f"File tidak ditemukan: {p}")
        aman = self._periksa_keamanan(p, "perbaiki")
        if aman:
            return aman
        mentah = p.read_text(encoding="utf-8", errors="replace")
        perbaikan = re.sub(r"[ \t]+$", "", mentah, flags=re.M)
        perbaikan = re.sub(r" {2,}", " ", perbaikan)
        perbaikan = re.sub(r"\n{4,}", "\n\n\n", perbaikan).rstrip() + "\n"
        riwayat: list[str] = []
        ekstensi = p.suffix.lower()
        if ekstensi == ".json":
            try:
                objek = json.loads(mentah)
                perbaikan = json.dumps(objek, ensure_ascii=False, indent=2) + "\n"
                riwayat.append("JSON valid dan diformat ulang.")
            except json.JSONDecodeError as galat:
                riwayat.append(f"JSON error baris {galat.lineno}: {galat.msg}")
        elif ekstensi == ".py":
            try:
                ast.parse(mentah)
                riwayat.append("Sintaks Python valid.")
            except SyntaxError as galat:
                riwayat.append(
                    f"SyntaxError baris {galat.lineno}: {galat.msg}. "
                    "Periksa tanda kurung, titik koma, dan indentasi."
                )
        elif ekstensi == ".csv":
            try:
                list(csv.reader(perbaikan.splitlines()))
                riwayat.append("CSV bisa dibaca.")
            except csv.Error as galat:
                riwayat.append("CSV error: " + str(galat))
        diff = "\n".join(
            difflib.unified_diff(
                mentah.splitlines(),
                perbaikan.splitlines(),
                fromfile="sebelum",
                tofile="sesudah",
                lineterm="",
            )
        )
        target = self._resolusi(p.stem + "-diperbaiki" + p.suffix, tulis=True)
        if target.exists() and not self._setuju(
            f"Hasil perbaikan sudah ada dan akan ditimpa: {target}. Lanjut? [y/N] "
        ):
            return "Dibatalkan — perbaikan lama tidak ditimpa."
        target.write_text(perbaikan, encoding="utf-8")
        laporan = self._laporan(
            "perbaiki-" + _slug(p.stem),
            f"# Perbaikan {p.name}\n\nMasalah: {masalah or 'format/isi'}\n\n"
            + "\n".join(riwayat)
            + "\n\n## Perubahan\n\n```diff\n"
            + diff[:6000]
            + "\n```\n",
        )
        entri = self._simpan_ke_pustaka(
            "Kode" if ekstensi in FORMAT_DIDUKUNG["kode"] else "Dokumen",
            target.stem,
            target,
            "Diperbaiki: " + "; ".join(riwayat),
        )
        self._catat("perbaiki", str(p))
        return (
            f"🛠️ Hasil perbaikan: `{target}`\n"
            + "\n".join("- " + x for x in riwayat)
            + f"\nLaporan: `{laporan}`\nPustaka: {self._format_baris(entri)}"
        )

    def jalankan(self, perintah: str, bahasa: str = "python") -> str:
        teks = str(perintah or "").strip()
        if not teks:
            raise ValueError("Perintah/kode tidak boleh kosong.")
        if PERINTAH_BERBAHAYA.search(teks) and not self._setuju(
            f"Perintah ini mengubah sistem atau memakai shell. Izinkan: {_baris_ringkas(teks, 160)}? [y/N] "
        ):
            return "Dibatalkan — perintah berisiko tidak dijalankan."
        try:
            argumen = shlex.split(teks)
        except ValueError as galat:
            return "Perintah tidak bisa dipecah: " + str(galat)
        if not argumen:
            return "Tidak ada perintah."
        if shutil.which("bash") and argumen[0] in {"bash", "sh"}:
            return "Gunakan perintah dengan argumen list; shell meta ditolak."
        try:
            hasil = subprocess.run(
                argumen,
                shell=False,
                cwd=self.workspace,
                capture_output=True,
                text=True,
                timeout=30,
            )
        except FileNotFoundError:
            return f"Perintah tidak ditemukan: {argumen[0]}"
        except subprocess.TimeoutExpired:
            return "Perintah melebihi batas 30 detik dan dihentikan."
        laporan = self._laporan(
            "jalankan-" + _slug(argumen[0]),
            f"# Eksekusi\n\nPerintah: `{teks}`\nKode keluar: {hasil.returncode}\n\n"
            f"## stdout\n\n{hasil.stdout[:6000]}\n\n## stderr\n\n{hasil.stderr[:6000]}\n",
        )
        self._catat("jalankan", teks)
        return (
            f"▶️ Selesai (kode {hasil.returncode})\n"
            f"stdout: {_baris_ringkas(hasil.stdout, 1200) or '(kosong)'}\n"
            f"stderr: {_baris_ringkas(hasil.stderr, 600) or '(kosong)'}\n"
            f"Laporan: `{laporan}`"
        )

    def simpan(self, kategori: str, nama: str, isi: str, ringkasan: str = "") -> str:
        target = self._resolusi(nama, tulis=True)
        if target.exists() and not self._setuju(
            f"File akan ditimpa: {target}. Lanjut? [y/N] "
        ):
            return "Dibatalkan — file lama tidak ditimpa."
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(isi or ""), encoding="utf-8")
        ringkas = ringkasan or _baris_ringkas(isi, 160) or "Hasil kerja Monday."
        entri = self._simpan_ke_pustaka(kategori, target.stem, target, ringkas)
        self._catat("simpan", str(target))
        return f"💾 Tersimpan.\n   {self._format_baris(entri)}"

    def kunci(self, path: str) -> str:
        p = self._resolusi(path)
        if not p.exists():
            raise FileNotFoundError(f"File tidak ditemukan: {p}")
        kunci = self.state.get("kunci") or {}
        if str(p) in kunci and not self._setuju(
            f"File sudah terkunci dan akan dikunci ulang: {p}. Lanjut? [y/N] "
        ):
            return "Dibatalkan — kunci lama dipertahankan."
        if not self._setuju(
            f"Kunci file penting ini agar tidak diubah/hapus sembarangan: {p}? [y/N] "
        ):
            return "Dibatalkan — file tidak dikunci."
        os.chmod(p, 0o444)
        with self._kunci:
            kunci[str(p)] = {"waktu": _waktu(), "sha256": _hash_file(p)}
            self.state["kunci"] = kunci
            self._simpan()
        self._catat("kunci", str(p))
        return f"🔒 Terkunci: `{p}` (mode 0444). Buka dengan `serbaguna buka kunci <path>`."

    def buka_kunci(self, path: str) -> str:
        p = self._resolusi(path)
        kunci = self.state.get("kunci") or {}
        if str(p) not in kunci:
            return "File tidak tercatat sebagai terkunci."
        if not self._setuju(f"Buka kunci file ini: {p}? [y/N] "):
            return "Dibatalkan — kunci tetap terpasang."
        os.chmod(p, 0o644)
        with self._kunci:
            kunci.pop(str(p), None)
            self.state["kunci"] = kunci
            self._simpan()
        self._catat("buka_kunci", str(p))
        return f"🔓 Kunci dibuka: `{p}`."

    def compile(self, path: str, final: bool = False) -> str:
        p = self._resolusi(path)
        if not p.exists():
            raise FileNotFoundError(f"File tidak ditemukan: {p}")
        aman = self._periksa_keamanan(p, "compile")
        if aman:
            return aman
        if final and not self._setuju(
            f"Compile versi final akan menulis artefak dan mungkin menimpa hasil lama: {p}. Lanjut? [y/N] "
        ):
            return "Dibatalkan — compile final tidak dijalankan."
        ekstensi = p.suffix.lower()
        pesan: list[str] = []
        sukses = False
        if ekstensi == ".py":
            import py_compile

            keluaran = self._resolusi(
                p.stem + (".final.pyc" if final else ".pyc"), tulis=True
            )
            if keluaran.exists() and not self._setuju(
                f"Artefak lama akan ditimpa: {keluaran}. Lanjut? [y/N] "
            ):
                return "Dibatalkan — artefak lama dipertahankan."
            try:
                py_compile.compile(str(p), cfile=str(keluaran), doraise=True)
                sukses = True
                pesan.append(f"Artefak: `{keluaran}`")
            except py_compile.PyCompileError as galat:
                pesan.append("Error: " + str(galat))
                pesan.append(
                    "Cara memperbaiki: periksa baris yang disebut, tanda kurung, indentasi, dan import."
                )
        elif ekstensi == ".json":
            try:
                json.loads(p.read_text(encoding="utf-8"))
                sukses = True
                pesan.append("JSON valid, siap dipakai.")
            except json.JSONDecodeError as galat:
                pesan.append(f"Error baris {galat.lineno}: {galat.msg}")
                pesan.append(
                    "Cara memperbaiki: periksa koma, tanda kutip, dan kurung kurawal."
                )
        elif ekstensi in {".sh"}:
            alat = shutil.which("bash")
            if not alat:
                pesan.append("bash tidak tersedia.")
            else:
                hasil = subprocess.run(
                    [alat, "-n", str(p)], capture_output=True, text=True, timeout=15
                )
                sukses = hasil.returncode == 0
                pesan.append(
                    hasil.stderr
                    or ("Sintaks shell valid." if sukses else "Sintaks error.")
                )
        elif ekstensi in {".js", ".ts"}:
            alat = shutil.which("node")
            if not alat:
                pesan.append(
                    "Node.js tidak tersedia; gunakan `node --check` bila dipasang."
                )
            else:
                hasil = subprocess.run(
                    [alat, "--check", str(p)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                sukses = hasil.returncode == 0
                pesan.append(
                    hasil.stderr
                    or ("Sintaks JavaScript valid." if sukses else "Sintaks error.")
                )
        elif ekstensi in {".java"}:
            alat = shutil.which("javac")
            if not alat:
                pesan.append(
                    "javac tidak tersedia; pasang JDK atau pakai `serbaguna uji`."
                )
            else:
                hasil = subprocess.run(
                    [alat, "-d", str(self.akar / "build"), str(p)],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                sukses = hasil.returncode == 0
                pesan.append(
                    hasil.stderr
                    or ("Kompilasi Java berhasil." if sukses else "Kompilasi gagal.")
                )
        elif ekstensi in {".cpp", ".cc", ".c"}:
            alat = shutil.which("g++") or shutil.which("clang++")
            if not alat:
                pesan.append("Compiler C/C++ tidak tersedia.")
            else:
                keluaran = self._resolusi(
                    p.stem + (".final" if final else ".bin"), tulis=True
                )
                hasil = subprocess.run(
                    [alat, str(p), "-o", str(keluaran)],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                sukses = hasil.returncode == 0
                pesan.append(
                    hasil.stderr
                    or (f"Program: `{keluaran}`" if sukses else "Kompilasi gagal.")
                )
        else:
            pesan.append(
                "Compile otomatis belum tersedia untuk ekstensi ini. "
                "Gunakan `serbaguna uji` atau pilih Python/JSON/JS/Java/C++."
            )
        laporan = self._laporan(
            "compile-" + _slug(p.stem),
            f"# Compile {p.name}\n\nFinal: {final}\n\n"
            + "\n".join(pesan)
            + f"\n\nHasil: {'BERHASIL' if sukses else 'GAGAL'}\n",
        )
        entri = self._simpan_ke_pustaka(
            "Laporan",
            "compile-" + p.stem,
            laporan,
            "Compile " + ("BERHASIL" if sukses else "GAGAL"),
        )
        self._catat("compile", str(p))
        return (
            ("✅ Compile berhasil" if sukses else "⚠️ Compile gagal")
            + f" — {p.name}\n   "
            + "\n   ".join(pesan)
            + f"\n   Laporan: `{laporan}`\n   {self._format_baris(entri)}"
        )

    def bandingkan(self, path1: str, path2: str) -> str:
        a = self._resolusi(path1)
        b = self._resolusi(path2)
        for p in (a, b):
            if not p.exists():
                raise FileNotFoundError(f"File tidak ditemukan: {p}")
            aman = self._periksa_keamanan(p, "bandingkan")
            if aman:
                return aman
        teks_a = self._baca_mentah(a)
        teks_b = self._baca_mentah(b)
        rasio = difflib.SequenceMatcher(None, teks_a, teks_b).ratio()
        diff = "\n".join(
            difflib.unified_diff(
                teks_a.splitlines(),
                teks_b.splitlines(),
                fromfile=str(a.name),
                tofile=str(b.name),
                lineterm="",
            )
        )
        lebih_baru = a if a.stat().st_mtime >= b.stat().st_mtime else b
        valid_as = self._uji_sederhana(a)
        valid_bs = self._uji_sederhana(b)
        lebih_benar = a if valid_as["skor"] >= valid_bs["skor"] else b
        hasil = "\n".join(
            [
                f"⚖️ Perbandingan — {a.name} vs {b.name}",
                f"   Persamaan: {rasio * 100:.1f}%",
                f"   Ukuran: {_ukuran(a)} vs {_ukuran(b)}",
                f"   Lebih baru: `{lebih_baru.name}` ({_waktu_file(lebih_baru)})",
                f"   Lebih benar (heuristik validitas): `{lebih_benar.name}`",
                f"   Alasan: A={valid_as['catatan']}; B={valid_bs['catatan']}",
                "",
                "Perbedaan (unified diff):",
                "```diff",
                diff[:8000] or "(tidak ada perbedaan teks)",
                "```",
            ]
        )
        laporan = self._laporan(
            "bandingkan-" + _slug(a.stem) + "-" + _slug(b.stem), hasil
        )
        entri = self._simpan_ke_pustaka(
            "Laporan", "bandingkan-" + a.stem, laporan, hasil
        )
        self._catat("bandingkan", f"{a} vs {b}")
        return hasil + f"\n\nLaporan: `{laporan}`\nPustaka: {self._format_baris(entri)}"

    def _uji_sederhana(self, p: Path) -> dict[str, Any]:
        ekstensi = p.suffix.lower()
        skor = 1
        catatan = "dapat dibaca"
        try:
            if ekstensi == ".json":
                json.loads(p.read_text(encoding="utf-8"))
            elif ekstensi == ".py":
                ast.parse(p.read_text(encoding="utf-8", errors="replace"))
            elif ekstensi == ".zip":
                with zipfile.ZipFile(p) as z:
                    if z.testzip():
                        raise ValueError("CRC rusak")
            elif ekstensi in {".docx", ".xlsx", ".pptx"}:
                with zipfile.ZipFile(p) as z:
                    if z.testzip():
                        raise ValueError("CRC rusak")
                    for nama in z.namelist():
                        if nama.endswith(".xml"):
                            ET.fromstring(z.read(nama))
        except Exception as galat:
            skor = 0
            catatan = "error: " + _baris_ringkas(str(galat), 120)
        return {"skor": skor, "catatan": catatan}

    def uji(self, path: str) -> str:
        p = self._resolusi(path)
        if not p.exists():
            raise FileNotFoundError(f"File tidak ditemukan: {p}")
        aman = self._periksa_keamanan(p, "uji")
        if aman:
            return aman
        hasil_uji = self._uji_sederhana(p)
        try:
            isi = self._baca_mentah(p)
            bisa_dibuka = True
            jumlah = len(isi)
        except Exception as galat:
            bisa_dibuka = False
            jumlah = 0
            hasil_uji = {"skor": 0, "catatan": "error: " + str(galat)}
        laporan = self._laporan(
            "uji-" + _slug(p.stem),
            f"# Uji {p.name}\n\n- Ada: ya\n- Bisa dibuka: {bisa_dibuka}\n"
            f"- Karakter terbaca: {jumlah}\n- Validitas: {hasil_uji['catatan']}\n"
            f"- Ukuran: {_ukuran(p)}\n- SHA-256: {_hash_file(p)}\n",
        )
        entri = self._simpan_ke_pustaka(
            "Laporan", "uji-" + p.stem, laporan, hasil_uji["catatan"]
        )
        self._catat("uji", str(p))
        return (
            f"🧪 Uji `{p.name}`\n"
            f"   Ada: ✅ · Bisa dibuka: {'✅' if bisa_dibuka else '❌'}\n"
            f"   Validitas: {hasil_uji['catatan']}\n"
            f"   Laporan: `{laporan}`\n   {self._format_baris(entri)}"
        )

    def kirim(self, tujuan: str, isi: str) -> str:
        if not self._setuju(
            f"Kirim/publikasikan ke '{tujuan}'? Aksi ini tidak bisa dibatalkan setelah dikirim. [y/N] "
        ):
            return "Dibatalkan — tidak ada yang dikirim atau dipublikasikan."
        target = self._resolusi("draf-" + _slug(tujuan) + ".md", tulis=True)
        target.write_text(
            f"# Draf kirim ke {tujuan}\n\nStatus: menunggu pengiriman manual.\n\n{isi}\n",
            encoding="utf-8",
        )
        entri = self._simpan_ke_pustaka(
            "Dokumen", target.stem, target, "Draf siap kirim ke " + tujuan
        )
        self._catat("kirim", tujuan)
        return (
            f"📤 Draf disiapkan: `{target}`. Monday tidak mengirim otomatis.\n"
            f"   {self._format_baris(entri)}"
        )


def tarfile_ok(path: Path) -> bool:
    try:
        import tarfile

        return tarfile.is_tarfile(path)
    except Exception:
        return False


def _waktu_file(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
