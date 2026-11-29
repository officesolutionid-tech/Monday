"""Izin per tindakan untuk Monday.

Setiap aksi yang menyentuh sistem (file, shell, pengaturan, jaringan, suara,
pembaruan, pembuatan proyek, dan koneksi perangkat) bisa meminta persetujuan
eksplisit. Keputusan bisa berupa:

* ``izinkan``  — hanya untuk tindakan ini
* ``selalu``   — diingat untuk jenis tindakan yang sama
* ``tolak``    — menolak tindakan ini

Permintaan muncul di antarmuka web (laptop maupun APK) lewat ``/api/izin``.
"""

from __future__ import annotations

import threading
import time
import uuid
from pathlib import Path
from typing import Any

from .storage import DATA_DIR, baca_json, simpan_json

# aksi -> (label, risiko, kebijakan awal)
AKSI: dict[str, tuple[str, str, str]] = {
    "chat": ("Mengobrol", "rendah", "selalu"),
    "tugas": ("Mengelola tugas/agenda/catatan", "rendah", "selalu"),
    "status": ("Melihat status", "rendah", "selalu"),
    "baca_file": ("Membaca file", "sedang", "tanya"),
    "tulis_file": ("Menulis file", "tinggi", "tanya"),
    "edit_file": ("Mengedit file", "tinggi", "tanya"),
    "hapus_file": ("Menghapus file", "tinggi", "tanya"),
    "jalankan": ("Menjalankan perintah", "tinggi", "tanya"),
    "update": ("Update / upgrade sistem", "tinggi", "tanya"),
    "pengaturan": ("Mengubah pengaturan", "tinggi", "tanya"),
    "bangun": ("Membuat proyek/script/sistem", "tinggi", "tanya"),
    "mode": ("Mengubah mode online", "sedang", "tanya"),
    "web": ("Mengakses internet", "sedang", "tanya"),
    "suara": ("Mengucapkan jawaban", "sedang", "tanya"),
    "latar": ("Pekerja latar belakang", "sedang", "tanya"),
    "koneksi": ("Menghubungkan perangkat", "tinggi", "tanya"),
    "izin": ("Mengubah izin", "tinggi", "tanya"),
    "lampiran": ("Menyimpan lampiran chat", "tinggi", "tanya"),
    "pembelajaran": ("Menyimpan/melupakan pelajaran", "sedang", "tanya"),
    "dokumen": ("Menulis catatan, ringkasan, atau riset", "tinggi", "tanya"),
    "keamanan": ("Mengubah antivirus/adsblock", "tinggi", "tanya"),
    "penyamaran": ("Mengubah penyamaran/privasi lokal", "tinggi", "tanya"),
    "identitas": (
        "Mencari nomor, mengimpor kontak/log, atau konektor web",
        "tinggi",
        "tanya",
    ),
    "ruangkerja": (
        "Menjalankan Python/Java/C++/JSON/Termux/explorer",
        "tinggi",
        "tanya",
    ),
    "hakakses": (
        "Memeriksa root/UEFI/APK atau menjalankan perintah privileged",
        "tinggi",
        "tanya",
    ),
    "serbaguna": (
        "Membaca/menulis/mengunci/mengcompile/mengetes hasil kerja serbaguna",
        "tinggi",
        "tanya",
    ),
    "lainnya": ("Tindakan lain", "sedang", "tanya"),
}

KEPUTUSAN = {"izinkan", "selalu", "tolak"}


def tebak_aksi(prompt: str) -> str:
    """Petakan teks konfirmasi lama ke jenis izin baru."""
    t = str(prompt).lower()
    if "serbaguna" in t or "kunci file" in t or "compile final" in t or "pustaka" in t:
        return "serbaguna"
    if "perintah di workspace" in t or "jalankan perintah" in t:
        return "jalankan"
    if "perbarui" in t or "upgrade" in t or "update sistem" in t:
        return "update"
    if "file sensitif" in t or "file" in t:
        if "menulis" in t or "menambah" in t:
            return "tulis_file"
        if "mengedit" in t:
            return "edit_file"
        if "menghapus" in t:
            return "hapus_file"
        if any(
            kata in t
            for kata in ("membaca", "melihat", "memeriksa", "mencari", "menampilkan")
        ):
            return "baca_file"
    if "proyek" in t or "script" in t or "sistem" in t:
        return "bangun"
    return "lainnya"


class ManajerIzin:
    def __init__(self, path: Path | None = None, ketat: bool | None = None):
        self.path = Path(path) if path else DATA_DIR / "izin.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._kunci = threading.RLock()
        awal: dict[str, Any] = {
            "aktif": True,
            "ketat": False,
            "aturan": {k: v[2] for k, v in AKSI.items()},
            "riwayat": [],
            "menunggu": [],
        }
        self.state = baca_json(self.path, awal)
        for kunci, nilai in awal.items():
            self.state.setdefault(
                kunci, nilai if not isinstance(nilai, dict) else dict(nilai)
            )
        for kunci, (_label, _risiko, standar) in AKSI.items():
            self.state["aturan"].setdefault(kunci, standar)
        if ketat is not None:
            self.state["ketat"] = bool(ketat)
            self._simpan()
        self._acara: dict[str, tuple[threading.Event, list[bool]]] = {}
        # Di CLI tidak ada UI; callback ini meminta konfirmasi via terminal.
        self.interaktif: Any = None

    # ------------------------------------------------------------------
    def _simpan(self) -> None:
        simpan_json(self.path, self.state)

    @staticmethod
    def label(aksi: str) -> str:
        return AKSI.get(aksi, (aksi.replace("_", " ").capitalize(), "sedang", "tanya"))[
            0
        ]

    @staticmethod
    def risiko(aksi: str) -> str:
        return AKSI.get(aksi, ("", "sedang", "tanya"))[1]

    def daftar(self) -> str:
        with self._kunci:
            baris = [
                "🔐 Izin tindakan Monday",
                f"   Sistem izin: {'AKTIF' if self.state['aktif'] else 'MATI (semua diizinkan)'}",
                f"   Mode ketat: {'YA (semua tindakan ditanya)' if self.state['ketat'] else 'TIDAK (tindakan rendah otomatis)'}",
                "",
            ]
            for aksi, (label, risiko, _standar) in AKSI.items():
                aturan = self.state["aturan"].get(aksi, "tanya")
                baris.append(f"  {aksi:12} {label:32} [{risiko:6}] → {aturan}")
            pending = self.state["menunggu"]
            baris.append(f"\nMenunggu persetujuan: {len(pending)}")
            for item in pending:
                baris.append(f"  {item['id']} — {item['label']} ({item['perangkat']})")
            baris.append("\nUbah: `atur izin <aksi> selalu|tanya|tolak`, `izin`")
            return "\n".join(baris)

    def atur(self, aksi: str, nilai: str) -> str:
        aksi = aksi.strip().lower()
        nilai = nilai.strip().lower()
        if aksi not in AKSI:
            return f"Aksi '{aksi}' tidak dikenal. Ketik `izin` untuk daftar aksi."
        if nilai not in KEPUTUSAN:
            return "Gunakan: selalu, tanya, atau tolak."
        with self._kunci:
            self.state["aturan"][aksi] = nilai
            self._simpan()
        return f"✅ Izin {aksi} = {nilai}"

    def aktifkan(self, nilai: bool) -> str:
        with self._kunci:
            self.state["aktif"] = bool(nilai)
            self._simpan()
        return f"✅ Sistem izin {'dinyalakan' if nilai else 'dimatikan'}."

    def ketat(self, nilai: bool | None = None) -> bool | str:
        with self._kunci:
            if nilai is not None:
                self.state["ketat"] = bool(nilai)
                self._simpan()
            return bool(self.state["ketat"])

    # ------------------------------------------------------------------
    def minta(
        self,
        aksi: str,
        detail: str = "",
        perangkat: str = "laptop",
        timeout: int = 180,
    ) -> bool:
        """Minta izin. Memblokir sampai UI menjawab atau ``timeout`` habis."""
        aksi = aksi if aksi in AKSI else "status"
        with self._kunci:
            if not self.state["aktif"]:
                self._catat(aksi, detail, perangkat, "otomatis (izin mati)")
                return True
            aturan = self.state["aturan"].get(aksi, "tanya")
            if self.state["ketat"]:
                aturan = "tanya"
            if aturan == "selalu":
                self._catat(aksi, detail, perangkat, "otomatis (selalu)")
                return True
            if aturan == "tolak":
                self._catat(aksi, detail, perangkat, "ditolak (aturan)")
                return False

            identitas = "iz_" + uuid.uuid4().hex[:10]
            sinyal = threading.Event()
            hasil: list[bool] = []
            permintaan = {
                "id": identitas,
                "aksi": aksi,
                "label": self.label(aksi),
                "risiko": self.risiko(aksi),
                "detail": str(detail)[:600],
                "perangkat": str(perangkat)[:80],
                "waktu": time.time(),
            }
            self.state["menunggu"] = [
                item for item in self.state["menunggu"] if item.get("id") != identitas
            ]
            self.state["menunggu"].append(permintaan)
            # Daftarkan event dalam lock yang sama dengan permintaan masuk.
            # Kalau terpisah, UI bisa menjawab sebelum event ada.
            self._acara[identitas] = (sinyal, hasil)
            self._simpan()

        if self.interaktif is not None:
            try:
                setuju = bool(
                    self.interaktif(f"{permintaan['label']}: {detail} [y/N] ")
                )
            except Exception:
                setuju = False
            with self._kunci:
                self.state["menunggu"] = [
                    x for x in self.state["menunggu"] if x.get("id") != identitas
                ]
                self._catat(
                    aksi,
                    detail,
                    perangkat,
                    "interaktif: " + ("izinkan" if setuju else "tolak"),
                )
                self._simpan()
                pasangan = self._acara.pop(identitas, None)
                if pasangan:
                    _, hasil_interaktif = pasangan
                    hasil_interaktif.append(setuju)
            return setuju

        if not sinyal.wait(max(1, int(timeout))):
            with self._kunci:
                # putuskan() boleh menang tepat saat timeout habis. Cek hasil
                # lebih dulu supaya persetujuan yang sudah masuk tidak hilang.
                pasangan = self._acara.pop(identitas, None)
                jawaban = bool(pasangan[1][0]) if pasangan and pasangan[1] else False
                self.state["menunggu"] = [
                    item
                    for item in self.state["menunggu"]
                    if item.get("id") != identitas
                ]
                self._catat(
                    aksi,
                    detail,
                    perangkat,
                    "dijawab (tepat waktu)" if jawaban else "kedaluwarsa",
                )
                self._simpan()
            return jawaban
        with self._kunci:
            pasangan = self._acara.pop(identitas, None)
            jawaban = bool(pasangan[1][0]) if pasangan and pasangan[1] else False
        return jawaban

    def menunggu(self) -> list[dict[str, Any]]:
        with self._kunci:
            return [dict(item) for item in self.state["menunggu"]]

    def putuskan(
        self, identitas: str, keputusan: str, ingat: bool = False
    ) -> dict[str, Any]:
        keputusan = str(keputusan).strip().lower()
        if keputusan not in KEPUTUSAN:
            return {"ok": False, "error": "Keputusan harus izinkan/selalu/tolak."}
        with self._kunci:
            item = next(
                (x for x in self.state["menunggu"] if x.get("id") == identitas), None
            )
            if not item:
                return {
                    "ok": False,
                    "error": "Permintaan izin tidak ditemukan / sudah selesai.",
                }
            aksi = str(item.get("aksi", "status"))
            self.state["menunggu"] = [
                x for x in self.state["menunggu"] if x.get("id") != identitas
            ]
            if ingat or keputusan == "selalu":
                self.state["aturan"][aksi] = "selalu"
            self._catat(
                aksi,
                str(item.get("detail", "")),
                str(item.get("perangkat", "laptop")),
                keputusan + (" (diingat)" if ingat else ""),
            )
            self._simpan()
            # Jangan pop di sini: minta() yang akan mengonsumsi hasilnya.
            # Bila pop lebih dulu, timeout yang sedang berjalan bisa menganggap
            # keputusan hilang dan mengembalikan False.
            pasangan = self._acara.get(identitas)
            if pasangan:
                sinyal, hasil = pasangan
                hasil.append(keputusan in {"izinkan", "selalu"})
                sinyal.set()
            return {
                "ok": True,
                "id": identitas,
                "aksi": aksi,
                "keputusan": keputusan,
                "diingat": bool(ingat or keputusan == "selalu"),
            }

    def _catat(self, aksi: str, detail: str, perangkat: str, keputusan: str) -> None:
        self.state["riwayat"].append(
            {
                "waktu": time.time(),
                "aksi": aksi,
                "label": self.label(aksi),
                "detail": str(detail)[:300],
                "perangkat": str(perangkat)[:80],
                "keputusan": keputusan,
            }
        )
        self.state["riwayat"] = self.state["riwayat"][-200:]

    def riwayat(self, jumlah: int = 10) -> list[dict[str, Any]]:
        with self._kunci:
            return [dict(x) for x in self.state["riwayat"][-max(1, min(jumlah, 50)) :]]
