"""Pairing APK ↔ laptop dengan persetujuan eksplisit.

Laptop menampilkan kode 6 digit di antarmuka. APK mengirim kode itu beserta
nama perangkat ke ``/api/pairing``. Permintaan muncul di laptop untuk
disetujui/ditolak. Setelah disetujui, APK menerima token unik yang dipakai
untuk setiap permintaan berikutnya.
"""

from __future__ import annotations

import hmac
import re
import secrets
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from .storage import DATA_DIR, baca_json, simpan_json

KODE_UMUR = 10 * 60  # kode berganti tiap 10 menit


class ManajerPerangkat:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else DATA_DIR / "perangkat.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._kunci = threading.RLock()
        # Percobaan kode gagal per alamat IP (tidak perlu dipersistenkan).
        self._gagal: dict[str, tuple[int, float]] = {}
        self.state = baca_json(
            self.path,
            {
                "kode": "",
                "kode_waktu": 0.0,
                "menunggu": [],
                "disetujui": {},
                "riwayat": [],
            },
        )
        for kunci, nilai in {
            "kode": "",
            "kode_waktu": 0.0,
            "menunggu": [],
            "disetujui": {},
            "riwayat": [],
        }.items():
            self.state.setdefault(
                kunci, nilai if not isinstance(nilai, dict) else dict(nilai)
            )
        if (
            not self.state.get("kode")
            or time.time() - float(self.state.get("kode_waktu", 0)) > KODE_UMUR
        ):
            self.kode_baru()

    # ------------------------------------------------------------------
    def _simpan(self) -> None:
        simpan_json(self.path, self.state)

    def kode_baru(self) -> str:
        with self._kunci:
            kode = "".join(secrets.choice("0123456789") for _ in range(6))
            self.state["kode"] = kode
            self.state["kode_waktu"] = time.time()
            self._simpan()
            return kode

    def kode_saat_ini(self) -> str:
        with self._kunci:
            if time.time() - float(self.state.get("kode_waktu", 0)) > KODE_UMUR:
                return self.kode_baru()
            return str(self.state.get("kode", ""))

    # ------------------------------------------------------------------
    @staticmethod
    def _bersih(nilai: Any, batas: int, bawaan: str) -> str:
        teks = re.sub(r"[\x00-\x1f<>]+", " ", str(nilai or ""))
        teks = re.sub(r"\s+", " ", teks).strip()[:batas]
        return teks or bawaan

    def minta_pasangan(
        self,
        kode: str,
        nama: str = "Perangkat",
        jenis: str = "Android",
        alamat: str = "",
    ) -> dict[str, Any]:
        alamat = str(alamat or "")
        dengan_kunci = self._kunci
        with dengan_kunci:
            jumlah, terakhir = self._gagal.get(alamat, (0, 0.0))
            if jumlah >= 5 and time.time() - terakhir < 60:
                return {
                    "ok": False,
                    "error": "Terlalu banyak percobaan. Coba lagi dalam 1 menit.",
                }
        kode_benar = self.kode_saat_ini()
        if not hmac.compare_digest(str(kode).strip(), kode_benar):
            with dengan_kunci:
                jumlah, _ = self._gagal.get(alamat, (0, 0.0))
                self._gagal[alamat] = (jumlah + 1, time.time())
            return {"ok": False, "error": "Kode pasangan salah atau kedaluwarsa."}
        with dengan_kunci:
            self._gagal.pop(alamat, None)
            identitas = "pas_" + uuid.uuid4().hex[:10]
            self.state["menunggu"] = [
                x for x in self.state["menunggu"] if x.get("id") != identitas
            ]
            permintaan = {
                "id": identitas,
                "nama": self._bersih(nama, 60, "Perangkat"),
                "jenis": self._bersih(jenis, 30, "Android"),
                "waktu": time.time(),
                "alamat": alamat,
            }
            self.state["menunggu"].append(permintaan)
            self._simpan()
        return {"ok": True, "id": identitas, "status": "menunggu"}

    def status_pasangan(self, identitas: str, alamat: str = "") -> dict[str, Any]:
        with self._kunci:
            for item in self.state["menunggu"]:
                if item.get("id") == identitas and (
                    not alamat or item.get("alamat", "") == alamat
                ):
                    return {"status": "menunggu", "nama": item.get("nama", "")}
            for token, item in self.state["disetujui"].items():
                if item.get("id") == identitas and (
                    not alamat or item.get("alamat", "") == alamat
                ):
                    return {
                        "status": "disetujui",
                        "token": token,
                        "nama": item.get("nama", ""),
                    }
            return {"status": "ditolak"}

    def setujui(self, identitas: str) -> dict[str, Any]:
        with self._kunci:
            item = next(
                (x for x in self.state["menunggu"] if x.get("id") == identitas), None
            )
            if not item:
                return {"ok": False, "error": "Permintaan pairing tidak ditemukan."}
            token = "mny_" + secrets.token_urlsafe(24)
            self.state["menunggu"] = [
                x for x in self.state["menunggu"] if x.get("id") != identitas
            ]
            self.state["disetujui"][token] = {
                "id": identitas,
                "nama": item.get("nama", "Perangkat"),
                "jenis": item.get("jenis", "Android"),
                "waktu": time.time(),
                "alamat": item.get("alamat", ""),
            }
            self.state["riwayat"].append(
                {
                    "waktu": time.time(),
                    "perangkat": item.get("nama", "Perangkat"),
                    "tindakan": "disetujui",
                }
            )
            self.state["riwayat"] = self.state["riwayat"][-100:]
            self._simpan()
            return {"ok": True, "token": token, "nama": item.get("nama", "Perangkat")}

    def tolak(self, identitas: str) -> dict[str, Any]:
        with self._kunci:
            item = next(
                (x for x in self.state["menunggu"] if x.get("id") == identitas), None
            )
            if not item:
                return {"ok": False, "error": "Permintaan pairing tidak ditemukan."}
            self.state["menunggu"] = [
                x for x in self.state["menunggu"] if x.get("id") != identitas
            ]
            self.state["riwayat"].append(
                {
                    "waktu": time.time(),
                    "perangkat": item.get("nama", "Perangkat"),
                    "tindakan": "ditolak",
                }
            )
            self.state["riwayat"] = self.state["riwayat"][-100:]
            self._simpan()
            return {"ok": True}

    # ------------------------------------------------------------------
    def aktif(self, token: str) -> bool:
        with self._kunci:
            return bool(token) and bool(self.state["disetujui"].get(str(token)))

    def nama(self, token: str) -> str:
        with self._kunci:
            return str(
                self.state["disetujui"].get(str(token), {}).get("nama", "Perangkat")
            )

    def daftar(self) -> list[dict[str, Any]]:
        with self._kunci:
            return [
                {"token": token, **dict(item)}
                for token, item in self.state["disetujui"].items()
            ]

    def menunggu(self) -> list[dict[str, Any]]:
        with self._kunci:
            return [dict(x) for x in self.state["menunggu"]]

    def hapus(self, token: str) -> bool:
        with self._kunci:
            if token not in self.state["disetujui"]:
                return False
            del self.state["disetujui"][token]
            self._simpan()
            return True

    def ringkas(self) -> str:
        with self._kunci:
            baris = [
                "📱 Perangkat terhubung",
                f"   Kode pasangan: {self.kode_saat_ini()} (ganti tiap 10 menit)",
                f"   Menunggu persetujuan: {len(self.state['menunggu'])}",
                f"   Disetujui: {len(self.state['disetujui'])}",
            ]
            for item in self.state["menunggu"]:
                baris.append(f"   ⏳ {item['id']} — {item['nama']} ({item['jenis']})")
            for token, item in self.state["disetujui"].items():
                baris.append(f"   ✅ {item['nama']} ({item['jenis']}) — {token[:12]}…")
            baris.append(
                "\nSetujui/tolak lewat panel 📱 Hubungkan APK di antarmuka web."
            )
            return "\n".join(baris)
