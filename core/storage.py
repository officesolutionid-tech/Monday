"""Penyimpanan lokal (JSON) untuk AI assisten.

Semua data disimpan di ~/.ai_assisten supaya tidak mengotori folder proyek.
Penulisan dilakukan secara atomik untuk menghindari file rusak.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

APP_DIR = Path.home() / ".ai_assisten"
DATA_DIR = APP_DIR / "data"
TUGAS_DIR = DATA_DIR / "tugas"
WORKSPACE = APP_DIR / "workspace"
DATA_FILE = DATA_DIR / "data.json"
CONFIG_FILE = DATA_DIR / "config.json"

DATA_AWAL: dict[str, Any] = {
    "tugas": [],
    "agenda": [],
    "catatan": [],
    "riwayat": [],
    "id_berikutnya": {"tugas": 1, "agenda": 1, "catatan": 1},
}

KONFIG_AWAL: dict[str, Any] = {
    "nama_pengguna": "kamu",
    "nama_assisten": "Monday",
    "warna": True,
    "maks_kalimat_ringkas": 5,
    "batas_jalankan_perintah": True,
    "mode_online": False,
    "api_url": "",
    "api_model": "",
    "timeout_online": 12,
    "akses_sistem": True,
    "konfirmasi_file_sensitif": True,
    "backup_edit": True,
    "suara_aktif": False,
    "suara_rate": 175,
    "suara_voice": "female",
    "suara_bahasa": "id-ID",
    "suara_timeout_dengar": 30,
    "timeout_perintah": 0,
    "konfirmasi_bangun": True,
    "latar_aktif": True,
    "latar_interval": 60,
    "sistem_ai_aktif": "",
}


def pastikan_folder() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    TUGAS_DIR.mkdir(parents=True, exist_ok=True)
    (TUGAS_DIR / "umum").mkdir(exist_ok=True)
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    (WORKSPACE / "catatan").mkdir(exist_ok=True)
    (WORKSPACE / "laporan").mkdir(exist_ok=True)
    (WORKSPACE / "dokumen").mkdir(exist_ok=True)


def slug_grup(nama: str) -> str:
    """Nama folder aman untuk grup tugas."""
    teks = re.sub(r"[^a-z0-9]+", "-", str(nama or "").strip().lower()).strip("-")
    return teks[:48] or "umum"


def simpan_tugas_grup(
    grup: str, tugas: list[dict[str, Any]], direktori: Path | None = None
) -> None:
    """Simpan satu grup tugas ke <direktori>/<grup>/tasks.json."""
    nama = slug_grup(grup)
    akar = Path(direktori) if direktori else TUGAS_DIR
    _tulis_json(akar / nama / "tasks.json", {"grup": nama, "tugas": tugas})


def muat_tugas_grup(grup: str, direktori: Path | None = None) -> list[dict[str, Any]]:
    nama = slug_grup(grup)
    akar = Path(direktori) if direktori else TUGAS_DIR
    data = _baca_json(akar / nama / "tasks.json", {"grup": nama, "tugas": []})
    return list(data.get("tugas", []))


def daftar_grup_tugas(direktori: Path | None = None) -> list[str]:
    akar = Path(direktori) if direktori else TUGAS_DIR
    if not akar.exists():
        return []
    return sorted(
        path.name
        for path in akar.iterdir()
        if path.is_dir() and (path / "tasks.json").exists()
    )


def migrasi_tugas(data: dict[str, Any]) -> dict[str, Any]:
    """Berikan grup pada tugas lama dan tulis file per grup sekali kali."""
    grup: dict[str, list[dict[str, Any]]] = {}
    for tugas in data.get("tugas", []):
        tugas.setdefault("grup", "umum")
        tugas.setdefault("terkait", [])
        grup.setdefault(tugas["grup"], []).append(tugas)
    for nama, daftar in grup.items():
        simpan_tugas_grup(nama, daftar)
    return data


def _tulis_json(path: Path, isi: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, sementara = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(isi, f, ensure_ascii=False, indent=2)
        os.replace(sementara, path)
    except Exception:
        try:
            os.unlink(sementara)
        except OSError:
            pass
        raise


def _baca_json(path: Path, bawaan: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        _tulis_json(path, bawaan)
        return dict(bawaan)
    try:
        dengan = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(dengan, dict):
            # Tambahkan kunci baru jika versi sebelumnya belum memilikinya.
            for kunci, nilai in bawaan.items():
                dengan.setdefault(
                    kunci, nilai if not isinstance(nilai, dict) else dict(nilai)
                )
            return dengan
    except (json.JSONDecodeError, OSError):
        pass
    _tulis_json(path, bawaan)
    return dict(bawaan)


def baca_json(path: Path, bawaan: dict[str, Any]) -> dict[str, Any]:
    """Baca JSON atomik dengan nilai bawaan (dipakai modul izin/perangkat/latar)."""
    return _baca_json(Path(path), bawaan)


def simpan_json(path: Path, isi: dict[str, Any]) -> None:
    """Tulis JSON secara atomik."""
    _tulis_json(Path(path), isi)


def muat_data() -> dict[str, Any]:
    pastikan_folder()
    data = _baca_json(DATA_FILE, DATA_AWAL)
    return migrasi_tugas(data)


def simpan_data(data: dict[str, Any]) -> None:
    _tulis_json(DATA_FILE, data)


def muat_konfigurasi() -> dict[str, Any]:
    pastikan_folder()
    return _baca_json(CONFIG_FILE, KONFIG_AWAL)


def simpan_konfigurasi(konfigurasi: dict[str, Any]) -> None:
    _tulis_json(CONFIG_FILE, konfigurasi)


def lokasi_data() -> str:
    return str(APP_DIR)


def lokasi_workspace() -> str:
    return str(WORKSPACE)
