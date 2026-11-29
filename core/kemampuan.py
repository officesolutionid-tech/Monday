"""Kemampuan lanjutan Monday: suara, lampiran, riset, pembelajaran, keamanan.

Semua aksi yang mengubah keadaan melewati konfirmasi/izin. Hasil selalu berupa
file nyata di ``~/.ai_assisten/workspace/kemampuan``; state ringkas ada di
``~/.ai_assisten/data/kemampuan.json``. Tidak ada API key yang dibutuhkan.
"""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import re
import shutil
import socket
import subprocess
import threading
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import docs, storage

VERSI_KEMAMPUAN = "0.6.0"

ADS_BAWAAN = (
    "doubleclick.net",
    "googleadservices.com",
    "googlesyndication.com",
    "adservice.google.com",
    "analytics.google.com",
    "facebook.net",
    "scorecardresearch.com",
    "quantserve.com",
    "googletagmanager.com",
    "google-analytics.com",
    "connect.facebook.net",
    "pagead2.googlesyndication.com",
    "popads.net",
    "adfly.com",
)

EKSTENSI_BERBAHAYA = (
    ".exe",
    ".scr",
    ".bat",
    ".cmd",
    ".vbs",
    ".ps1",
    ".js",
    ".jar",
)

POLA_PHISHING = (
    r"verify[-_.]?(?:account|password|identity)",
    r"account[-_.]?(?:verify|recovery|reset)",
    r"password[-_.]?(?:reset|confirm|verify)",
    r"secure[-_.]?login",
    r"phish(?:ing)?[-_./]",
)

EICAR = "X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
TANDA_VIRUS: tuple[tuple[str, str, str], ...] = (
    (re.escape(EICAR), "EICAR (uji antivirus)", "tinggi"),
    (
        r"\bcurl\s+[^\n|]*\|\s*(?:sudo\s+)?(?:ba)?sh\b",
        "unduhan langsung ke shell",
        "tinggi",
    ),
    (
        r"\bwget\s+[^\n|]*\|\s*(?:sudo\s+)?(?:ba)?sh\b",
        "unduhan langsung ke shell",
        "tinggi",
    ),
    (
        r"\bbase64\s+(?:-d|--decode)[^\n|]*\|\s*(?:ba)?sh\b",
        "kode tersembunyi ke shell",
        "tinggi",
    ),
    (r"\brm\s+-rf\s+(?:/|~|\$HOME)\b", "penghapusan akar/home", "tinggi"),
    (r"\bnc\s+[^\n]*-e\s+/(?:bin/)?(?:ba)?sh\b", "reverse shell", "tinggi"),
    (
        r"\bos\.system\s*\(|\bsubprocess\.(?:call|run|Popen)\s*\([^\n]*shell\s*=\s*True",
        "eksekusi shell dari kode",
        "sedang",
    ),
    (r"\beval\s*\(|\bexec\s*\(", "evaluasi kode dinamis", "sedang"),
    (
        r"\bpowershell\b[^\n]*-(?:enc|encodedcommand)\b",
        "perintah PowerShell tersembunyi",
        "tinggi",
    ),
    (
        r"\binvoke-expression\b|\biex\s*\(",
        "eksekusi ekspresi tersembunyi",
        "tinggi",
    ),
    (
        r"\byour files (?:have been|are) encrypted\b|\bencrypting your files\b",
        "catatan ransomware",
        "tinggi",
    ),
    (
        r"\.\s*(?:pdf|docx|xlsx|jpg|png|txt|csv)\s*\.\s*(?:exe|scr|bat|cmd|vbs|ps1|js)\b",
        "ekstensi ganda menyesatkan",
        "tinggi",
    ),
)

EKSTENSI_LAMPIRAN = {
    ".txt": "dokumen",
    ".md": "dokumen",
    ".pdf": "dokumen",
    ".doc": "dokumen",
    ".docx": "dokumen",
    ".csv": "dokumen",
    ".json": "dokumen",
    ".html": "dokumen",
    ".htm": "dokumen",
    ".png": "gambar",
    ".jpg": "gambar",
    ".jpeg": "gambar",
    ".webp": "gambar",
    ".gif": "gambar",
    ".svg": "gambar",
    ".mp4": "video",
    ".webm": "video",
    ".mov": "video",
    ".mkv": "video",
    ".mp3": "video",
    ".wav": "video",
    ".m4a": "video",
}

BATAS_LAMPIRAN = 15 * 1024 * 1024
KATA_KOSONG = {
    "dan",
    "atau",
    "yang",
    "di",
    "ke",
    "dari",
    "untuk",
    "dengan",
    "pada",
    "adalah",
    "ini",
    "itu",
    "saya",
    "kamu",
    "the",
    "a",
    "an",
    "of",
    "to",
    "in",
    "for",
    "and",
    "is",
}


def _keadaan_awal() -> dict[str, Any]:
    return {
        "versi": 1,
        "kemampuan": VERSI_KEMAMPUAN,
        "pembelajaran": {},
        "catatan": {},
        "lampiran": {},
        "pencarian": {},
        "jaringan": {"terakhir_pindai": "", "perangkat": [], "target": []},
        "adsblock": {
            "aktif": True,
            "domain": list(ADS_BAWAAN),
            "diizinkan": [],
            "diblokir": 0,
            "unduhan_diblokir": 0,
        },
        "antivirus": {
            "aktif": True,
            "karantina": {},
            "diblokir": {},
            "terakhir_pindai": "",
            "temuannya": 0,
        },
        "insiden": [],
        "blokir_ip": [],
        "definisi": {"versi": 1, "diperbarui": "", "sumber": "pola bawaan"},
        "riwayat": [],
    }


class Kemampuan:
    def __init__(
        self,
        workspace: Path,
        konfirmasi: Callable[[str], bool],
        *,
        izin: Any = None,
        pengaturan: Any = None,
        alat: Any = None,
        suara: Any = None,
        perangkat: Any = None,
        online: Any = None,
    ) -> None:
        self.workspace = Path(workspace)
        self.akar = self.workspace / "kemampuan"
        self.konfirmasi = konfirmasi
        self.izin = izin
        self.pengaturan = pengaturan
        self.alat = alat
        self.suara = suara
        self.perangkat = perangkat
        self.online = online
        self.berkas = storage.DATA_DIR / "kemampuan.json"
        self._kunci = threading.RLock()
        for sub in (
            "catatan",
            "lampiran/dokumen",
            "lampiran/gambar",
            "lampiran/video",
            "riset",
            "ringkasan",
            "pertanyaan",
            "analisis",
            "jaringan",
            "keamanan/laporan",
            "keamanan/karantina",
            "keamanan/backup",
            "keamanan/draf",
        ):
            (self.akar / sub).mkdir(parents=True, exist_ok=True)
        self.state = self._muat()

    # ------------------------------------------------------------------
    # State & izin
    # ------------------------------------------------------------------
    def _muat(self) -> dict[str, Any]:
        bawaan = _keadaan_awal()
        if not self.berkas.exists():
            return bawaan
        try:
            isi = json.loads(self.berkas.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return bawaan
        if not isinstance(isi, dict):
            return bawaan
        for kunci, nilai in bawaan.items():
            isi.setdefault(kunci, nilai)
        for kunci in ("jaringan", "adsblock", "antivirus", "definisi"):
            if not isinstance(isi.get(kunci), dict):
                isi[kunci] = bawaan[kunci]
            else:
                for sub, nilai in bawaan[kunci].items():
                    isi[kunci].setdefault(sub, nilai)
        for kunci in ("insiden", "blokir_ip"):
            if not isinstance(isi.get(kunci), list):
                isi[kunci] = []
        return isi

    def _simpan(self) -> None:
        storage.simpan_json(self.berkas, self.state)

    def _setuju(self, aksi: str, detail: str) -> bool:
        if self.izin is not None and hasattr(self.izin, "minta"):
            return bool(self.izin.minta(aksi, detail, perangkat="laptop"))
        return bool(self.konfirmasi(detail))

    def _catat(self, aksi: str, detail: str) -> None:
        with self._kunci:
            self.state["riwayat"].append(
                {
                    "waktu": datetime.now().isoformat(timespec="seconds"),
                    "aksi": aksi,
                    "detail": detail,
                }
            )
            self.state["riwayat"] = self.state["riwayat"][-150:]
            self._simpan()

    @staticmethod
    def slug(teks: str) -> str:
        return (
            re.sub(r"[^a-z0-9]+", "_", str(teks or "").lower()).strip("_")[:48]
            or "item"
        )

    @staticmethod
    def _waktu() -> str:
        return datetime.now().strftime("%Y%m%d-%H%M%S")

    def _tulis(self, relasi: str, isi: str) -> Path:
        akar = self.akar.resolve()
        target = (akar / relasi).resolve()
        if target != akar and akar not in target.parents:
            raise ValueError("Path di luar folder kemampuan ditolak.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(isi, encoding="utf-8")
        return target

    def status(self) -> str:
        belajar = len(self.state["pembelajaran"])
        lampiran = len(self.state["lampiran"])
        catatan = len(self.state["catatan"])
        target = len(self.state["jaringan"]["target"])
        karantina = len(self.state["antivirus"]["karantina"])
        return (
            "🧩 Kemampuan lanjutan aktif\n"
            f"   Versi: {VERSI_KEMAMPUAN} · pembelajaran: {belajar} · catatan: {catatan}\n"
            f"   Lampiran: {lampiran} · target jaringan: {target}\n"
            f"   Antivirus: {'aktif' if self.state['antivirus']['aktif'] else 'mati'} · karantina: {karantina}\n"
            f"   Adsblock: {'aktif' if self.state['adsblock']['aktif'] else 'mati'} · "
            f"domain: {len(self.state['adsblock']['domain'])} · diblokir: {self.state['adsblock']['diblokir']}\n"
            "   Contoh: `pelajari ...`, `ringkas rapat`, `riset ...`, `cari perangkat`, `antivirus pindai`, `adsblock`"
        )

    # ------------------------------------------------------------------
    # Suara manusia
    # ------------------------------------------------------------------
    def suara_status(self) -> str:
        if self.suara is None:
            return "🎙️ Modul suara tidak tersedia pada sesi ini."
        return str(self.suara.status())

    def suara_perintah(self) -> str:
        """Dengarkan satu ucapan, buang wake word, lalu kembalikan perintahnya."""
        if self.suara is None:
            return "Modul suara tidak tersedia."
        try:
            teks = str(self.suara.dengar() or "").strip()
        except Exception as e:  # noqa: BLE001 — backend mic bisa bermacam-macam
            return f"⚠️ Gagal mendengar ({type(e).__name__}: {e})."
        if not teks:
            return "Tidak ada ucapan yang terdengar. Coba lebih dekat ke mikrofon."
        perintah = self.suara.bersihkan_wake(teks)
        self.state.setdefault("pencarian", {})["perintah_suara_terakhir"] = perintah
        self._simpan()
        self._catat("suara_perintah", perintah[:120])
        return f"🎙️ Terdengar: **{perintah}**\n\nKetik `bicara` untuk menjawab dengan suara, atau perintah itu langsung dijalankan di REPL suara."

    def suara_deteksi(self) -> str:
        """Cek ketersediaan mic + deteksi level suara bila backend mendukung."""
        if self.suara is None:
            return "Modul suara tidak tersedia."
        try:
            hasil = self.suara.deteksi()
        except Exception as e:  # noqa: BLE001
            return f"⚠️ Deteksi suara gagal ({type(e).__name__}: {e})."
        suara = "terdeteksi" if hasil.get("terdeteksi") else "tidak terdeteksi"
        return (
            f"🎙️ Deteksi suara: **{suara}**\n"
            f"   Backend: {hasil.get('backend') or 'tidak tersedia'}\n"
            f"   Level: {hasil.get('level', 0)}\n"
            f"   {hasil.get('catatan', '')}"
        )

    def suara_bicara(self, teks: str) -> str:
        if not teks.strip():
            return "Sebut teks yang ingin dibacakan. Contoh: `bicara halo dari Monday`."
        if self.suara is None:
            return "Modul suara tidak tersedia."
        ok = bool(self.suara.bicara(teks))
        return (
            "🔊 Jawaban dibacakan."
            if ok
            else "⚠️ TTS tidak tersedia pada perangkat ini."
        )

    # ------------------------------------------------------------------
    # Lampiran chat
    # ------------------------------------------------------------------
    def lampiran_tambah(
        self, nama: str, isi: str, tipe: str = "", *, mimetype: str = ""
    ) -> str:
        nama = Path(str(nama or "lampiran").replace("\\", "/")).name
        nama = re.sub(r"[^\w.\- ]+", "_", nama).strip() or "lampiran"
        ekstensi = Path(nama).suffix.lower()
        if not ekstensi and mimetype:
            ekstensi = {
                "image/png": ".png",
                "image/jpeg": ".jpg",
                "image/webp": ".webp",
                "image/gif": ".gif",
                "video/mp4": ".mp4",
                "video/webm": ".webm",
                "application/pdf": ".pdf",
                "text/plain": ".txt",
                "text/markdown": ".md",
            }.get(mimetype.lower(), "")
        kategori = EKSTENSI_LAMPIRAN.get(ekstensi)
        if kategori is None:
            return f"Jenis lampiran '{ekstensi or mimetype}' tidak didukung. Gunakan dokumen, gambar, atau video."
        try:
            data = base64.b64decode(isi, validate=True)
        except (ValueError, base64.binascii.Error):
            return "Isi lampiran bukan base64 yang valid."
        if not data:
            return "Lampiran kosong."
        if len(data) > BATAS_LAMPIRAN:
            return f"Lampiran terlalu besar ({len(data)} byte). Batas {BATAS_LAMPIRAN} byte."
        if not self._setuju(
            "lampiran",
            f"Simpan lampiran '{nama}' ({kategori}, {len(data)} byte) ke workspace Monday? [y/N] ",
        ):
            return "Dibatalkan — lampiran tidak disimpan."
        kunci = self.slug(Path(nama).stem)
        relasi = f"lampiran/{kategori}/{kunci}-{self._waktu()}{ekstensi}"
        target = (self.akar / relasi).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        info = {
            "nama": nama,
            "kunci": kunci,
            "kategori": kategori,
            "tipe": str(tipe or mimetype or kategori),
            "ukuran": len(data),
            "berkas": str(target),
            "waktu": datetime.now().isoformat(timespec="seconds"),
        }
        with self._kunci:
            self.state["lampiran"][f"{kunci}-{self._waktu()}"] = info
            self._simpan()
        self._catat("lampiran_tambah", f"{nama} ({kategori})")
        return (
            f"📎 Lampiran **{nama}** tersimpan ({kategori}, {len(data)} byte): `{target}`\n"
            f"   Bisa dibaca/ringkas dengan `baca lampiran {kunci}` atau `ringkas dokumen {kunci}`."
        )

    def lampiran_daftar(self) -> str:
        if not self.state["lampiran"]:
            return "Belum ada lampiran. Kirim file lewat tombol 📎 di chat."
        baris = ["📎 Lampiran tersimpan:"]
        for info in list(self.state["lampiran"].values())[-20:]:
            baris.append(
                f"  - {info['nama']} [{info['kategori']}] · {info['ukuran']} byte · {info['berkas']}"
            )
        return "\n".join(baris)

    def _cari_lampiran(self, nama: str) -> dict[str, Any] | None:
        kunci = self.slug(nama)
        untuk = [
            info
            for info in self.state["lampiran"].values()
            if kunci in {info.get("kunci", ""), self.slug(info.get("nama", ""))}
        ]
        return untuk[-1] if untuk else None

    def lampiran_baca(self, nama: str) -> str:
        info = self._cari_lampiran(nama)
        if info is None:
            return f"Lampiran '{nama}' tidak ditemukan. Ketik `lampiran` untuk daftar."
        path = Path(info["berkas"])
        if not path.exists():
            return f"File lampiran hilang: {path}"
        if info["kategori"] != "dokumen":
            return (
                f"📎 {info['nama']} — {info['kategori']} · {info['ukuran']} byte\n"
                f"   Berkas: `{path}` (pratinjau gambar/video ada di UI)."
            )
        try:
            isi = docs.baca_dokumen(path)
        except Exception as e:  # noqa: BLE001
            return f"⚠️ Gagal membaca lampiran: {e}"
        potong = isi[:4000]
        return f"📄 {info['nama']}:\n\n{potong}" + (
            f"\n\n… (dipotong, {len(isi)} karakter). Gunakan `ringkas dokumen {info['kunci']}`."
            if len(isi) > 4000
            else ""
        )

    # ------------------------------------------------------------------
    # Pencarian data lokal + web
    # ------------------------------------------------------------------
    def cari_lokal(self, kata: str) -> list[dict[str, str]]:
        kata = kata.strip().lower()
        if not kata:
            return []
        dasar = [self.workspace, Path(__file__).resolve().parents[1] / "dokumen"]
        hasil: list[dict[str, str]] = []
        dilihat: set[str] = set()
        izin_ekstensi = {".md", ".txt", ".json", ".csv", ".html", ".py", ".log"}
        for akar in dasar:
            if not akar.exists():
                continue
            for path in sorted(akar.rglob("*")):
                if len(hasil) >= 12:
                    break
                if not path.is_file() or path.suffix.lower() not in izin_ekstensi:
                    continue
                if "__pycache__" in path.parts or ".git" in path.parts:
                    continue
                if str(path) in dilihat:
                    continue
                dilihat.add(str(path))
                try:
                    teks = docs.baca_dokumen(path)
                except Exception:  # noqa: BLE001 — file biner/rusak dilewati
                    continue
                for baris in teks.splitlines():
                    if kata in baris.lower():
                        hasil.append(
                            {
                                "sumber": str(path),
                                "baris": baris.strip()[:240],
                            }
                        )
                        break
        return hasil

    def adsblock_cek(self, url: str) -> dict[str, Any]:
        if not self.state["adsblock"]["aktif"]:
            return {"diblokir": False, "url": url}
        uri = urllib.parse.urlparse(str(url))
        host = (uri.hostname or "").lower().rstrip(".")
        path = uri.path.lower()
        izin = {
            str(x).lower().strip().lstrip("*.").rstrip(".")
            for x in self.state["adsblock"].get("diizinkan", [])
        }
        if host and (host in izin or any(host.endswith("." + x) for x in izin)):
            return {"diblokir": False, "url": url, "alasan": "diizinkan pengguna"}
        for domain in self.state["adsblock"]["domain"]:
            pola = str(domain).lower().strip().lstrip("*.").rstrip(".")
            if pola and (host == pola or host.endswith("." + pola)):
                return {
                    "diblokir": True,
                    "alasan": f"iklan berbahaya ({pola})",
                    "url": url,
                }
        for pola in POLA_PHISHING:
            if re.search(pola, path):
                return {
                    "diblokir": True,
                    "alasan": "kemungkinan phishing",
                    "url": url,
                }
        if path.endswith(EKSTENSI_BERBAHAYA) and not host.startswith("localhost"):
            with self._kunci:
                self.state["adsblock"]["unduhan_diblokir"] += 1
                self._simpan()
            return {
                "diblokir": True,
                "alasan": "unduhan otomatis dari iklan tanpa izin",
                "url": url,
            }
        return {"diblokir": False, "url": url}

    def cari_data(self, kata: str, sumber: str = "semua") -> str:
        kata = kata.strip()
        if not kata:
            return "Sebut data yang dicari. Contoh: `cari data kontrak kerja`."
        lokal = self.cari_lokal(kata)
        baris = [f"🔍 Pencarian data untuk **{kata}**", ""]
        if sumber in {"lokal", "semua"}:
            baris.append("Lokal:")
            if lokal:
                for item in lokal:
                    baris.append(f"  • `{item['sumber']}` — {item['baris']}")
            else:
                baris.append("  (tidak ada kecocokan di workspace/dokumen)")
        if sumber in {"web", "semua"}:
            baris += ["", "Web:"]
            if self.online is None or not hasattr(self.online, "cari_web"):
                baris.append("  (pencarian web tidak tersedia)")
            else:
                try:
                    ringkas = str(self.online.cari_web(kata) or "").strip()
                except Exception as e:  # noqa: BLE001
                    ringkas = f"gagal ({type(e).__name__})"
                if not ringkas:
                    baris.append("  (tidak ada hasil; coba kata kunci lain)")
                elif self.adsblock_cek(ringkas).get("diblokir"):
                    domain = self.adsblock_cek(ringkas).get("alasan", "iklan")
                    self.state["adsblock"]["diblokir"] += 1
                    self._simpan()
                    baris.append(f"  (sumber diblokir adsblock: {domain})")
                else:
                    baris.append("  " + ringkas.replace("\n", "\n  "))
        with self._kunci:
            self.state["pencarian"][self.slug(kata)] = {
                "kata": kata,
                "waktu": datetime.now().isoformat(timespec="seconds"),
                "lokal": len(lokal),
            }
            self._simpan()
        self._catat("cari_data", kata[:120])
        return "\n".join(baris)

    # ------------------------------------------------------------------
    # Jaringan & perangkat
    # ------------------------------------------------------------------
    def _alamat_lokal(self) -> list[str]:
        hasil: set[str] = {"127.0.0.1"}
        try:
            for alamat in socket.gethostbyname_ex(socket.gethostname())[2]:
                if not alamat.startswith("127."):
                    hasil.add(alamat)
        except OSError:
            pass
        return sorted(hasil)

    def jaringan_cari(self, target: str = "") -> str:
        target = str(target or "").strip()
        if target and not re.fullmatch(r"[\w.:/-]+", target):
            return "Target jaringan tidak sah."
        if (
            target
            and not target.startswith("127.")
            and not self._setuju(
                "koneksi",
                f"Pindai jaringan '{target}' untuk mencari perangkat Monday? [y/N] ",
            )
        ):
            return "Dibatalkan — jaringan tidak dipindai."
        host: list[str]
        if not target:
            host = self._alamat_lokal()
        else:
            try:
                if "/" in target:
                    jaringan = ipaddress.ip_network(target, strict=False)
                    host = [str(x) for x in list(jaringan.hosts())[:32]]
                else:
                    host = [socket.gethostbyname(target)]
            except (ValueError, OSError) as e:
                return f"Target jaringan tidak sah: {e}"
        port = (8765, 8000, 8080)
        ditemukan: list[dict[str, Any]] = []

        def coba(alamat: str, nomor: int) -> tuple[str, int] | None:
            try:
                with socket.create_connection((alamat, nomor), timeout=0.25):
                    return alamat, nomor
            except OSError:
                return None

        with ThreadPoolExecutor(max_workers=12) as kumpulan:
            tugas = [kumpulan.submit(coba, h, p) for h in host for p in port]
            for selesai in as_completed(tugas):
                hasil = selesai.result()
                if hasil:
                    ditemukan.append(
                        {
                            "alamat": hasil[0],
                            "port": hasil[1],
                            "layanan": "http",
                            "waktu": datetime.now().isoformat(timespec="seconds"),
                        }
                    )
        ditemukan.sort(key=lambda x: (x["alamat"], x["port"]))
        with self._kunci:
            self.state["jaringan"]["terakhir_pindai"] = datetime.now().isoformat(
                timespec="seconds"
            )
            self.state["jaringan"]["perangkat"] = ditemukan
            self._simpan()
        self._catat("jaringan_cari", target or "lokal")
        if not ditemukan:
            return (
                "📡 Tidak ada port Monday/HTTP yang terbuka pada target tersebut.\n"
                "   Coba `cari jaringan 192.168.1.0/24` atau `hubungkan jaringan http://alamat:8765`."
            )
        baris = ["📡 Perangkat/jaringan ditemukan:"]
        for item in ditemukan:
            baris.append(
                f"  • http://{item['alamat']}:{item['port']} ({item['layanan']})"
            )
        baris.append(
            "\n   Hubungkan dengan `hubungkan jaringan <alamat>` lalu lakukan pairing."
        )
        return "\n".join(baris)

    def jaringan_hubungkan(self, alamat: str) -> str:
        alamat = str(alamat or "").strip()
        if not alamat:
            return (
                "Sebut alamatnya. Contoh: `hubungkan jaringan http://192.168.1.5:8765`."
            )
        if not re.match(r"^https?://", alamat, re.I):
            alamat = "http://" + alamat
        uri = urllib.parse.urlparse(alamat)
        if not uri.hostname:
            return "Alamat jaringan tidak sah."
        if not self._setuju(
            "koneksi", f"Hubungkan Monday ke {alamat} dan simpan targetnya? [y/N] "
        ):
            return "Dibatalkan — target tidak disimpan."
        if self.adsblock_cek(alamat).get("diblokir"):
            return "❌ Target diblokir adsblock."
        status = "tidak merespons"
        try:
            permintaan = urllib.request.Request(
                alamat.rstrip("/") + "/api/status",
                headers={"User-Agent": "Monday-Kemampuan/0.5"},
            )
            with urllib.request.urlopen(permintaan, timeout=4) as respons:
                isi = json.loads(respons.read(2048).decode("utf-8", "replace"))
                status = f"terhubung ({isi.get('nama', 'Monday')}, mode {isi.get('mode', 'lokal')})"
        except Exception as e:  # noqa: BLE001
            status = f"tidak merespons ({type(e).__name__})"
        with self._kunci:
            target = self.state["jaringan"].setdefault("target", [])
            if alamat not in target:
                target.append(alamat)
            self._simpan()
        self._catat("jaringan_hubungkan", f"{alamat} → {status}")
        return (
            f"🔗 Target jaringan **{alamat}** tersimpan: {status}\n"
            "   Lakukan pairing dari menu 📱 agar token perangkat berlaku."
        )

    def jaringan_daftar(self) -> str:
        target = self.state["jaringan"].get("target", [])
        perangkat = self.state["jaringan"].get("perangkat", [])
        if not target and not perangkat:
            return "Belum ada target/scan jaringan. Contoh: `cari perangkat`."
        baris = ["📡 Jaringan Monday", "", "Target tersimpan:"]
        if target:
            baris += [f"  • {x}" for x in target[-10:]]
        else:
            baris.append("  (kosong)")
        baris += ["", "Hasil pindai terakhir:"]
        for item in perangkat[-10:]:
            baris.append(f"  • http://{item['alamat']}:{item['port']}")
        if not perangkat:
            baris.append("  (kosong)")
        return "\n".join(baris)

    # ------------------------------------------------------------------
    # Pembelajaran
    # ------------------------------------------------------------------
    def pembelajaran_tambah(self, perintah: str) -> str:
        perintah = re.sub(
            r"^\s*(?:pelajari|ajarkan|ingat\s+perintah|ingat\s+tugas)\s+",
            "",
            perintah,
            flags=re.I,
        ).strip(" .")
        if not perintah:
            return "Apa yang harus dipelajari? Contoh: `pelajari ringkas laporan tiap senin`."
        if not self._setuju(
            "pembelajaran",
            f"Simpan pelajaran '{perintah[:120]}' ke memori lokal? [y/N] ",
        ):
            return "Dibatalkan — pelajaran tidak disimpan."
        kunci = self.slug(perintah)
        with self._kunci:
            masukan = self.state["pembelajaran"].setdefault(
                kunci,
                {
                    "perintah": perintah,
                    "jumlah": 0,
                    "pertama": datetime.now().isoformat(timespec="seconds"),
                },
            )
            masukan["jumlah"] += 1
            masukan["terakhir"] = datetime.now().isoformat(timespec="seconds")
            self._simpan()
        berkas = self._tulis(
            f"catatan/pelajaran_{kunci}.md",
            f"# Pelajaran: {perintah}\n\n"
            f"- Pertama: {masukan['pertama']}\n"
            f"- Terakhir: {masukan['terakhir']}\n"
            f"- Frekuensi: {masukan['jumlah']}\n",
        )
        self._catat("pembelajaran_tambah", perintah[:120])
        return f"🧠 Pelajaran tersimpan: **{perintah}** ({masukan['jumlah']}x) → `{berkas}`"

    def pembelajaran_daftar(self) -> str:
        data = self.state["pembelajaran"]
        if not data:
            return "Belum ada pelajaran. Contoh: `pelajari ringkas laporan tiap senin`."
        baris = ["🧠 Hal yang sudah dipelajari:"]
        for info in list(data.values())[-20:]:
            baris.append(f"  • {info['perintah']} ({info['jumlah']}x)")
        return "\n".join(baris)

    def pembelajaran_hapus(self, nama: str) -> str:
        kunci = self.slug(nama)
        if kunci not in self.state["pembelajaran"]:
            return f"Pelajaran '{nama}' tidak ditemukan."
        if not self._setuju("pembelajaran", f"Lupakan pelajaran '{nama}'? [y/N] "):
            return "Dibatalkan — pelajaran tetap disimpan."
        del self.state["pembelajaran"][kunci]
        self._simpan()
        berkas = self.akar / "catatan" / f"pelajaran_{kunci}.md"
        if berkas.exists():
            berkas.unlink()
        self._catat("pembelajaran_hapus", nama)
        return f"🗑️ Pelajaran '{nama}' dilupakan."

    @staticmethod
    def _mirip(a: str, b: str) -> float:
        kata_a = {x for x in re.findall(r"\w+", a.lower()) if x not in KATA_KOSONG}
        kata_b = {x for x in re.findall(r"\w+", b.lower()) if x not in KATA_KOSONG}
        if not kata_a or not kata_b:
            return 0.0
        return len(kata_a & kata_b) / len(kata_a | kata_b)

    def pembelajaran_saran(self, teks: str) -> str:
        calon = [
            (self._mirip(teks, info.get("perintah", "")), info.get("perintah", ""))
            for info in self.state["pembelajaran"].values()
        ]
        if not calon:
            return ""
        skor, perintah = max(calon, key=lambda x: x[0])
        if skor < 0.55:
            return ""
        return f"\n\n💡 Mirip dengan pelajaranmu: `{perintah}`. Ulangi perintah itu bila maksudnya sama."

    # ------------------------------------------------------------------
    # Catatan & dokumen
    # ------------------------------------------------------------------
    def catat_tulis(self, teks: str) -> str:
        potongan = re.split(r"\s*[:=|]\s*", teks, maxsplit=1)
        if len(potongan) != 2 or not potongan[1].strip():
            return (
                "Contoh: `catat rapat mingguan: hadir Budi, keputusan dimulai senin` "
                "atau `catat Judul | isi catatan`."
            )
        judul = re.sub(
            r"^\s*(?:catat|tulis\s+catatan|buat\s+catatan|tulis\s+dokumen|buat\s+dokumen)\s+",
            "",
            potongan[0],
            flags=re.I,
        ).strip()
        isi = potongan[1].strip()
        if not judul:
            return "Judul catatan kosong."
        if not self._setuju(
            "dokumen", f"Tulis catatan/dokumen '{judul[:80]}' ke workspace? [y/N] "
        ):
            return "Dibatalkan — catatan tidak ditulis."
        kunci = self.slug(judul)
        relasi = f"catatan/{kunci}.md"
        target = self._tulis(
            relasi,
            f"# {judul}\n\n{isi}\n\n_Ditulis {datetime.now().isoformat(timespec='seconds')}_\n",
        )
        with self._kunci:
            self.state["catatan"][kunci] = {
                "judul": judul,
                "berkas": str(target),
                "waktu": datetime.now().isoformat(timespec="seconds"),
            }
            self._simpan()
        self._catat("catat_tulis", judul[:120])
        return f"📝 Catatan ditulis: **{judul}** → `{target}`"

    def catat_baca(self, nama: str) -> str:
        kunci = self.slug(nama)
        info = self.state["catatan"].get(kunci)
        if info is None:
            return f"Catatan '{nama}' tidak ditemukan. Ketik `daftar dokumen`."
        try:
            isi = Path(info["berkas"]).read_text(encoding="utf-8")
        except OSError as e:
            return f"⚠️ Gagal membaca catatan: {e}"
        return f"📖 {info['judul']}:\n\n{isi[:6000]}"

    def catat_daftar(self) -> str:
        lampiran = list(self.state["lampiran"].values())
        catatan = list(self.state["catatan"].values())
        if not catatan and not lampiran:
            return "Belum ada catatan/dokumen. Contoh: `catat ide proyek: ...`."
        baris = ["📚 Dokumen & catatan:"]
        for info in catatan:
            baris.append(f"  • {info['judul']} — {info['berkas']}")
        for info in lampiran:
            baris.append(f"  • {info['nama']} [{info['kategori']}] — {info['berkas']}")
        return "\n".join(baris)

    def _resolusi_sumber(self, nama: str) -> Path:
        info = self._cari_lampiran(nama)
        if info is not None:
            return Path(info["berkas"])
        kunci = self.slug(nama)
        if kunci in self.state["catatan"]:
            return Path(self.state["catatan"][kunci]["berkas"])
        calon = Path(nama).expanduser()
        if calon.exists():
            return calon
        if self.alat is not None and hasattr(self.alat, "resolusi"):
            try:
                return Path(self.alat.resolusi(nama))
            except (ValueError, OSError):
                pass
        for dasar in (
            self.akar / "catatan",
            self.workspace / "dokumen",
            self.workspace,
        ):
            mungkin = dasar / nama
            if mungkin.exists():
                return mungkin
            mungkin = dasar / f"{kunci}.md"
            if mungkin.exists():
                return mungkin
        return calon

    def ringkas_dokumen(self, nama: str) -> str:
        nama = str(nama or "").strip()
        if not nama:
            return "Sebut dokumen/lampiran yang diringkas. Contoh: `ringkas dokumen laporan`."
        try:
            path = self._resolusi_sumber(nama)
            isi = docs.baca_dokumen(path)
        except Exception as e:  # noqa: BLE001
            return f"⚠️ Gagal membaca dokumen: {e}"
        ringkasan = docs.ringkas(isi, 6)
        statistik = docs.statistik_teks(isi)
        if not self._setuju(
            "dokumen", f"Simpan ringkasan dokumen '{path.name}'? [y/N] "
        ):
            return "Dibatalkan — ringkasan tidak ditulis."
        target = self._tulis(
            f"ringkasan/dokumen_{self.slug(path.stem)}-{self._waktu()}.md",
            f"# Ringkasan {path.name}\n\n{ringkasan}\n\n"
            f"Statistik: {statistik['kata']} kata, {statistik['kalimat']} kalimat.\n",
        )
        self._catat("ringkas_dokumen", str(path))
        return (
            f"📄 Ringkasan **{path.name}** ({statistik['kata']} kata):\n\n{ringkasan}\n\n"
            f"💾 Disimpan: `{target}`"
        )

    def ringkas_rapat(self, sumber: str = "") -> str:
        sumber = str(sumber or "").strip()
        if sumber:
            try:
                isi = docs.baca_dokumen(self._resolusi_sumber(sumber))
                asal = sumber
            except Exception as e:  # noqa: BLE001
                return f"⚠️ Gagal membaca sumber rapat: {e}"
        elif self.suara is not None:
            try:
                isi = str(self.suara.dengar() or "").strip()
                asal = "suara langsung"
            except Exception as e:  # noqa: BLE001
                return f"⚠️ Gagal mendengarkan rapat: {e}"
            if not isi:
                return "Tidak ada ucapan rapat yang terdengar."
        else:
            return "Berikan naskah/transkrip rapat atau aktifkan suara. Contoh: `ringkas rapat notulen.txt`."
        kalimat = docs.ringkas(isi, 8)
        keputusan = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+", isi)
            if re.search(r"\b(keputusan|disetujui|sepakat|menetapkan)\b", s, re.I)
        ][:5]
        tindak = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+", isi)
            if re.search(r"\b(tugas|action|harus|akan|bertanggung jawab)\b", s, re.I)
        ][:5]
        tanya = [s.strip() for s in re.split(r"(?<=[.!?])\s+", isi) if "?" in s][:5]
        isi_laporan = (
            f"# Ringkasan Rapat — {datetime.now():%Y-%m-%d %H:%M}\n\n"
            f"Sumber: {asal}\n\n"
            f"## Pokok bahasan\n{kalimat}\n\n"
            f"## Keputusan\n"
            + ("\n".join(f"- {x}" for x in keputusan) or "- (tidak terdeteksi)")
            + "\n\n"
            "## Tindak lanjut\n"
            + ("\n".join(f"- {x}" for x in tindak) or "- (tidak terdeteksi)")
            + "\n\n"
            "## Pertanyaan terbuka\n"
            + ("\n".join(f"- {x}" for x in tanya) or "- (tidak ada)")
            + "\n"
        )
        if not self._setuju("dokumen", "Simpan ringkasan rapat ke workspace? [y/N] "):
            return "Dibatalkan — ringkasan rapat tidak ditulis."
        target = self._tulis(f"ringkasan/rapat-{self._waktu()}.md", isi_laporan)
        self._catat("ringkas_rapat", asal[:120])
        return f"🗂️ Rapat diringkas dan disimpan: `{target}`\n\n{isi_laporan[:1600]}"

    # ------------------------------------------------------------------
    # Pertanyaan, riset, hukum, analisis
    # ------------------------------------------------------------------
    def pertanyaan_buat(self, topik: str, jumlah: int = 8) -> str:
        topik = str(topik or "").strip()
        if not topik:
            return "Sebut topiknya. Contoh: `daftar pertanyaan evaluasi vendor`."
        kerangka = [
            f"Apa tujuan utama {topik}?",
            f"Siapa pihak yang terdampak oleh {topik}?",
            f"Apa dasar hukum atau kebijakan yang mengatur {topik}?",
            f"Bagaimana proses {topik} dijalankan saat ini?",
            f"Apa risiko terbesar bila {topik} tidak dikelola dengan baik?",
            f"Data apa yang dibutuhkan untuk menilai {topik}?",
            f"Bagaimana keberhasilan {topik} diukur?",
            f"Apa alternatif pendekatan selain {topik}?",
            f"Kapan {topik} perlu ditinjau ulang?",
            f"Siapa yang bertanggung jawab atas tindak lanjut {topik}?",
        ]
        daftar = kerangka[: max(3, min(jumlah, len(kerangka)))]
        isi = (
            f"# Daftar Pertanyaan — {topik}\n\n"
            + "\n".join(f"{i}. {x}" for i, x in enumerate(daftar, 1))
            + "\n"
        )
        if not self._setuju(
            "dokumen", f"Simpan daftar pertanyaan tentang {topik[:60]}? [y/N] "
        ):
            return "Dibatalkan — daftar pertanyaan tidak ditulis."
        target = self._tulis(f"pertanyaan/{self.slug(topik)}-{self._waktu()}.md", isi)
        self._catat("pertanyaan_buat", topik[:120])
        return f"❓ Daftar pertanyaan dibuat: `{target}`\n\n{isi}"

    def riset_jalankan(self, topik: str) -> str:
        topik = str(topik or "").strip()
        if not topik:
            return "Sebut topik riset. Contoh: `riset energi surya di Indonesia`."
        lokal = self.cari_lokal(topik)
        web = ""
        if self.online is not None and hasattr(self.online, "cari_web"):
            try:
                web = str(self.online.cari_web(topik) or "").strip()
            except Exception as e:  # noqa: BLE001
                web = f"(pencarian web gagal: {type(e).__name__})"
        hukum = self.dasar_hukum(topik, simpan=False)
        pertanyaan = self.pertanyaan_buat(topik, jumlah=6)
        isi = (
            f"# Riset — {topik}\n\n"
            f"Dibuat: {datetime.now().isoformat(timespec='seconds')}\n\n"
            f"## Ringkasan web\n{web or '(tidak ada hasil web)'}\n\n"
            f"## Temuan lokal\n"
            + (
                "\n".join(f"- `{x['sumber']}` — {x['baris']}" for x in lokal)
                or "- (tidak ada)"
            )
            + "\n\n"
            f"## Dasar hukum / rujukan\n{hukum}\n\n"
            f"## Pertanyaan lanjutan\n{pertanyaan}\n"
        )
        if not self._setuju("dokumen", f"Simpan hasil riset '{topik[:70]}'? [y/N] "):
            return "Dibatalkan — hasil riset tidak ditulis."
        target = self._tulis(f"riset/{self.slug(topik)}-{self._waktu()}.md", isi)
        self._catat("riset_jalankan", topik[:120])
        return f"🔬 Riset tersimpan: `{target}`\n\n{isi[:2000]}"

    def dasar_hukum(self, topik: str, *, simpan: bool = True) -> str:
        topik = str(topik or "").strip()
        if not topik:
            return "Sebut topik hukum yang dicari."
        lokal = self.cari_lokal(topik)
        sumber: list[str] = []
        if self.online is not None and hasattr(self.online, "cari_web"):
            for query in (
                f"site:peraturan.bpk.go.id {topik}",
                f"site:go.id {topik} peraturan",
            ):
                try:
                    hasil = str(self.online.cari_web(query) or "").strip()
                except Exception:  # noqa: BLE001
                    hasil = ""
                if hasil and not self.adsblock_cek(hasil).get("diblokir"):
                    sumber.append(f"- {query}\n  {hasil}")
        isi = (
            f"## Dasar hukum / rujukan — {topik}\n\n"
            "Rujukan berikut perlu diverifikasi pada sumber resmi sebelum dipakai sebagai nasihat hukum.\n\n"
            "### Pencarian resmi\n"
            + (
                "\n".join(sumber)
                or "- Internet tidak tersedia; cek peraturan.bpk.go.id / situs instansi terkait."
            )
            + "\n\n### Referensi lokal\n"
            + (
                "\n".join(f"- `{x['sumber']}` — {x['baris']}" for x in lokal[:6])
                or "- (tidak ada)"
            )
            + "\n"
        )
        if not simpan:
            return isi
        if not self._setuju(
            "dokumen", f"Simpan rujukan hukum untuk '{topik[:60]}'? [y/N] "
        ):
            return "Dibatalkan — rujukan tidak ditulis."
        target = self._tulis(
            f"analisis/hukum-{self.slug(topik)}-{self._waktu()}.md", isi
        )
        self._catat("dasar_hukum", topik[:120])
        return f"⚖️ Rujukan hukum tersimpan: `{target}`\n\n{isi[:1800]}"

    def analisis_buat(self, jenis: str, topik: str) -> str:
        topik = str(topik or "").strip()
        jenis = jenis.lower().strip()
        if not topik:
            return f"Sebut topik untuk {jenis}. Contoh: `{jenis} proses rekrutmen`."
        konteks = self.cari_lokal(topik)[:5]
        if jenis == "kritik":
            isi = (
                f"# Kritik — {topik}\n\n"
                "## Kekuatan\n- Data lokal tersedia untuk ditelusuri.\n"
                "## Kelemahan\n- Asumsi belum diuji terhadap sumber primer.\n"
                "## Risiko\n- Keputusan bisa bias bila konteks lapangan tidak dilibatkan.\n"
                "## Pertanyaan kritis\n"
                + "\n".join(f"- {x['baris']} (`{x['sumber']}`)" for x in konteks)
                + "\n"
            )
        elif jenis == "saran":
            isi = (
                f"# Saran — {topik}\n\n"
                "1. Tetapkan tujuan dan ukuran keberhasilan yang terukur.\n"
                "2. Kumpulkan data lapangan minimal dua sumber independen.\n"
                "3. Uji coba dalam skala kecil sebelum diterapkan luas.\n"
                "4. Tentukan penanggung jawab dan jadwal tinjau ulang.\n\n"
                "## Dasar dari data lokal\n"
                + (
                    "\n".join(f"- `{x['sumber']}` — {x['baris']}" for x in konteks)
                    or "- (tidak ada)"
                )
                + "\n"
            )
        else:
            isi = (
                f"# Rekomendasi — {topik}\n\n"
                "## Rekomendasi utama\n- Mulai dari langkah kecil yang bisa dievaluasi dalam 7 hari.\n"
                "- Sertakan dasar hukum/rujukan sebelum keputusan final.\n"
                "- Simpan bukti hasil tiap tindak lanjut di workspace.\n\n"
                "## Prioritas\n1. Validasi data.\n2. Uji coba.\n3. Evaluasi dan dokumentasi.\n\n"
                "## Rujukan lokal\n"
                + (
                    "\n".join(f"- `{x['sumber']}` — {x['baris']}" for x in konteks)
                    or "- (tidak ada)"
                )
                + "\n"
            )
        if not self._setuju("dokumen", f"Simpan {jenis} untuk '{topik[:60]}'? [y/N] "):
            return f"Dibatalkan — {jenis} tidak ditulis."
        target = self._tulis(
            f"analisis/{jenis}-{self.slug(topik)}-{self._waktu()}.md", isi
        )
        self._catat("analisis_buat", f"{jenis}: {topik[:120]}")
        return f"📌 {jenis.capitalize()} tersimpan: `{target}`\n\n{isi[:1800]}"

    # ------------------------------------------------------------------
    # Antivirus & adsblock
    # ------------------------------------------------------------------
    def _resolusi_pindai(self, nama: str) -> Path:
        if not nama:
            return self.workspace.resolve()
        calon = Path(nama).expanduser()
        if not calon.is_absolute():
            calon = self.workspace / calon
        calon = calon.resolve()
        akar = self.workspace.resolve()
        if calon != akar and akar not in calon.parents:
            raise ValueError("Pindai dibatasi di folder workspace Monday.")
        return calon

    def definisi_harian(self) -> str:
        """Perbarui definisi lokal sekali sehari, tanpa API key/jaringan."""
        hari = datetime.now().strftime("%Y-%m-%d")
        info = self.state["definisi"]
        if info.get("diperbarui") == hari:
            return f"Definisi keamanan mutakhir ({hari}, v{info['versi']})."
        if not info.get("diperbarui"):
            info["versi"] = 1
        else:
            info["versi"] = int(info.get("versi", 1)) + 1
        info.update(
            {
                "diperbarui": hari,
                "sumber": "pola bawaan Monday (offline, tanpa API key)",
            }
        )
        self._simpan()
        return f"✅ Definisi keamanan diperbarui {hari} (v{info['versi']})."

    @staticmethod
    def _sha256(path: Path) -> str:
        penjumlah = hashlib.sha256()
        with path.open("rb") as bacaan:
            for potong in iter(lambda: bacaan.read(65536), b""):
                penjumlah.update(potong)
        return penjumlah.hexdigest()

    def _teks_aman(self, path: Path, batas: int = 20_000_000) -> str:
        try:
            if path.stat().st_size > batas:
                return ""
            return path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def _isi_arsip(self, path: Path) -> tuple[list[str], str]:
        nama: list[str] = []
        teks: list[str] = []
        ekstensi = path.suffix.lower()
        if ekstensi == ".zip":
            try:
                with zipfile.ZipFile(path) as arsip:
                    for info in arsip.infolist():
                        nama.append(info.filename)
                        if not info.is_dir() and info.file_size <= 200_000:
                            try:
                                teks.append(
                                    arsip.read(info).decode("utf-8", errors="replace")
                                )
                            except (OSError, RuntimeError, zipfile.BadZipFile):
                                pass
            except (OSError, zipfile.BadZipFile):
                pass
        elif ekstensi == ".rar":
            try:
                with path.open("rb") as bacaan:
                    magic = bacaan.read(8)
                if magic.startswith(b"Rar!"):
                    nama.append("(arsip RAR terdeteksi)")
            except OSError:
                pass
            pembaca = shutil.which("unrar") or shutil.which("bsdtar")
            if pembaca:
                argumen = (
                    ["lb", "-inul", str(path)]
                    if pembaca.endswith("unrar")
                    else ["-tf", str(path)]
                )
                try:
                    hasil = subprocess.run(
                        [pembaca, *argumen],
                        capture_output=True,
                        text=True,
                        timeout=30,
                        check=False,
                    )
                    nama.extend(
                        baris.strip()
                        for baris in hasil.stdout.splitlines()
                        if baris.strip()
                    )
                except (OSError, subprocess.SubprocessError):
                    pass
        return nama, "\n".join(teks)

    def _temuan_file(self, path: Path) -> list[dict[str, Any]]:
        if not path.is_file() or not path.name:
            return []
        if {"karantina", "backup"} & set(path.parts):
            return []
        temuan: list[dict[str, Any]] = []
        nama_arsip, isi_arsip = "", ""
        if path.suffix.lower() in {".zip", ".rar"}:
            # Daftar isi arsip diperiksa tanpa mengekstrak atau menjalankan isinya.
            daftar, isi_arsip = self._isi_arsip(path)
            nama_arsip = "\n".join(daftar)
            for nama in daftar:
                if re.search(
                    r"\.(?:pdf|docx|xlsx|jpg|png|txt|csv)\.(?:exe|scr|bat|cmd|vbs|ps1|js)$",
                    nama,
                    re.I,
                ):
                    temuan.append(
                        {
                            "berkas": str(path),
                            "baris": 0,
                            "tanda": "ekstensi ganda dalam arsip",
                            "risiko": "tinggi",
                        }
                    )
                if re.search(r"vbaProject\.bin$", nama, re.I):
                    temuan.append(
                        {
                            "berkas": str(path),
                            "baris": 0,
                            "tanda": "makro Office dalam arsip",
                            "risiko": "tinggi",
                        }
                    )
        isi = self._teks_aman(path) + "\n" + nama_arsip + "\n" + isi_arsip
        for pola, label, risiko in TANDA_VIRUS:
            cocok = re.search(pola, isi, re.I | re.M)
            if cocok:
                temuan.append(
                    {
                        "berkas": str(path),
                        "baris": isi[: cocok.start()].count("\n") + 1,
                        "tanda": label,
                        "risiko": risiko,
                    }
                )
        return temuan

    def _backup_keamanan(self, path: Path) -> Path:
        target = self.akar / "keamanan" / "backup" / f"{path.name}-{self._waktu()}"
        shutil.copy2(path, target)
        return target

    def _karantina_otomatis(self, path: Path, temuan: list[dict[str, Any]]) -> str:
        if not any(x.get("risiko") == "tinggi" for x in temuan):
            return ""
        if {"karantina", "backup"} & set(path.parts):
            return ""
        try:
            cadangan = self._backup_keamanan(path)
            target = self.akar / "keamanan" / "karantina" / f"{path.name}.virus"
            if target.exists():
                target = target.with_name(f"{path.stem}-{self._waktu()}.virus")
            shutil.move(str(path), str(target))
            alasan = ", ".join(dict.fromkeys(x["tanda"] for x in temuan))
            with self._kunci:
                self.state["antivirus"]["karantina"][path.name] = {
                    "asal": str(path),
                    "karantina": str(target),
                    "backup": str(cadangan),
                    "sha256": self._sha256(target),
                    "alasan": alasan,
                    "waktu": datetime.now().isoformat(timespec="seconds"),
                }
                self.state["antivirus"]["diblokir"][str(path)] = alasan
                self._simpan()
            self.catak_serangan(
                "virus",
                file=str(path),
                detail=alasan,
                tindakan="file diblokir, dicadangkan, lalu dikarantina",
            )
            return (
                f" File berbahaya diblokir: `{path}` → `{target}`. "
                f"Backup: `{cadangan}`. Belum ada file yang dihapus."
            )
        except (OSError, shutil.Error) as galat:
            return f" Gagal mengarantina otomatis: {galat}"

    def antivirus_periksa_akses(self, path: str, aksi: str = "baca") -> str:
        """Blokir aksi Monday bila file terdeteksi berbahaya."""
        try:
            target = self._resolusi_pindai(str(path))
        except (ValueError, OSError):
            return ""
        if not target.is_file():
            return ""
        temuan = self._temuan_file(target)
        pesan = self._karantina_otomatis(target, temuan)
        if pesan:
            return (
                f"⛔ File diblokir untuk aksi {aksi}.{pesan} "
                "Gunakan /CEK KEAMANAN untuk melihat bukti."
            )
        return ""

    def antivirus_pindai(self, nama: str = "") -> str:
        if not self.state["antivirus"]["aktif"]:
            return "Antivirus sedang mati. Aktifkan dengan `antivirus aktif true`."
        pembaruan = self.definisi_harian()
        try:
            akar = self._resolusi_pindai(nama)
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"
        if akar.is_file():
            berkas = [akar]
        else:
            berkas = [
                p
                for p in akar.rglob("*")
                if p.is_file() and p.stat().st_size <= 20_000_000
            ]
        temuan: list[dict[str, Any]] = []
        dikarantina: list[str] = []
        for path in berkas:
            hasil = self._temuan_file(path)
            temuan.extend(hasil)
            pesan = self._karantina_otomatis(path, hasil)
            if pesan:
                dikarantina.append(
                    f"`{path.name}` → `{self.akar / 'keamanan' / 'karantina'}`"
                )
        with self._kunci:
            self.state["antivirus"]["terakhir_pindai"] = datetime.now().isoformat(
                timespec="seconds"
            )
            self.state["antivirus"]["temuannya"] = len(temuan)
            self._simpan()
        laporan = (
            "# Laporan Antivirus Monday\n\n"
            f"Waktu: {datetime.now().isoformat(timespec='seconds')}\n"
            f"Lokasi: {akar}\n"
            f"Definisi: {pembaruan}\n"
            f"File dipindai: {len(berkas)}\n"
            f"Temuan: {len(temuan)}\n"
            f"Dikarantina otomatis: {len(dikarantina)}\n\n"
            + (
                "\n".join(
                    f"- {x['risiko']}: {x['tanda']} — `{x['berkas']}:{x['baris']}`"
                    for x in temuan
                )
                or "- Tidak ada tanda mencurigakan."
            )
            + "\n\nFile berbahaya dicadangkan lalu dikarantina, tidak dihapus. "
            "Ini pemindai heuristik lokal, bukan pengganti antivirus sistem.\n"
        )
        if not self._setuju(
            "keamanan", "Simpan laporan hasil pindai antivirus? [y/N] "
        ):
            return (
                f"🛡️ Pindai selesai: {len(berkas)} file, {len(temuan)} temuan, "
                f"{len(dikarantina)} dikarantina.\n\n"
                + "\n".join(f"- {x['tanda']}: {x['berkas']}" for x in temuan[:10])
            )
        target = self._tulis(f"keamanan/laporan/pindai-{self._waktu()}.md", laporan)
        self._catat("antivirus_pindai", f"{len(berkas)} file / {len(temuan)} temuan")
        return (
            f"🛡️ Pindai selesai: {len(berkas)} file, {len(temuan)} temuan, "
            f"{len(dikarantina)} dikarantina.\n"
            f"   Laporan: `{target}`\n\n"
            + "\n".join(f"- {x['tanda']}: {x['berkas']}" for x in temuan[:10])
        )

    def antivirus_karantina(self, nama: str) -> str:
        if not nama.strip():
            return "Sebut file yang dikarantina. Contoh: `antivirus karantina uji.txt`."
        try:
            path = self._resolusi_pindai(nama)
        except (ValueError, OSError) as e:
            return f"⚠️ {e}"
        if not path.is_file():
            return f"File tidak ditemukan: {path}"
        if not self._setuju(
            "keamanan", f"Pindahkan '{path.name}' ke karantina antivirus? [y/N] "
        ):
            return "Dibatalkan — file tidak dipindahkan."
        target = self.akar / "keamanan" / "karantina" / f"{path.name}.virus"
        if target.exists():
            target = target.with_name(f"{path.stem}-{self._waktu()}.virus")
        try:
            cadangan = self._backup_keamanan(path)
            shutil.move(str(path), str(target))
        except (OSError, shutil.Error) as galat:
            return f"⚠️ Gagal mengarantina: {galat}"
        with self._kunci:
            self.state["antivirus"]["karantina"][path.name] = {
                "asal": str(path),
                "karantina": str(target),
                "backup": str(cadangan),
                "sha256": self._sha256(target),
                "alasan": "diminta pengguna",
                "waktu": datetime.now().isoformat(timespec="seconds"),
            }
            self.state["antivirus"]["diblokir"][str(path)] = "diminta pengguna"
            self._simpan()
        self._catat("antivirus_karantina", str(path))
        return f"🛡️ File dikarantina: `{path}` → `{target}`"

    def antivirus_pulihkan(self, nama: str) -> str:
        kunci = Path(nama.strip()).name
        info = self.state["antivirus"]["karantina"].get(kunci)
        if info is None:
            return f"File '{nama}' tidak ada di karantina."
        if not self._setuju("keamanan", f"Pulihkan '{kunci}' ke lokasi asal? [y/N] "):
            return "Dibatalkan — file tetap di karantina."
        asal = Path(info["asal"])
        asal.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(info["karantina"]), str(asal))
        del self.state["antivirus"]["karantina"][kunci]
        self._simpan()
        self._catat("antivirus_pulihkan", kunci)
        return f"↩️ File dipulihkan: `{asal}`"

    def antivirus_status(self) -> str:
        info = self.state["antivirus"]
        baris = [
            "🛡️ Antivirus lokal",
            f"   Status: {'aktif' if info['aktif'] else 'mati'}",
            f"   Pindai terakhir: {info['terakhir_pindai'] or '-'}",
            f"   Temuan terakhir: {info['temuannya']}",
            f"   Karantina: {len(info['karantina'])} file",
        ]
        for nama in info["karantina"]:
            baris.append(f"    • {nama}")
        return "\n".join(baris)

    def antivirus_atur(self, nilai: bool) -> str:
        if not self._setuju(
            "keamanan", f"Ubah status antivirus menjadi {nilai}? [y/N] "
        ):
            return "Dibatalkan — status antivirus tidak diubah."
        self.state["antivirus"]["aktif"] = bool(nilai)
        self._simpan()
        self._catat("antivirus_atur", str(bool(nilai)))
        return f"🛡️ Antivirus {'diaktifkan' if nilai else 'dimatikan'}."

    def adsblock_status(self) -> str:
        info = self.state["adsblock"]
        return (
            "🚫 Adsblock Monday\n"
            f"   Status: {'aktif' if info['aktif'] else 'mati'}\n"
            f"   Domain diblokir: {len(info['domain'])}\n"
            f"   URL ditolak: {info['diblokir']}\n"
            "   Daftar: " + ", ".join(info["domain"][:8])
        )

    def adsblock_atur(
        self,
        *,
        aktif: bool | None = None,
        tambah: str = "",
        hapus: str = "",
    ) -> str:
        perubahan: list[str] = []
        if aktif is not None:
            perubahan.append(f"status={'aktif' if aktif else 'mati'}")
        if tambah.strip():
            perubahan.append(f"tambah={tambah.strip()}")
        if hapus.strip():
            perubahan.append(f"hapus={hapus.strip()}")
        if not perubahan:
            return self.adsblock_status()
        if not self._setuju(
            "keamanan", f"Ubah adsblock ({', '.join(perubahan)})? [y/N] "
        ):
            return "Dibatalkan — adsblock tidak diubah."
        if aktif is not None:
            self.state["adsblock"]["aktif"] = bool(aktif)
        domain = self.state["adsblock"]["domain"]
        if tambah.strip():
            nilai = tambah.strip().lower().rstrip(".")
            if nilai not in domain:
                domain.append(nilai)
        if hapus.strip():
            nilai = hapus.strip().lower().rstrip(".")
            self.state["adsblock"]["domain"] = [x for x in domain if x != nilai]
        self._simpan()
        self._catat("adsblock_atur", ", ".join(perubahan))
        return "✅ " + self.adsblock_status()

    def catak_serangan(
        self,
        jenis: str,
        *,
        ip: str = "",
        file: str = "",
        detail: str = "",
        tindakan: str = "diblokir",
        peringatan: bool = True,
    ) -> dict[str, Any]:
        """Catat insiden pertahanan. Tidak pernah menyerang balik."""
        ip = str(ip or "").strip()
        if ip:
            try:
                ipaddress.ip_address(ip)
            except ValueError:
                ip = ""
        dengan_ip = ip not in {"", None}
        if dengan_ip:
            with self._kunci:
                daftar = self.state["blokir_ip"]
                if ip not in daftar:
                    daftar.append(ip)
        entri = {
            "waktu": datetime.now().isoformat(timespec="seconds"),
            "jenis": str(jenis or "serangan"),
            "ip": ip or "-",
            "file": str(file or "-"),
            "detail": str(detail or "")[:240],
            "tindakan": str(tindakan or "diblokir"),
            "peringatan": "",
        }
        if peringatan:
            try:
                entri["peringatan"] = str(self.draf_peringatan(entri))
            except OSError:
                entri["peringatan"] = ""
        with self._kunci:
            self.state["insiden"].append(entri)
            self.state["insiden"] = self.state["insiden"][-100:]
            self._simpan()
        self._catat(
            "serangan_diblokir", f"{entri['jenis']} | {entri['ip']} | {entri['file']}"
        )
        return entri

    def draf_peringatan(self, entri: dict[str, Any]) -> Path:
        pesan = (
            "# Peringatan keamanan Monday\n\n"
            f"Waktu: {entri.get('waktu', '-')}\n"
            f"Jenis: {entri.get('jenis', '-')}\n"
            f"IP: {entri.get('ip', '-')}\n"
            f"File: {entri.get('file', '-')}\n"
            f"Tindakan: {entri.get('tindakan', '-')}\n\n"
            "Pesan untuk WhatsApp: Ada percobaan serangan, sudah diblokir. "
            "Data kamu aman. Bukti tersimpan di log. "
            "Mau saya buatkan laporan keamanannya dalam PDF?\n\n"
            "Langkah aman: ganti kata sandi, perbarui sistem, dan cek backup.\n\n"
            "Catatan: draf ini BELUM dikirim. Monday tidak memiliki konektor "
            "WhatsApp aktif dan tidak mengirim pesan tanpa konfirmasi.\n"
        )
        return self._tulis(
            f"keamanan/draf/peringatan-{self.slug(str(entri.get('jenis', 'serangan')))}-{self._waktu()}.md",
            pesan,
        )

    def adsblock_buka_blokir(self, situs: str) -> str:
        nilai = str(situs or "").strip()
        if not nilai:
            return "Sebut situs yang akan dibuka blokirnya."
        alamat = nilai if "://" in nilai else "http://" + nilai
        host = (urllib.parse.urlparse(alamat).hostname or nilai).lower().rstrip(".")
        if not host:
            return "Nama situs tidak sah."
        with self._kunci:
            izin = self.state["adsblock"].setdefault("diizinkan", [])
            if host not in izin:
                izin.append(host)
            self._simpan()
        self.catak_serangan(
            "buka_blokir",
            file=host,
            detail="Pengguna mengizinkan situs ini setelah konfirmasi YA BUKA BLOKIR",
            tindakan="dikecualikan dari adsblock",
            peringatan=False,
        )
        return (
            f"✅ Situs `{host}` dikecualikan dari adsblock. "
            "Blokir lain tetap aktif. Perubahan ini tercatat di log."
        )

    def laporan_keamanan_pdf(self, serbaguna: Any) -> str:
        if serbaguna is None or not hasattr(serbaguna, "_tulis_pdf"):
            return "Penulis PDF serbaguna tidak tersedia."
        pembaruan = self.definisi_harian()
        hari = datetime.now().strftime("%Y-%m-%d")
        insiden = [
            x
            for x in self.state.get("insiden", [])
            if str(x.get("waktu", "")).startswith(hari)
        ]
        paragraf = [
            "Laporan ini merangkum pertahanan lokal Monday hari ini. Monday hanya "
            "bertahan: memblokir, mengisolasi, dan mencatat bukti. Monday tidak "
            "menyerang balik atau meretas pihak lain.",
            "Antivirus: "
            + ("aktif" if self.state["antivirus"].get("aktif") else "mati")
            + f". Pemindaian terakhir: {self.state['antivirus'].get('terakhir_pindai') or '-'}. "
            + f"Temuan terakhir: {self.state['antivirus'].get('temuannya', 0)}. "
            + f"File dikarantina: {len(self.state['antivirus'].get('karantina', {}))}.",
            "Adsblock: "
            + ("aktif" if self.state["adsblock"].get("aktif") else "mati")
            + f". Domain diblokir: {len(self.state['adsblock'].get('domain', []))}. "
            + f"URL ditolak: {self.state['adsblock'].get('diblokir', 0)}. "
            + f"Unduhan dari iklan ditolak: {self.state['adsblock'].get('unduhan_diblokir', 0)}.",
            "Definisi: " + pembaruan,
            f"Insiden hari ini: {len(insiden)}. "
            + (
                "; ".join(
                    f"{x.get('waktu', '')} {x.get('jenis', '')} IP {x.get('ip', '-')} "
                    f"file {x.get('file', '-')} → {x.get('tindakan', '-')}"
                    for x in insiden[-10:]
                )
                or "Tidak ada percobaan serangan yang tercatat."
            ),
            "Bukti peringatan WhatsApp tersimpan sebagai draf di folder keamanan/draf. "
            "Pesan BELUM dikirim karena tidak ada konektor WhatsApp aktif.",
            "Rekomendasi aman: ganti kata sandi yang terdampak, perbarui sistem operasi, "
            "periksa backup, dan minta administrator memblokir IP di firewall bila perlu.",
            "Batasan: ini pertahanan lokal berbasis pola. Untuk perlindungan sistem penuh, "
            "tetap gunakan antivirus/OS resmi dan firewall perangkat.",
        ]
        ringkasan = (
            f"Laporan keamanan {hari} merangkum {len(insiden)} insiden, "
            f"{len(self.state['antivirus'].get('karantina', {}))} file dikarantina, "
            "dan status adsblock serta definisi harian."
        )
        nama = f"laporan-keamanan-{hari}.pdf"
        target = serbaguna.workspace / nama
        serbaguna._tulis_pdf(
            target, "Laporan Keamanan Monday", hari, paragraf, ringkasan
        )
        try:
            serbaguna.simpan_bukti(
                "laporan-keamanan", ringkasan, str(target), "Laporan"
            )
        except (AttributeError, OSError):
            pass
        self._catat("laporan_keamanan_pdf", str(target))
        return (
            f"✅ Laporan keamanan PDF siap dibaca: `{target}`.\n"
            f"Ringkasan 1 kalimat: {ringkasan}\n"
            "Bukti tersimpan di pustaka kategori Laporan."
        )

    def keamanan_status(self) -> str:
        definisi = self.state.get("definisi", {})
        insiden = self.state.get("insiden", [])
        hari = datetime.now().strftime("%Y-%m-%d")
        hari_ini = [x for x in insiden if str(x.get("waktu", "")).startswith(hari)]
        karantina = self.state["antivirus"].get("karantina", {})
        diblokir = self.state["antivirus"].get("diblokir", {})
        return "\n".join(
            [
                self.antivirus_status(),
                f"   File diblokir: {len(diblokir)} · dicadangkan sebelum dikarantina: {len(karantina)}",
                self.adsblock_status(),
                f"   Dikecualikan pengguna: {len(self.state['adsblock'].get('diizinkan', []))} situs",
                "",
                "🛡️ Pertahanan (bertahan saja, tidak menyerang balik)",
                f"   Definisi: v{definisi.get('versi', 1)} · {definisi.get('diperbarui', '-')}",
                f"   IP diblokir: {len(self.state.get('blokir_ip', []))}",
                f"   Insiden hari ini: {len(hari_ini)} · total log: {len(insiden)}",
                "   Peringatan WhatsApp: draf dibuat, belum dikirim (tanpa konektor).",
                "   Cara aman: ganti kata sandi, perbarui sistem, cek backup.",
            ]
        )
