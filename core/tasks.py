"""Manajer tugas, agenda, catatan, dan riwayat percakapan."""

from __future__ import annotations

import re
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from . import storage, waktu

URUTAN_PRIORITAS = {"tinggi": 0, "sedang": 1, "rendah": 2}


def _kata(teks: str) -> set[str]:
    return {
        item for item in re.findall(r"[a-z0-9]+", str(teks).lower()) if len(item) > 2
    }


class ManajerTugas:
    def __init__(
        self, data: dict[str, Any], simpan: callable, data_dir: Path | str | None = None
    ):
        self.data = data
        self._simpan = simpan
        self.data_dir = Path(data_dir) if data_dir else None
        if self.data_dir is not None:
            self.data_dir.mkdir(parents=True, exist_ok=True)
        self._kunci = threading.RLock()

    def _simpan_perubahan(self) -> None:
        self._simpan(self.data)
        self._simpan_grup()

    def _simpan_grup(self) -> None:
        """Cerminkan tugas ke folder per grup tanpa menggabungkan isinya."""
        if self.data_dir is None:
            return
        grup: dict[str, list[dict[str, Any]]] = {}
        for tugas in self.data.get("tugas", []):
            grup.setdefault(tugas.get("grup", "umum"), []).append(tugas)
        for nama, daftar in grup.items():
            storage.simpan_tugas_grup(nama, daftar, self.data_dir)
        for path in self.data_dir.iterdir():
            if path.is_dir() and path.name not in grup:
                berkas = path / "tasks.json"
                if berkas.exists():
                    berkas.unlink()

    def _terkaitkan(self, tugas: dict[str, Any]) -> None:
        """Tautkan tugas yang berkaitan, tapi jangan pernah gabungkan judulnya."""
        identitas = tugas.get("id")
        for lain in self.data.get("tugas", []):
            if lain is tugas:
                continue
            lain["terkait"] = [
                item for item in lain.get("terkait", []) if item != identitas
            ]
        kata = _kata(tugas.get("judul", "")) | _kata(tugas.get("keterangan", ""))
        tugas["terkait"] = []
        if not kata:
            return
        for lain in self.data.get("tugas", []):
            if lain is tugas or lain.get("grup") != tugas.get("grup"):
                continue
            if kata & (
                _kata(lain.get("judul", "")) | _kata(lain.get("keterangan", ""))
            ):
                tugas["terkait"].append(lain["id"])
                lain.setdefault("terkait", []).append(identitas)
        tugas["terkait"] = sorted(set(tugas["terkait"]))[:5]

    def _id_baru(self, kunci: str) -> int:
        ids = self.data.setdefault("id_berikutnya", {})
        nilai = int(ids.get(kunci, 1))
        ids[kunci] = nilai + 1
        return nilai

    # ---------- Tugas ----------
    def tambah_tugas(
        self,
        judul: str,
        tenggat: date | str | None = None,
        prioritas: str = "sedang",
        keterangan: str = "",
        grup: str = "umum",
    ) -> dict[str, Any]:
        prioritas = (
            prioritas.lower() if prioritas.lower() in URUTAN_PRIORITAS else "sedang"
        )
        with self._kunci:
            tugas = {
                "id": self._id_baru("tugas"),
                "judul": judul.strip(),
                "prioritas": prioritas,
                "status": "todo",
                "tenggat": str(tenggat) if tenggat else "",
                "keterangan": keterangan.strip(),
                "grup": storage.slug_grup(grup),
                "terkait": [],
                "dibuat": datetime.now().isoformat(timespec="seconds"),
            }
            self.data["tugas"].append(tugas)
            self._terkaitkan(tugas)
            self._simpan_perubahan()
            return tugas

    def daftar_tugas(self, status: str = "", grup: str = "") -> list[dict[str, Any]]:
        items = self.data.get("tugas", [])
        if status:
            items = [t for t in items if t.get("status") == status]
        if grup:
            nama = storage.slug_grup(grup)
            items = [t for t in items if t.get("grup", "umum") == nama]
        return sorted(
            items,
            key=lambda t: (
                t.get("status") == "done",
                URUTAN_PRIORITAS.get(t.get("prioritas", "sedang"), 1),
                t.get("tenggat") or "9999-99-99",
                t.get("id", 0),
            ),
        )

    def _cari_tugas(self, identitas: str) -> dict[str, Any] | None:
        angka = re.findall(r"\d+", str(identitas))
        if angka:
            target = int(angka[0])
            return next((t for t in self.data["tugas"] if t["id"] == target), None)
        return None

    def pindah_tugas(self, identitas: str, grup: str) -> dict[str, Any] | None:
        with self._kunci:
            tugas = self._cari_tugas(identitas)
            if not tugas:
                return None
            tugas["grup"] = storage.slug_grup(grup)
            self._terkaitkan(tugas)
            self._simpan_perubahan()
            return tugas

    def selesaikan_tugas(self, identitas: str) -> dict[str, Any] | None:
        with self._kunci:
            tugas = self._cari_tugas(identitas)
            if not tugas:
                return None
            tugas["status"] = "done"
            tugas["selesai"] = datetime.now().isoformat(timespec="seconds")
            self._simpan_perubahan()
            return tugas

    def hapus_tugas(self, identitas: str) -> dict[str, Any] | None:
        with self._kunci:
            tugas = self._cari_tugas(identitas)
            if not tugas:
                return None
            self.data["tugas"].remove(tugas)
            self._simpan_perubahan()
            return tugas

    def edit_tugas(self, identitas: str, **perubahan: Any) -> dict[str, Any] | None:
        with self._kunci:
            tugas = self._cari_tugas(identitas)
            if not tugas:
                return None
            for kunci, nilai in perubahan.items():
                if nilai not in (None, "") and kunci in tugas:
                    tugas[kunci] = nilai
            if any(kunci in perubahan for kunci in ("judul", "keterangan", "grup")):
                self._terkaitkan(tugas)
            self._simpan_perubahan()
            return tugas

    # ---------- Agenda ----------
    def tambah_agenda(
        self,
        kegiatan: str,
        tanggal: date | str | None = None,
        jam: str = "",
        keterangan: str = "",
    ) -> dict[str, Any]:
        tanggal = tanggal or waktu.hari_ini()
        item = {
            "id": self._id_baru("agenda"),
            "kegiatan": kegiatan.strip(),
            "tanggal": str(tanggal),
            "jam": jam,
            "status": "todo",
            "keterangan": keterangan.strip(),
            "dibuat": datetime.now().isoformat(timespec="seconds"),
        }
        self.data["agenda"].append(item)
        self._simpan_perubahan()
        return item

    def daftar_agenda(self, hanya_tanggal: str = "") -> list[dict[str, Any]]:
        items = self.data.get("agenda", [])
        if hanya_tanggal:
            items = [a for a in items if a.get("tanggal") == hanya_tanggal]
        return sorted(
            items,
            key=lambda a: (a.get("tanggal", ""), a.get("jam") or "99:99", a["id"]),
        )

    def agenda_terdekat(self, hari: int = 7) -> list[dict[str, Any]]:
        batas = (datetime.now().date() + timedelta(days=hari)).isoformat()
        hari_ini = datetime.now().date().isoformat()
        return [
            a for a in self.daftar_agenda() if hari_ini <= a.get("tanggal", "") <= batas
        ]

    def _cari_agenda(self, identitas: str) -> dict[str, Any] | None:
        angka = re.findall(r"\d+", str(identitas))
        if angka:
            target = int(angka[0])
            return next((a for a in self.data["agenda"] if a["id"] == target), None)
        return None

    def selesaikan_agenda(self, identitas: str) -> dict[str, Any] | None:
        item = self._cari_agenda(identitas)
        if not item:
            return None
        item["status"] = "done"
        self._simpan_perubahan()
        return item

    def edit_agenda(self, identitas: str, **perubahan: Any) -> dict[str, Any] | None:
        item = self._cari_agenda(identitas)
        if not item:
            return None
        for kunci, nilai in perubahan.items():
            if nilai not in (None, "") and kunci in item:
                item[kunci] = nilai
        self._simpan_perubahan()
        return item

    def hapus_agenda(self, identitas: str) -> dict[str, Any] | None:
        item = self._cari_agenda(identitas)
        if not item:
            return None
        self.data["agenda"].remove(item)
        self._simpan_perubahan()
        return item

    # ---------- Catatan ----------
    def tambah_catatan(self, judul: str, isi: str, tags: str = "") -> dict[str, Any]:
        catatan = {
            "id": self._id_baru("catatan"),
            "judul": judul.strip(),
            "isi": isi.strip(),
            "tags": [t.strip() for t in re.split(r"[,;]", tags) if t.strip()],
            "dibuat": datetime.now().isoformat(timespec="seconds"),
        }
        self.data["catatan"].append(catatan)
        self._simpan_perubahan()
        return catatan

    def daftar_catatan(self) -> list[dict[str, Any]]:
        return sorted(self.data.get("catatan", []), key=lambda c: c["id"], reverse=True)

    def _cari_catatan(self, identitas: str) -> dict[str, Any] | None:
        angka = re.findall(r"\d+", str(identitas))
        if angka:
            target = int(angka[0])
            return next((c for c in self.data["catatan"] if c["id"] == target), None)
        return None

    def baca_catatan(self, identitas: str) -> dict[str, Any] | None:
        return self._cari_catatan(identitas)

    def hapus_catatan(self, identitas: str) -> dict[str, Any] | None:
        catatan = self._cari_catatan(identitas)
        if not catatan:
            return None
        self.data["catatan"].remove(catatan)
        self._simpan_perubahan()
        return catatan

    # ---------- Pencarian & riwayat ----------
    def cari(self, query: str) -> list[tuple[str, int, str]]:
        q = query.lower()
        hasil: list[tuple[str, int, str]] = []
        for t in self.data.get("tugas", []):
            if q in t["judul"].lower() or q in t.get("keterangan", "").lower():
                hasil.append(("tugas", t["id"], t["judul"]))
        for a in self.data.get("agenda", []):
            if q in a["kegiatan"].lower() or q in a.get("keterangan", "").lower():
                hasil.append(("agenda", a["id"], f'{a["kegiatan"]} ({a["tanggal"]})'))
        for c in self.data.get("catatan", []):
            if q in c["judul"].lower() or q in c["isi"].lower():
                hasil.append(("catatan", c["id"], c["judul"]))
        return hasil

    def simpan_riwayat(self, peran: str, teks: str) -> None:
        riwayat = self.data.setdefault("riwayat", [])
        riwayat.append(
            {
                "peran": peran,
                "teks": teks,
                "waktu": datetime.now().isoformat(timespec="seconds"),
            }
        )
        if len(riwayat) > 300:
            del riwayat[: len(riwayat) - 300]
        self._simpan_perubahan()

    def riwayat(self, jumlah: int = 10) -> list[dict[str, Any]]:
        return self.data.get("riwayat", [])[-jumlah:]

    def statistik(self) -> dict[str, int]:
        tugas = self.data.get("tugas", [])
        return {
            "tugas": len(tugas),
            "tugas_selesai": sum(1 for t in tugas if t.get("status") == "done"),
            "grup": len({t.get("grup", "umum") for t in tugas}),
            "agenda": len(self.data.get("agenda", [])),
            "catatan": len(self.data.get("catatan", [])),
        }
