#!/usr/bin/env python3
"""Server antarmuka web Monday — Python stdlib saja.

Fitur:
* antarmuka chat + WebGL untuk laptop dan APK (WebView),
* pairing APK ↔ laptop dengan kode + persetujuan,
* izin per tindakan (UI muncul saat tindakan sedang ditunggu),
* pekerja latar belakang offline/online + antrean perintah.

Jalankan:
    python3 antarmuka/server.py                 # http://127.0.0.1:8765
    python3 antarmuka/server.py --host 0.0.0.0  # bisa diakses HP di WiFi sama
    MONDAY_HOST_DIZINKAN=192.168.1.5 python3 antarmuka/server.py --host 0.0.0.0
    ./scripts/jalankan.sh --server                      # lewat launcher utama
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import threading
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import storage  # noqa: E402
from core.ekosistem import Ekosistem  # noqa: E402
from core.kemampuan import Kemampuan  # noqa: E402

HALAMAN = (Path(__file__).resolve().parent / "index.html").read_text(encoding="utf-8")
LOGO = (Path(__file__).resolve().parent / "logo.svg").read_bytes()
WORDMARK = (Path(__file__).resolve().parent / "wordmark.svg").read_bytes()
COVER = (Path(__file__).resolve().parent / "cover-kantor.svg").read_bytes()
KUNCI = threading.Lock()
KONTEKS = threading.local()
OTAK: Any = None
IZIN: Any = None
PERANGKAT: Any = None
LATAR: Any = None
AI: Any = None
AUTO_KONFIRMASI = False
TOKEN = ""
LOKAL = {"127.0.0.1", "::1", "localhost"}
HOST_DIZINKAN = {"127.0.0.1", "::1", "localhost"}
for _host in os.getenv("MONDAY_HOST_DIZINKAN", "").split(","):
    if _host.strip():
        HOST_DIZINKAN.add(_host.strip().lower())


def token_awal(dari_cli: str = "") -> str:
    """Token utama: argumen CLI menang, lalu environment MONDAY_TOKEN."""
    return dari_cli or os.getenv("MONDAY_TOKEN", "")


def alamat_klien(headers: Any, client: Any) -> str:
    """Alamat asli klien, menghormati X-Forwarded-For bila proxy dipercaya."""
    percaya = os.getenv("MONDAY_TRUST_PROXY", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    if percaya and headers is not None:
        xff = str(headers.get("X-Forwarded-For", "") or "")
        if xff:
            return xff.split(",", 1)[0].strip()
    return client[0] if client else ""


def _perangkat_saat_ini() -> str:
    if PERANGKAT is not None:
        token = getattr(KONTEKS, "token", "") or ""
        if token and PERANGKAT.aktif(token):
            return PERANGKAT.nama(token)
    return "laptop"


def konfirmasi_server(prompt: str) -> bool:
    """Jembatan konfirmasi lama → manajer izin baru."""
    # Auto dari permintaan berlaku untuk permintaan itu saja, bukan seluruh server.
    if AUTO_KONFIRMASI or getattr(KONTEKS, "auto", False):
        return True
    if IZIN is not None:
        from core.izin import tebak_aksi

        return bool(
            IZIN.minta(
                tebak_aksi(prompt), prompt, perangkat=_perangkat_saat_ini(), timeout=180
            )
        )
    return bool(AUTO_KONFIRMASI)


@contextmanager
def auto_permintaan(nilai: bool):
    """Auto-izin berlaku untuk satu permintaan, tidak mengubah global server."""
    KONTEKS.auto = bool(nilai)
    # Pakai override per-utas. Mengubah AI.auto bersifat global dan bisa
    # tertukar bila dua /api/chat berjalan bersamaan.
    with ExitStack() as tumpukan:
        if AI is not None:
            tumpukan.enter_context(AI.auto_sementara(nilai))
            tumpukan.enter_context(AI.video.auto_sementara(nilai))
        try:
            yield
        finally:
            KONTEKS.auto = AUTO_KONFIRMASI


def bangun_otak(auto: bool, mic: bool = False, tts: bool = False) -> Any:
    from core.ai_sistem import ManajerAISistem
    from core.brain import Layanan, Otak
    from core.builder import Pembangun
    from core.hakakses import HakAkses
    from core.identitas import Identitas
    from core.izin import ManajerIzin
    from core.latar import PekerjaLatar
    from core.online import SumberOnline
    from core.penyamaran import Penyamaran
    from core.perangkat import ManajerPerangkat
    from core.ruangkerja import RuangKerja
    from core.settings import Pengaturan
    from core.suara import Suara
    from core.tasks import ManajerTugas
    from core.tools import AlatKerja

    global OTAK, IZIN, PERANGKAT, LATAR, AI, AUTO_KONFIRMASI

    konfigurasi = storage.muat_konfigurasi()
    pengaturan = Pengaturan(konfigurasi)
    manajer = ManajerTugas(
        storage.muat_data(), storage.simpan_data, data_dir=storage.TUGAS_DIR
    )
    IZIN = ManajerIzin()
    PERANGKAT = ManajerPerangkat()
    AUTO_KONFIRMASI = bool(auto)

    alat = AlatKerja(
        storage.WORKSPACE,
        konfigurasi,
        konfirmasi=konfirmasi_server,
        env=pengaturan.env_dict(),
    )
    online = SumberOnline.dari_konfigurasi(konfigurasi)
    suara = Suara(konfigurasi, aktif_mic=mic, aktif_tts=tts)
    ai = ManajerAISistem(
        konfigurasi,
        online=online,
        workspace=storage.WORKSPACE,
        izin=IZIN,
        auto=bool(auto),
        peminta=_perangkat_saat_ini,
    )
    kemampuan = Kemampuan(
        storage.WORKSPACE,
        konfirmasi_server,
        izin=IZIN,
        pengaturan=pengaturan,
        alat=alat,
        suara=suara,
        perangkat=PERANGKAT,
        online=online,
    )
    layanan = Layanan(
        tugas=manajer,
        alat=alat,
        konfigurasi=konfigurasi,
        workspace=storage.WORKSPACE,
        konfirmasi=konfirmasi_server,
        online=online,
        pengaturan=pengaturan,
        suara=suara,
        pembangun=Pembangun(alat, konfigurasi),
        izin=IZIN,
        perangkat=PERANGKAT,
        ai=ai,
        ekosistem=Ekosistem(
            storage.WORKSPACE,
            konfirmasi_server,
            izin=IZIN,
            pengaturan=pengaturan,
            alat=alat,
        ),
        kemampuan=kemampuan,
        penyamaran=Penyamaran(
            storage.WORKSPACE,
            konfirmasi_server,
            izin=IZIN,
            pengaturan=pengaturan,
            tugas=manajer,
        ),
        identitas=Identitas(
            storage.WORKSPACE,
            konfirmasi_server,
            izin=IZIN,
            online=online,
            kemampuan=kemampuan,
            perangkat=PERANGKAT,
        ),
        ruangkerja=RuangKerja(
            storage.WORKSPACE, konfirmasi_server, izin=IZIN, pengaturan=pengaturan
        ),
        hakakses=HakAkses(storage.WORKSPACE, konfirmasi_server, izin=IZIN),
    )
    otak = Otak(layanan)
    latar = PekerjaLatar(
        konfigurasi,
        manajer,
        online=online,
        izin=IZIN,
        suara=suara,
        proses=otak.tanggapi,
    )
    layanan.latar = latar
    LATAR = latar
    AI = ai
    OTAK = otak
    latar.start()
    return otak


class Penangan(BaseHTTPRequestHandler):
    server_version = "Monday/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        if "--verbose" in sys.argv:
            super().log_message(format, *args)

    # ------------------------------------------------------------------
    def _alamat_klien(self) -> str:
        return alamat_klien(self.headers, self.client_address)

    def _lokal(self) -> bool:
        alamat = self._alamat_klien()
        return alamat in LOKAL or alamat.startswith("127.")

    def _utama(self) -> bool:
        """Klien laptop/server: lokal atau memakai token utama (--token)."""
        return self._lokal() or bool(TOKEN and self._token() == TOKEN)

    def _token_dari_url(self) -> str:
        try:
            return (parse_qs(urlparse(self.path).query).get("token") or [""])[0]
        except Exception:
            return ""

    def _token(self) -> str:
        return (
            self.headers.get("X-Monday-Token", "")
            or self._token_dari_url()
            or getattr(KONTEKS, "token", "")
        )

    def _asal_diizinkan(self, jalur: str) -> bool:
        """Cegah browser luar memerintahkan server localhost (CSRF/DNS rebinding).

        Pairing sengaja dikecualikan: APK WebView memuat halaman ``file://``
        (Origin: null) lalu mengirim kode ke alamat laptop di jaringan.
        """
        asal = self.headers.get("Origin", "").strip()
        if not asal or jalur.startswith("/api/pairing"):
            return True
        try:
            uri = urlparse(asal)
        except Exception:
            return False
        host = self.headers.get("Host", "")
        return (
            uri.scheme in {"http", "https"}
            and bool(uri.netloc)
            and uri.netloc.lower() == host.lower()
        )

    def _host_diizinkan(self) -> bool:
        """Tolak DNS rebinding: Host harus salah satu alamat server yang sah."""
        host = self.headers.get("Host", "").strip().lower()
        host = host.rsplit(":", 1)[0].strip("[]") if host else ""
        return host in HOST_DIZINKAN

    def _otel(self, jalur: str) -> bool:
        if jalur.startswith("/api/pairing"):
            return False
        if self._lokal():
            return False
        token = self._token()
        if TOKEN and token == TOKEN:
            return False
        if PERANGKAT is not None and PERANGKAT.aktif(token):
            return False
        # Klien jaringan harus melakukan pairing dulu. Klien lokal
        # (127.0.0.1 / localhost) tetap bisa dipakai seperti biasa.
        return True

    def _kirim(
        self, status: int, isi: bytes, tipe: str = "application/json; charset=utf-8"
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", tipe)
        self.send_header("Content-Length", str(len(isi)))
        self.send_header("Cache-Control", "no-store")
        jalur = getattr(KONTEKS, "jalur", "")
        if jalur.startswith("/api/pairing"):
            # Hanya endpoint pairing yang dipanggil lintas-origin oleh APK.
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header(
                "Access-Control-Allow-Headers", "Content-Type, X-Monday-Token"
            )
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(isi)

    def _json(self, data: dict[str, Any], status: int = 200) -> None:
        self._kirim(status, json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _terima(self) -> dict[str, Any]:
        panjang = int(self.headers.get("Content-Length", "0") or 0)
        if panjang > 200_000:
            raise ValueError("Permintaan terlalu besar.")
        return json.loads(self.rfile.read(panjang) or b"{}")

    def _terima_besar(self, batas: int = 20_000_000) -> dict[str, Any]:
        """Body JSON untuk lampiran (base64), dengan batas eksplisit."""
        panjang = int(self.headers.get("Content-Length", "0") or 0)
        if panjang > batas:
            raise ValueError("Lampiran terlalu besar untuk dikirim.")
        return json.loads(self.rfile.read(panjang) or b"{}")

    def do_OPTIONS(self) -> None:
        KONTEKS.jalur = urlparse(self.path).path
        self._kirim(204, b"")

    # ------------------------------------------------------------------
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        jalur = parsed.path
        query = parse_qs(parsed.query)
        KONTEKS.jalur = jalur
        KONTEKS.token = self._token()
        KONTEKS.auto = AUTO_KONFIRMASI
        if not self._asal_diizinkan(jalur) or not self._host_diizinkan():
            self._json({"error": "Origin/Host tidak diizinkan"}, 403)
            return
        if (
            jalur.startswith("/api/")
            and jalur != "/api/pairing/status"
            and self._otel(jalur)
        ):
            self._json({"error": "Token salah / perangkat belum disetujui"}, 401)
            return
        try:
            if jalur in {"/", "/index.html"}:
                self._kirim(200, HALAMAN.encode("utf-8"), "text/html; charset=utf-8")
            elif jalur == "/logo.svg":
                self._kirim(200, LOGO, "image/svg+xml")
            elif jalur == "/wordmark.svg":
                self._kirim(200, WORDMARK, "image/svg+xml")
            elif jalur == "/cover.svg":
                self._kirim(200, COVER, "image/svg+xml")
            elif jalur == "/favicon.ico":
                self._kirim(204, b"")
            elif jalur == "/api/status":
                status: dict[str, Any] = {
                    "nama": (
                        OTAK.l.konfigurasi.get("nama_assisten", "Monday")
                        if OTAK
                        else "Monday"
                    ),
                    "mode": (
                        OTAK.l.online.status_ringkas()
                        if OTAK and OTAK.l.online
                        else "lokal"
                    ),
                    "suara": (
                        OTAK.l.suara.backend_tts() if OTAK and OTAK.l.suara else ""
                    ),
                    "auto_konfirmasi": AUTO_KONFIRMASI,
                    "workspace": str(storage.WORKSPACE),
                    "latar": LATAR.status() if LATAR else None,
                    "izin_menunggu": len(IZIN.menunggu()) if IZIN else 0,
                    "perangkat": len(PERANGKAT.daftar()) if PERANGKAT else 0,
                    "sistem_ai": (
                        OTAK.l.konfigurasi.get("sistem_ai_aktif", "") if OTAK else ""
                    ),
                    "ekosistem": (
                        OTAK.l.ekosistem.state if OTAK and OTAK.l.ekosistem else None
                    ),
                    "kemampuan": (
                        {
                            "versi": OTAK.l.kemampuan.state.get("kemampuan"),
                            "lampiran": len(OTAK.l.kemampuan.state["lampiran"]),
                            "pembelajaran": len(OTAK.l.kemampuan.state["pembelajaran"]),
                            "antivirus": OTAK.l.kemampuan.state["antivirus"]["aktif"],
                            "adsblock": OTAK.l.kemampuan.state["adsblock"]["aktif"],
                        }
                        if OTAK and OTAK.l.kemampuan
                        else None
                    ),
                    "penyamaran": (
                        OTAK.l.penyamaran.ringkasan_api()
                        if OTAK and OTAK.l.penyamaran
                        else None
                    ),
                    "lokal": self._lokal(),
                }
                if self._lokal():
                    status["kode_pasangan"] = (
                        PERANGKAT.kode_saat_ini() if PERANGKAT else ""
                    )
                    status["token"] = TOKEN
                    status["pasangan_menunggu"] = (
                        PERANGKAT.menunggu() if PERANGKAT else []
                    )
                self._json(status)
            elif jalur == "/api/ekosistem":
                if OTAK is None or OTAK.l.ekosistem is None:
                    self._json({"error": "Ekosistem tidak tersedia"}, 404)
                else:
                    self._json(
                        {
                            "versi": OTAK.l.ekosistem.state.get("ekosistem"),
                            "konektor": OTAK.l.ekosistem.state["konektor"],
                            "prompt": list(OTAK.l.ekosistem.state["prompt"]),
                            "data": list(OTAK.l.ekosistem.state["data"]),
                            "sistem": list(OTAK.l.ekosistem.state["sistem"]),
                            "terakhir_simpan": OTAK.l.ekosistem.state.get(
                                "terakhir_simpan", ""
                            ),
                        }
                    )
            elif jalur == "/api/kemampuan":
                kem = OTAK.l.kemampuan if OTAK else None
                if kem is None:
                    self._json({"error": "Kemampuan tidak tersedia"}, 404)
                else:
                    self._json(
                        {
                            "versi": kem.state.get("kemampuan"),
                            "pembelajaran": len(kem.state["pembelajaran"]),
                            "catatan": len(kem.state["catatan"]),
                            "lampiran": len(kem.state["lampiran"]),
                            "target_jaringan": len(
                                kem.state["jaringan"].get("target", [])
                            ),
                            "antivirus": kem.state["antivirus"],
                            "adsblock": kem.state["adsblock"],
                        }
                    )
            elif jalur == "/api/penyamaran":
                pen = OTAK.l.penyamaran if OTAK else None
                if pen is None:
                    self._json({"error": "Penyamaran tidak tersedia"}, 404)
                else:
                    self._json(pen.ringkasan_api())
            elif jalur == "/api/v07":
                self._json(
                    {
                        "versi": "0.7.0",
                        "identitas": (
                            OTAK.l.identitas.ringkasan_api()
                            if OTAK and OTAK.l.identitas
                            else None
                        ),
                        "ruangkerja": (
                            OTAK.l.ruangkerja.ringkasan_api()
                            if OTAK and OTAK.l.ruangkerja
                            else None
                        ),
                        "hakakses": (
                            OTAK.l.hakakses.ringkasan_api()
                            if OTAK and OTAK.l.hakakses
                            else None
                        ),
                        "penyamaran": (
                            OTAK.l.penyamaran.ringkasan_api()
                            if OTAK and OTAK.l.penyamaran
                            else None
                        ),
                    }
                )
            elif jalur == "/api/serbaguna":
                sb = OTAK.l.serbaguna if OTAK else None
                if sb is None:
                    self._json({"error": "Asisten Serbaguna tidak tersedia"}, 404)
                else:
                    self._json(sb.ringkasan_api())
            elif jalur == "/api/pairing/status":
                identitas = (query.get("id") or [""])[0]
                if PERANGKAT is None:
                    self._json(
                        {"status": "ditolak", "error": "Pairing tidak tersedia"}, 404
                    )
                else:
                    self._json(
                        PERANGKAT.status_pasangan(
                            identitas,
                            self._alamat_klien(),
                        )
                    )
            elif jalur == "/api/izin":
                if IZIN is None:
                    self._json({"menunggu": [], "riwayat": [], "aturan": {}})
                else:
                    self._json(
                        {
                            "menunggu": IZIN.menunggu(),
                            "riwayat": IZIN.riwayat(12),
                            "aturan": dict(IZIN.state.get("aturan", {})),
                            "aktif": bool(IZIN.state.get("aktif", True)),
                            "ketat": bool(IZIN.state.get("ketat", False)),
                        }
                    )
            elif jalur == "/api/latar":
                self._json(LATAR.status() if LATAR else {"aktif": False, "antrean": 0})
            elif jalur == "/api/ai":
                if AI is None:
                    self._json({"daftar": [], "aktif": ""})
                else:
                    from core.ai_sistem import SISTEM

                    self._json(
                        {
                            "daftar": [
                                {
                                    "kunci": k,
                                    "label": v["label"],
                                    "gaya": v["gaya"],
                                    "online": bool(
                                        v["env"] and os.getenv(v["env"], "").strip()
                                    ),
                                }
                                for k, v in SISTEM.items()
                            ],
                            "aktif": (
                                str(OTAK.l.konfigurasi.get("sistem_ai_aktif", ""))
                                if OTAK
                                else ""
                            ),
                        }
                    )
            elif jalur == "/api/perangkat":
                if PERANGKAT is None:
                    self._json({"daftar": [], "menunggu": [], "kode": ""})
                else:
                    utama = self._utama()
                    token_saya = self._token()
                    daftar = PERANGKAT.daftar()
                    if not utama:
                        # Token adalah kredensial bearer; jangan bocorkan ke perangkat lain.
                        daftar = [
                            {k: v for k, v in item.items() if k != "token"}
                            | {"milik_saya": item.get("token") == token_saya}
                            for item in daftar
                        ]
                    self._json(
                        {
                            "daftar": daftar,
                            "menunggu": PERANGKAT.menunggu() if utama else [],
                            "kode": PERANGKAT.kode_saat_ini() if utama else "",
                        }
                    )
            else:
                self._json({"error": "Tidak ditemukan"}, 404)
        except Exception:  # noqa: BLE001 — antarmuka harus tetap balas JSON
            print(f"⚠️ Gagal memproses {self.command} {jalur}", file=sys.stderr)
            self._json({"error": "Permintaan gagal. Lihat log server."}, 500)

    # ------------------------------------------------------------------
    def do_POST(self) -> None:
        global AUTO_KONFIRMASI
        jalur = urlparse(self.path).path
        KONTEKS.jalur = jalur
        KONTEKS.token = self._token()
        KONTEKS.auto = AUTO_KONFIRMASI
        if not self._asal_diizinkan(jalur) or not self._host_diizinkan():
            self._json({"error": "Origin/Host tidak diizinkan"}, 403)
            return
        if self._otel(jalur):
            self._json({"error": "Token salah / perangkat belum disetujui"}, 401)
            return
        try:
            data = self._terima_besar() if jalur == "/api/lampiran" else self._terima()
            if jalur == "/api/pairing":
                if PERANGKAT is None:
                    self._json({"error": "Pairing tidak tersedia"}, 404)
                    return
                hasil = PERANGKAT.minta_pasangan(
                    str(data.get("kode", "")),
                    str(data.get("nama", "Perangkat")),
                    str(data.get("jenis", "Android")),
                    alamat=self._alamat_klien(),
                )
                self._json(hasil, 200 if hasil.get("ok") else 400)
            elif jalur == "/api/pairing/setujui":
                if not self._lokal() and not (TOKEN and self._token() == TOKEN):
                    self._json(
                        {"error": "Persetujuan hanya dari laptop/server lokal"}, 403
                    )
                    return
                hasil = PERANGKAT.setujui(str(data.get("id", ""))) if PERANGKAT else {}
                self._json(hasil, 200 if hasil.get("ok") else 400)
            elif jalur == "/api/pairing/tolak":
                if not self._lokal() and not (TOKEN and self._token() == TOKEN):
                    self._json(
                        {"error": "Penolakan hanya dari laptop/server lokal"}, 403
                    )
                    return
                hasil = PERANGKAT.tolak(str(data.get("id", ""))) if PERANGKAT else {}
                self._json(hasil, 200 if hasil.get("ok") else 400)
            elif jalur == "/api/perangkat/kode":
                if PERANGKAT is None:
                    self._json({"error": "Pairing tidak tersedia"}, 404)
                elif not self._utama():
                    self._json({"error": "Kode pairing hanya dari laptop/server"}, 403)
                else:
                    self._json({"ok": True, "kode": PERANGKAT.kode_baru()})
            elif jalur == "/api/perangkat/hapus":
                if PERANGKAT is None:
                    self._json({"ok": False}, 404)
                else:
                    target = str(data.get("token", ""))
                    if not self._utama() and target != self._token():
                        self._json(
                            {"error": "Hanya bisa mencabut perangkat sendiri"}, 403
                        )
                    else:
                        self._json({"ok": PERANGKAT.hapus(target)})
            elif jalur == "/api/chat":
                perintah = str(data.get("perintah", "")).strip()
                if not perintah:
                    self._json({"error": "Perintah kosong"}, 400)
                    return
                KONTEKS.token = str(data.get("token", "")) or self._token()
                with auto_permintaan(bool(data.get("auto", AUTO_KONFIRMASI))):
                    with KUNCI:
                        if (
                            "antre" in perintah.lower()
                            and "online" in perintah.lower()
                            and LATAR
                        ):
                            jawaban = LATAR.antre(perintah, butuh_online=True)
                        else:
                            jawaban = OTAK.tanggapi(perintah)
                self._json({"jawaban": jawaban})
            elif jalur == "/api/konektor":
                if not self._utama() and not (TOKEN and self._token() == TOKEN):
                    self._json({"error": "Token konektor diperlukan"}, 401)
                    return
                pesan = str(data.get("pesan", "")).strip()
                if not pesan:
                    self._json({"error": "Pesan kosong"}, 400)
                    return
                KONTEKS.token = self._token()
                with auto_permintaan(bool(data.get("auto", AUTO_KONFIRMASI))):
                    with KUNCI:
                        jawaban = OTAK.tanggapi(pesan) if OTAK else ""
                self._json(
                    {
                        "ok": True,
                        "dari": str(data.get("nama", "aplikasi-eksternal")),
                        "jawaban": jawaban,
                    }
                )
            elif jalur == "/api/lampiran":
                kem = OTAK.l.kemampuan if OTAK else None
                if kem is None:
                    self._json({"error": "Kemampuan tidak tersedia"}, 404)
                    return
                nama = str(data.get("nama", ""))
                isi = str(data.get("isi", ""))
                if not nama or not isi:
                    self._json({"error": "Nama dan isi lampiran wajib"}, 400)
                    return
                KONTEKS.token = str(data.get("token", "")) or self._token()
                with auto_permintaan(bool(data.get("auto", AUTO_KONFIRMASI))):
                    with KUNCI:
                        jawaban = kem.lampiran_tambah(
                            nama,
                            isi,
                            str(data.get("tipe", "")),
                            mimetype=str(data.get("mimetype", "")),
                        )
                self._json(
                    {
                        "ok": "tersimpan" in jawaban.lower(),
                        "jawaban": jawaban,
                    }
                )
            elif jalur == "/api/penyamaran":
                pen = OTAK.l.penyamaran if OTAK else None
                if pen is None:
                    self._json({"error": "Penyamaran tidak tersedia"}, 404)
                    return
                aksi = str(data.get("aksi", "status")).strip().lower()
                pin = str(data.get("pin", ""))
                if aksi == "buka":
                    jawaban = pen.buka(pin)
                    self._json(
                        {
                            "ok": not pen.tersembunyi(),
                            "jawaban": jawaban,
                            "penyamaran": pen.ringkasan_api(),
                        }
                    )
                    return
                if aksi not in {
                    "aktif",
                    "mati",
                    "nonaktif",
                    "atur_pin",
                    "hapus_pin",
                    "sembunyi",
                    "tampil",
                    "bersih",
                    "nama",
                    "atur",
                }:
                    self._json({"error": "Aksi penyamaran tidak dikenal"}, 400)
                    return
                with auto_permintaan(bool(data.get("auto", AUTO_KONFIRMASI))):
                    with KUNCI:
                        if aksi == "aktif":
                            jawaban = pen.aktifkan(pin)
                        elif aksi in {"mati", "nonaktif"}:
                            jawaban = pen.nonaktifkan(pin)
                        elif aksi == "atur_pin":
                            jawaban = pen.atur_pin(pin)
                        elif aksi == "hapus_pin":
                            jawaban = pen.atur_pin("")
                        elif aksi == "sembunyi":
                            jawaban = pen.sembunyikan()
                        elif aksi == "tampil":
                            jawaban = pen.tampilkan(pin)
                        elif aksi == "bersih":
                            jawaban = pen.bersihkan()
                        elif aksi == "nama":
                            jawaban = pen.nama_samar(str(data.get("nama", "")))
                        else:
                            kunci = str(data.get("pengaturan", "")).strip().lower()
                            nyala = str(data.get("nilai", "")).strip().lower() in {
                                "true",
                                "1",
                                "aktif",
                                "iya",
                            }
                            jawaban = pen.atur(kunci, nyala)
                self._json(
                    {
                        "ok": True,
                        "jawaban": jawaban,
                        "penyamaran": pen.ringkasan_api(),
                    }
                )
            elif jalur == "/api/v07":
                if OTAK is None:
                    self._json({"error": "Monday belum siap"}, 503)
                    return
                modul = str(data.get("modul", "")).strip().lower()
                aksi = str(data.get("aksi", "status")).strip().lower()
                auto = bool(data.get("auto", AUTO_KONFIRMASI))
                if modul == "identitas":
                    ident = OTAK.l.identitas
                    if ident is None:
                        self._json({"error": "Identitas tidak tersedia"}, 404)
                        return
                    with auto_permintaan(auto):
                        if aksi == "status":
                            jawaban = ident.status()
                        elif aksi == "impor_kontak":
                            jawaban = ident.impor_kontak(str(data.get("path", "")))
                        elif aksi == "impor_log":
                            jawaban = ident.impor_log(str(data.get("path", "")))
                        elif aksi in {"cari", "cari_nomor"}:
                            jawaban = ident.cari(str(data.get("nomor", "")))
                        elif aksi in {"cari_online", "cari_online_nomor"}:
                            jawaban = ident.cari_online(str(data.get("nomor", "")))
                        elif aksi == "github":
                            jawaban = ident.github(
                                str(data.get("repo", "")), str(data.get("jalur", ""))
                            )
                        elif aksi == "aliran":
                            jawaban = ident.aliran(str(data.get("topik", "")))
                        else:
                            self._json({"error": "Aksi identitas tidak dikenal"}, 400)
                            return
                elif modul == "ruangkerja":
                    rk = OTAK.l.ruangkerja
                    if rk is None:
                        self._json({"error": "Ruang kerja tidak tersedia"}, 404)
                        return
                    with auto_permintaan(auto):
                        if aksi in {"status", "ringkasan"}:
                            jawaban = rk.status()
                        elif aksi == "deteksi":
                            jawaban = rk.deteksi()
                        elif aksi in {"python", "jalankan_python"}:
                            jawaban = rk.jalankan_python(str(data.get("kode", "")))
                        elif aksi in {"java", "kompilasi_java"}:
                            jawaban = rk.kompilasi_java(
                                str(data.get("kode", "")),
                                str(data.get("nama", "Utama")),
                            )
                        elif aksi in {"cpp", "kompilasi_cpp"}:
                            jawaban = rk.kompilasi_cpp(
                                str(data.get("kode", "")),
                                str(data.get("nama", "utama")),
                            )
                        elif aksi in {"json", "json_valid"}:
                            jawaban = rk.json_valid(
                                str(data.get("teks", "")), str(data.get("nama", "data"))
                            )
                        elif aksi == "termux":
                            jawaban = rk.termux(str(data.get("perintah", "")))
                        elif aksi == "explorer":
                            jawaban = rk.explorer(
                                str(data.get("operasi", "")),
                                str(data.get("jalur", "")),
                                str(data.get("isi", "")),
                            )
                        else:
                            self._json({"error": "Aksi ruang kerja tidak dikenal"}, 400)
                            return
                elif modul == "hakakses":
                    ha = OTAK.l.hakakses
                    if ha is None:
                        self._json({"error": "Hak akses tidak tersedia"}, 404)
                        return
                    with auto_permintaan(auto):
                        if aksi == "status":
                            jawaban = ha.status()
                        elif aksi in {"periksa", "periksa_akses"}:
                            jawaban = ha.periksa()
                        elif aksi == "uefi":
                            jawaban = ha.uefi()
                        elif aksi in {"apk", "uji_apk"}:
                            jawaban = ha.apk(str(data.get("path", "")))
                        elif aksi in {"jalankan", "jalankan_root"}:
                            jawaban = ha.jalankan(
                                str(data.get("perintah", "")),
                                privileged=aksi == "jalankan_root"
                                or bool(data.get("privileged", False)),
                            )
                        else:
                            self._json({"error": "Aksi hak akses tidak dikenal"}, 400)
                            return
                elif modul == "penyamaran":
                    pen = OTAK.l.penyamaran
                    if pen is None:
                        self._json({"error": "Penyamaran tidak tersedia"}, 404)
                        return
                    with auto_permintaan(auto):
                        if aksi in {"vault_daftar", "daftar"}:
                            jawaban = pen.vault_daftar()
                        elif aksi == "vault_simpan":
                            jawaban = pen.vault_simpan(
                                str(data.get("nama", "")),
                                str(data.get("isi", "")),
                                str(data.get("pin", "")),
                            )
                        elif aksi == "vault_buka":
                            jawaban = pen.vault_buka(
                                str(data.get("nama", "")), str(data.get("pin", ""))
                            )
                        elif aksi == "vault_hapus":
                            jawaban = pen.vault_hapus(str(data.get("nama", "")))
                        elif aksi == "rar_aman":
                            jawaban = pen.rar_aman(
                                str(data.get("nama", "aman")),
                                str(data.get("kata_sandi", data.get("pin", ""))),
                                str(data.get("sumber", "")),
                            )
                        else:
                            self._json({"error": "Aksi vault tidak dikenal"}, 400)
                            return
                else:
                    self._json(
                        {
                            "error": "Modul harus: identitas, ruangkerja, hakakses, penyamaran"
                        },
                        400,
                    )
                    return
                self._json(
                    {"ok": True, "jawaban": jawaban, "modul": modul, "versi": "0.7.0"}
                )
            elif jalur == "/api/serbaguna":
                sb = OTAK.l.serbaguna if OTAK else None
                if sb is None:
                    self._json({"error": "Asisten Serbaguna tidak tersedia"}, 404)
                    return
                aksi = str(data.get("aksi", "status")).strip().lower()
                auto = bool(data.get("auto", AUTO_KONFIRMASI))

                def teks(kunci: str) -> str:
                    return str(data.get(kunci, "") or "")

                def daftar(kunci: str) -> list[str]:
                    nilai = data.get(kunci)
                    if not isinstance(nilai, (list, tuple)):
                        return []
                    return [str(x) for x in nilai if str(x).strip()]

                with auto_permintaan(auto):
                    if aksi == "status":
                        jawaban = sb.status()
                    elif aksi == "format":
                        jawaban = sb.format_info()
                    elif aksi == "pustaka":
                        jawaban = sb.pustaka(teks("filter"))
                    elif aksi == "percakapan":
                        jawaban = sb.percakapan(teks("pernyataan"))
                    elif aksi in {"baca", "baca_file"}:
                        jawaban = sb.baca(teks("path"))
                    elif aksi == "buat":
                        jawaban = sb.buat(teks("jenis"), teks("nama"), teks("isi"))
                    elif aksi == "bangun":
                        jawaban = sb.bangun(
                            teks("jenis") or "aplikasi",
                            teks("topik"),
                            pratinjau=bool(data.get("pratinjau", False)),
                        )
                    elif aksi == "tulis":
                        jawaban = sb.tulis(teks("jenis"), teks("topik"), teks("isi"))
                    elif aksi == "ekspresikan":
                        jawaban = sb.ekspresikan(
                            teks("dari") or "teks",
                            teks("ke") or "tabel",
                            teks("isi"),
                        )
                    elif aksi in {"ekstrak", "ekstraksi"}:
                        jawaban = sb.ekstrak(teks("path"), teks("fokus"))
                    elif aksi == "perbaiki":
                        jawaban = sb.perbaiki(teks("path"), teks("masalah"))
                    elif aksi == "jalankan":
                        jawaban = sb.jalankan(teks("perintah"))
                    elif aksi == "simpan":
                        jawaban = sb.simpan(
                            teks("kategori") or "Dokumen",
                            teks("nama"),
                            teks("isi"),
                            teks("ringkasan"),
                        )
                    elif aksi == "kunci":
                        jawaban = sb.kunci(teks("path"))
                    elif aksi == "buka_kunci":
                        jawaban = sb.buka_kunci(teks("path"))
                    elif aksi == "compile":
                        jawaban = sb.compile(
                            teks("path"), final=bool(data.get("final", False))
                        )
                    elif aksi == "bandingkan":
                        paths = daftar("path")
                        if len(paths) >= 2:
                            path1, path2 = paths[0], paths[1]
                        else:
                            path1, path2 = teks("path1"), teks("path2")
                        jawaban = sb.bandingkan(path1, path2)
                    elif aksi == "uji":
                        jawaban = sb.uji(teks("path"))
                    elif aksi == "kirim":
                        jawaban = sb.kirim(teks("tujuan"), teks("isi"))
                    elif aksi == "slash":
                        perintah = teks("perintah").strip()
                        if not perintah:
                            self._json({"error": "Perintah slash kosong"}, 400)
                            return
                        with KUNCI:
                            jawaban = (
                                OTAK.tanggapi(perintah)
                                if OTAK
                                else "Otak belum siap menerima perintah slash."
                            )
                    else:
                        self._json({"error": "Aksi serbaguna tidak dikenal"}, 400)
                        return
                self._json(
                    {
                        "ok": True,
                        "jawaban": jawaban,
                        "modul": "serbaguna",
                        "versi": "0.9.0",
                    }
                )
            elif jalur == "/api/suara/perintah":
                kem = OTAK.l.kemampuan if OTAK else None
                if kem is None:
                    self._json({"error": "Kemampuan suara tidak tersedia"}, 404)
                    return
                if not AUTO_KONFIRMASI and IZIN is not None:
                    if not IZIN.minta(
                        "suara",
                        "Dengarkan perintah dari mikrofon server?",
                        perangkat=_perangkat_saat_ini(),
                        timeout=60,
                    ):
                        self._json({"ok": False, "error": "Izin mikrofon ditolak"})
                        return
                with auto_permintaan(bool(data.get("auto", AUTO_KONFIRMASI))):
                    with KUNCI:
                        jawaban = kem.suara_perintah()
                self._json({"ok": True, "jawaban": jawaban})
            elif jalur == "/api/suara":
                teks = str(data.get("teks", ""))[:700]
                if not AUTO_KONFIRMASI and IZIN is not None:
                    if not IZIN.minta(
                        "suara",
                        f"Bacakan dengan suara: {teks[:100]}",
                        perangkat=_perangkat_saat_ini(),
                        timeout=60,
                    ):
                        self._json({"ok": False, "error": "Izin suara ditolak"})
                        return
                ok = bool(OTAK and OTAK.l.suara and OTAK.l.suara.bicara(teks))
                self._json({"ok": ok})
            elif jalur == "/api/konfirmasi":
                if not self._utama():
                    # HP memakai flag `auto` per permintaan (/api/chat, /api/ai).
                    # Jangan biarkan perangkat mengubah kebijakan global laptop.
                    self._json({"ok": True, "auto": AUTO_KONFIRMASI, "lokal": False})
                    return
                AUTO_KONFIRMASI = bool(data.get("auto", True))
                if AI is not None:
                    AI.auto = AUTO_KONFIRMASI
                    AI.video.auto = AUTO_KONFIRMASI
                self._json({"ok": True, "auto": AUTO_KONFIRMASI})
            elif jalur == "/api/izin":
                if IZIN is None:
                    self._json(
                        {"ok": False, "error": "Manajer izin tidak tersedia"}, 404
                    )
                else:
                    self._json(
                        IZIN.putuskan(
                            str(data.get("id", "")),
                            str(data.get("keputusan", "tolak")),
                            bool(data.get("ingat", False)),
                        )
                    )
            elif jalur == "/api/latar":
                if LATAR is None:
                    self._json(
                        {"ok": False, "error": "Pekerja latar tidak tersedia"}, 404
                    )
                    return
                if "aktif" in data:
                    LATAR.aktifkan(bool(data["aktif"]))
                if "interval" in data:
                    LATAR.atur_interval(int(data["interval"]))
                if data.get("jalankan"):
                    LATAR.putaran()
                self._json(LATAR.status())
            elif jalur == "/api/ai":
                if AI is None:
                    self._json({"error": "Sistem AI tidak tersedia"}, 404)
                    return
                KONTEKS.token = str(data.get("token", "")) or self._token()
                with auto_permintaan(bool(data.get("auto", AUTO_KONFIRMASI))):
                    with KUNCI:
                        if data.get("pakai"):
                            jawaban = AI.pilih(str(data["pakai"]))
                        else:
                            jawaban = AI.jalankan(
                                str(data.get("nama", "")), str(data.get("perintah", ""))
                            )
                self._json({"jawaban": jawaban})
            else:
                self._json({"error": "Tidak ditemukan"}, 404)
        except Exception:  # noqa: BLE001 — antarmuka harus tetap balas JSON
            print(f"⚠️ Gagal memproses {self.command} {jalur}", file=sys.stderr)
            self._json({"error": "Permintaan gagal. Lihat log server."}, 500)


def main() -> int:
    parser = argparse.ArgumentParser(description="Antarmuka web Monday")
    parser.add_argument(
        "--host", default="127.0.0.1", help="alamat bind (default 127.0.0.1)"
    )
    parser.add_argument("--port", type=int, default=8765, help="port (default 8765)")
    parser.add_argument("--token", default="", help="token opsional untuk POST")
    parser.add_argument(
        "--auto", action="store_true", help="auto-konfirmasi saat start"
    )
    parser.add_argument(
        "--verbose", action="store_true", help="tampilkan log permintaan"
    )
    args = parser.parse_args()

    global TOKEN
    TOKEN = token_awal(args.token)
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        if args.host == "0.0.0.0":
            try:
                HOST_DIZINKAN.update(socket.gethostbyname_ex(socket.gethostname())[2])
            except OSError:
                pass
        else:
            HOST_DIZINKAN.add(args.host.lower())
    bangun_otak(args.auto)
    server = ThreadingHTTPServer((args.host, args.port), Penangan)
    ip_tampil = "localhost" if args.host == "127.0.0.1" else args.host
    print(f"🌐 Monday siap: http://{ip_tampil}:{args.port}")
    print(
        f"   Mode: {OTAK.l.online.status_ringkas() if OTAK and OTAK.l.online else 'lokal'}"
    )
    if PERANGKAT is not None:
        print(f"   🔑 Kode pairing: {PERANGKAT.kode_saat_ini()} (di antarmuka juga)")
    if LATAR is not None:
        print(
            f"   🔄 Latar: {'aktif' if LATAR.state['aktif'] else 'mati'} — {LATAR.status_ringkas()}"
        )
    print("   Tekan Ctrl+C untuk berhenti.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSampai jumpa! 👋")
    finally:
        if LATAR is not None:
            LATAR.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
