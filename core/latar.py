"""Pekerja latar belakang Monday (offline & online).

Berjalan sebagai thread daemon di server/CLI. Tugasnya:

* mengingatkan agenda yang sudah tiba waktunya (tetap jalan saat offline),
* menyimpan status koneksi terakhir (online/offline),
* mengantre perintah yang butuh internet dan memprosesnya saat koneksi kembali,
* mencatat semua aktivitas ke ``~/.ai_assisten/data/latar.json``.
"""

from __future__ import annotations

import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import waktu
from .storage import DATA_DIR, baca_json, simpan_json

UJI_KONEKSI = "https://www.google.com/generate_204"


class PekerjaLatar:
    def __init__(
        self,
        konfigurasi: dict[str, Any],
        tugas: Any,
        online: Any = None,
        izin: Any = None,
        suara: Any = None,
        proses: Callable[[str], str] | None = None,
        path: Path | None = None,
    ):
        self.konfigurasi = konfigurasi
        self.tugas = tugas
        self.online = online
        self.izin = izin
        self.suara = suara
        self.proses = proses
        self.path = Path(path) if path else DATA_DIR / "latar.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._kunci = threading.RLock()
        self._stop = threading.Event()
        self._utas: threading.Thread | None = None
        self.state = baca_json(
            self.path,
            {
                "aktif": True,
                "interval": 60,
                "antrean": [],
                "terakhir": {},
                "sudah_diingatkan": [],
                "log": [],
            },
        )
        for kunci, nilai in {
            "aktif": True,
            "interval": 60,
            "antrean": [],
            "terakhir": {},
            "sudah_diingatkan": [],
            "log": [],
        }.items():
            self.state.setdefault(
                kunci,
                nilai if not isinstance(nilai, (dict, list)) else type(nilai)(nilai),
            )
        self.state["aktif"] = bool(konfigurasi.get("latar_aktif", self.state["aktif"]))
        try:
            self.state["interval"] = max(
                10,
                min(
                    3600, int(konfigurasi.get("latar_interval", self.state["interval"]))
                ),
            )
        except (TypeError, ValueError):
            self.state["interval"] = 60

    # ------------------------------------------------------------------
    def _simpan(self) -> None:
        simpan_json(self.path, self.state)

    def _izin(self, detail: str) -> bool:
        if self.izin is None:
            return True
        return bool(
            self.izin.minta("latar", detail, perangkat="latar belakang", timeout=30)
        )

    def _catat(self, pesan: str) -> None:
        self.state["log"].append({"waktu": time.time(), "pesan": str(pesan)[:300]})
        self.state["log"] = self.state["log"][-100:]

    # ------------------------------------------------------------------
    def start(self) -> bool:
        with self._kunci:
            if not self.state["aktif"] or self._utas and self._utas.is_alive():
                return False
            self._stop.clear()
            self._utas = threading.Thread(
                target=self._jalankan, name="monday-latar", daemon=True
            )
            self._utas.start()
            # Catatan lifecycle dari proses/-server sebelumnya bukan aktivitas
            # baru: buang supaya status tidak menumpuk "dimulai" tiap dibuka.
            self.state["log"] = [
                item
                for item in self.state.get("log", [])
                if not str(item.get("pesan", "")).startswith("Pekerja latar ")
            ]
            self._catat("Pekerja latar dimulai")
            self._simpan()
            return True

    def stop(self) -> None:
        berjalan = bool(self._utas and self._utas.is_alive())
        self._stop.set()
        if self._utas and self._utas.is_alive():
            self._utas.join(timeout=2)
        self._utas = None
        if berjalan:
            with self._kunci:
                self._catat("Pekerja latar dihentikan")
                self._simpan()

    def _jalankan(self) -> None:
        # Jalankan sekali saat start, lalu tiap interval.
        self.putaran()
        while not self._stop.wait(self.interval):
            self.putaran()

    @property
    def interval(self) -> int:
        return int(self.state.get("interval", 60))

    def status(self) -> dict[str, Any]:
        with self._kunci:
            return {
                "aktif": bool(self.state["aktif"]),
                "berjalan": bool(self._utas and self._utas.is_alive()),
                "interval": self.interval,
                "mode": str(self.state.get("terakhir", {}).get("mode", "belum jalan")),
                "terakhir": dict(self.state.get("terakhir", {})),
                "antrean": len(self.state.get("antrean", [])),
                "diingatkan": len(self.state.get("sudah_diingatkan", [])),
                "log": [dict(x) for x in self.state.get("log", [])[-8:]],
            }

    def ringkas(self) -> str:
        s = self.status()
        baris = [
            "🔄 Pekerja latar belakang",
            f"   Status: {'AKTIF' if s['aktif'] else 'MATI'} ({'berjalan' if s['berjalan'] else 'tidak berjalan'})",
            f"   Interval: {s['interval']} detik",
            f"   Koneksi terakhir: {s['mode']}",
            f"   Antrean online: {s['antrean']}",
            f"   Agenda diingatkan: {s['diingatkan']}",
        ]
        for item in self.state.get("antrean", [])[:5]:
            baris.append(f"   ⏳ {item['perintah'][:60]}")
        for item in s["log"][-3:]:
            baris.append("   • " + item["pesan"])
        return "\n".join(baris)

    def aktifkan(self, nilai: bool) -> str:
        nilai = bool(nilai)
        with self._kunci:
            self.state["aktif"] = nilai
            self.konfigurasi["latar_aktif"] = nilai
            from .storage import simpan_konfigurasi

            simpan_konfigurasi(self.konfigurasi)
            self._simpan()
        if nilai:
            self.start()
        else:
            self.stop()
        return "✅ Pekerja latar " + ("dinyalakan." if nilai else "dimatikan.")

    def atur_interval(self, detik: int) -> str:
        try:
            nilai = max(10, min(3600, int(detik)))
        except (TypeError, ValueError):
            return "⚠️ Interval harus bilangan bulat 10–3600 detik."
        with self._kunci:
            self.state["interval"] = nilai
            self.konfigurasi["latar_interval"] = nilai
            from .storage import simpan_konfigurasi

            simpan_konfigurasi(self.konfigurasi)
            self._simpan()
        return f"✅ Interval latar = {nilai} detik."

    # ------------------------------------------------------------------
    def terhubung(self) -> bool:
        if self.online is None or not getattr(self.online, "aktif", False):
            return False
        try:
            permintaan = urllib.request.Request(
                UJI_KONEKSI, headers={"User-Agent": "MondayLatar/1.0"}, method="HEAD"
            )
            with urllib.request.urlopen(permintaan, timeout=3) as respons:
                return respons.status < 500
        except Exception:
            return False

    def antre(self, perintah: str, butuh_online: bool = False) -> str:
        perintah = str(perintah).strip()
        if not perintah:
            return "Perintah kosong."
        with self._kunci:
            if butuh_online and not self.terhubung():
                self.state["antrean"].append(
                    {
                        "id": f"an_{int(time.time()*1000):x}",
                        "perintah": perintah[:700],
                        "waktu": time.time(),
                    }
                )
                self._catat(f"Perintah diantre (offline): {perintah[:50]}")
                self._simpan()
                return f"📥 Diantre karena offline: {perintah[:60]}"
        return self.proses_sekarang(perintah)

    def proses_sekarang(self, perintah: str | None = None) -> str:
        if not self.proses:
            return "Pemroses latar tidak tersedia."
        if not self._izin(f"Jalankan tugas latar: {str(perintah or 'antrean')[:120]}"):
            return "Dibatalkan (izin latar ditolak)."
        hasil = self.proses(str(perintah))
        self._catat(f"Perintah latar selesai: {str(perintah)[:50]}")
        return str(hasil)

    def proses_antrean(self) -> str:
        with self._kunci:
            items = list(self.state["antrean"])
        if not items:
            return "Antrean latar kosong."
        if not self.terhubung():
            return "Masih offline; antrean disimpan dulu."
        berhasil = 0
        sisa: list[dict[str, Any]] = []
        for item in items:
            try:
                jawaban = self.proses_sekarang(str(item.get("perintah", "")))
                if "Dibatalkan" in jawaban or jawaban.lstrip().startswith("⚠️"):
                    sisa.append(item)
                else:
                    berhasil += 1
            except Exception as e:
                self._catat(f"Gagal memproses antrean: {type(e).__name__}: {e}")
                sisa.append(item)
        with self._kunci:
            self.state["antrean"] = sisa
            self._simpan()
        return f"✅ {berhasil} perintah antrean diproses; {len(sisa)} tersisa."

    # ------------------------------------------------------------------
    def putaran(self) -> dict[str, Any]:
        dengan_koneksi = self.terhubung()
        with self._kunci:
            self.state["terakhir"] = {
                "waktu": time.time(),
                "waktu_tampil": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "mode": "online" if dengan_koneksi else "offline",
                "online_mode": bool(getattr(self.online, "aktif", False)),
            }
            self._simpan()

        self._peringatkan()
        if dengan_koneksi and self.state.get("antrean"):
            try:
                self.proses_antrean()
            except Exception as e:
                self._catat(f"Sinkronisasi gagal: {type(e).__name__}: {e}")
        with self._kunci:
            self._simpan()
        return self.state["terakhir"]

    def _peringatkan(self) -> None:
        try:
            hari_ini = waktu.hari_ini()
            sekarang = datetime.now().strftime("%H:%M")
            agenda = self.tugas.daftar_agenda(str(hari_ini))
        except Exception:
            return
        for item in agenda:
            jam = str(item.get("jam") or "")
            if item.get("status") == "done" or not jam or jam > sekarang:
                continue
            penanda = f"{item.get('id')}@{hari_ini}"
            with self._kunci:
                if penanda in self.state["sudah_diingatkan"]:
                    continue
            if not self._izin(f"Pengingat agenda: {item.get('kegiatan', '')}"):
                continue
            teks = f"⏰ Agenda {item.get('kegiatan', '')} — {jam}"
            with self._kunci:
                self.state["sudah_diingatkan"].append(penanda)
                self.state["sudah_diingatkan"] = self.state["sudah_diingatkan"][-500:]
                self._catat(teks)
                self._simpan()
            try:
                target = (
                    storage_workspace()
                    / "latar"
                    / f"pengingat_{datetime.now():%Y%m%d}.md"
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("a", encoding="utf-8") as f:
                    f.write(f"- {datetime.now():%H:%M:%S} {teks}\n")
            except OSError:
                pass
            if self.suara is not None:
                try:
                    self.suara.bicara(teks)
                except Exception:
                    pass

    # ------------------------------------------------------------------
    def status_ringkas(self) -> str:
        s = self.status()
        return f"latar {'aktif' if s['aktif'] else 'mati'} · {s['mode']} · antrean {s['antrean']}"


def storage_workspace() -> Path:
    from .storage import WORKSPACE

    return Path(WORKSPACE)
