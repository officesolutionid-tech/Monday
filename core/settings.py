"""Pengaturan assistant + environment variable yang tersimpan permanen."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .storage import DATA_DIR, simpan_json, simpan_konfigurasi

BOOL_BENAR = {"1", "true", "ya", "yes", "on", "aktif", "enable"}
BOOL_SALAH = {"0", "false", "tidak", "no", "off", "mati", "disable"}

# Var yang tidak boleh diubah lewat chat: bisa meracuni shell/LLM,
# mengarahkan endpoint API, atau mengganti lokasi data.
ENV_DILARANG = {
    "PATH",
    "HOME",
    "SHELL",
    "BASH_ENV",
    "ENV",
    "PYTHONPATH",
    "PYTHONHOME",
    "AI_ASSISTEN_BASE_URL",
    "AI_ASSISTEN_PROVIDER",
    "AI_ASSISTEN_MODEL",
}
ENV_AWAL_DILARANG = ("LD_", "DYLD_", "PYTHON")
NAMA_ENV = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

DEFINISI: dict[str, str] = {
    "nama_pengguna": "str",
    "nama_assisten": "str",
    "warna": "bool",
    "maks_kalimat_ringkas": "int",
    "timeout_online": "int",
    "timeout_perintah": "int",
    "mode_online": "bool",
    "akses_sistem": "bool",
    "konfirmasi_file_sensitif": "bool",
    "konfirmasi_bangun": "bool",
    "backup_edit": "bool",
    "suara_aktif": "bool",
    "suara_rate": "int",
    "suara_voice": "str",
    "suara_bahasa": "str",
    "suara_timeout_dengar": "int",
    "api_url": "str",
    "api_model": "str",
    "latar_aktif": "bool",
    "latar_interval": "int",
    "sistem_ai_aktif": "str",
}

PENJELASAN: dict[str, str] = {
    "akses_sistem": "izinkan baca/tulis di luar workspace",
    "konfirmasi_file_sensitif": "minta konfirmasi untuk path sensitif",
    "konfirmasi_bangun": "minta konfirmasi sebelum membuat script/prompt/aplikasi",
    "backup_edit": "buat file .bak sebelum mengedit",
    "mode_online": "jawab pakai AI/internet bila tersedia",
    "maks_kalimat_ringkas": "jumlah kalimat hasil ringkasan",
    "timeout_online": "batas waktu permintaan online (detik)",
    "timeout_perintah": "batas waktu shell (detik, 0 = tanpa batas)",
    "suara_aktif": "mic + jawaban suara di REPL",
    "suara_rate": "tempo bicara (kata/menit)",
    "suara_voice": "varian suara TTS",
    "suara_bahasa": "bahasa STT/TTS",
    "suara_timeout_dengar": "detik menunggu ucapan",
    "latar_aktif": "jalankan pekerja latar belakang (offline/online)",
    "latar_interval": "interval putaran latar (detik, 10–3600)",
    "sistem_ai_aktif": "sistem AI default: claude/deepseek/grok/meta/canva/kimi/qwen3/aipreneur/chatbot/video/summary/gemini/mistral/mermaid",
}


class Pengaturan:
    def __init__(self, konfigurasi: dict[str, Any], env_file: Path | None = None):
        self.konfigurasi = konfigurasi
        self.env_file = env_file or (DATA_DIR / "env.json")
        self.env_file.parent.mkdir(parents=True, exist_ok=True)
        self.env: dict[str, str] = self._muat_env()
        self._hidrasi_env()

    # ------------------------------------------------------------------
    def _hidrasi_env(self) -> None:
        """Aktifkan env tersimpan di proses baru tanpa menimpa env eksternal."""
        for nama, nilai in self.env.items():
            atas = str(nama).upper()
            if (
                not nama
                or not NAMA_ENV.fullmatch(nama)
                or atas in ENV_DILARANG
                or atas.startswith(ENV_AWAL_DILARANG)
            ):
                continue
            os.environ.setdefault(nama, nilai)

    def _muat_env(self) -> dict[str, str]:
        if not self.env_file.exists():
            return {}
        try:
            data = json.loads(self.env_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items()}
        except json.JSONDecodeError:
            try:
                self.env_file.rename(self.env_file.with_suffix(".json.rusak"))
            except OSError:
                pass
        except OSError:
            pass
        return {}

    def _simpan_env(self) -> None:
        simpan_json(self.env_file, self.env)

    @staticmethod
    def _nilai(mentah: str, jenis: str) -> Any:
        nilai = mentah.strip().strip('"').strip("'")
        if jenis == "bool":
            if nilai.lower() in BOOL_BENAR:
                return True
            if nilai.lower() in BOOL_SALAH:
                return False
            raise ValueError("Gunakan ya/tidak atau true/false.")
        if jenis == "int":
            try:
                return int(nilai)
            except ValueError as exc:
                raise ValueError("Nilai harus berupa bilangan bulat.") from exc
        return nilai

    # ------------------------------------------------------------------
    def daftar(self) -> str:
        baris = ["⚙️ Pengaturan assistant:"]
        for kunci, jenis in DEFINISI.items():
            nilai = self.konfigurasi.get(kunci, "-")
            keterangan = f" — {PENJELASAN[kunci]}" if kunci in PENJELASAN else ""
            baris.append(f"  {kunci} = {nilai} ({jenis}){keterangan}")
        baris.append("\nEnvironment variable tersimpan:")
        if self.env:
            for k, v in sorted(self.env.items()):
                rahasia = any(
                    t in k.upper() for t in ("KEY", "TOKEN", "PASS", "RAHASIA")
                )
                tampil = (v[:3] + "…" if len(v) > 3 else "…") if rahasia else v
                baris.append(f"  {k}={tampil}")
        else:
            baris.append("  (belum ada)")
        baris.append("\nUbah: `atur <kunci> <nilai>` | `atur env <NAMA> <nilai>`")
        return "\n".join(baris)

    def atur(self, kunci: str, nilai_mentah: str) -> str:
        kunci = kunci.lower().strip()
        if kunci not in DEFINISI:
            return (
                f"Kunci '{kunci}' tidak dikenal. Kunci tersedia: {', '.join(DEFINISI)}."
            )
        try:
            nilai = self._nilai(nilai_mentah, DEFINISI[kunci])
        except ValueError as e:
            return f"⚠️ {e}"
        if kunci == "maks_kalimat_ringkas" and not 1 <= nilai <= 30:
            return "⚠️ maks_kalimat_ringkas harus antara 1 dan 30."
        if kunci == "timeout_online" and not 1 <= nilai <= 300:
            return "⚠️ timeout_online harus antara 1 dan 300 detik."
        if kunci == "latar_interval" and not 10 <= nilai <= 3600:
            return "⚠️ latar_interval harus antara 10 dan 3600 detik."
        if kunci == "timeout_perintah" and not 0 <= nilai <= 86400:
            return "⚠️ timeout_perintah harus 0 (tanpa batas) sampai 86400 detik."
        if kunci == "suara_rate" and not 50 <= nilai <= 300:
            return "⚠️ suara_rate harus antara 50 dan 300 kata/menit."
        if kunci == "suara_timeout_dengar" and not 1 <= nilai <= 120:
            return "⚠️ suara_timeout_dengar harus antara 1 dan 120 detik."
        self.konfigurasi[kunci] = nilai
        simpan_konfigurasi(self.konfigurasi)
        if kunci == "nama_pengguna":
            self.env["USER_NAME"] = str(nilai)
            self._simpan_env()
        return f"✅ {kunci} = {nilai}"

    def env_set(self, nama: str, nilai: str) -> str:
        nama = nama.strip()
        if not nama or not NAMA_ENV.fullmatch(nama):
            return (
                "⚠️ Nama env var harus diawali huruf/underscore dan hanya berisi "
                "huruf, angka, underscore."
            )
        atas = nama.upper()
        if atas in ENV_DILARANG or atas.startswith(ENV_AWAL_DILARANG):
            return f"⚠️ Env var '{nama}' dilindungi dan tidak bisa diubah dari chat."
        nilai = nilai.strip().strip('"').strip("'")
        self.env[nama] = nilai
        os.environ[nama] = nilai
        self._simpan_env()
        return f"✅ env {nama} = {nilai} (juga aktif di sesi ini)"

    def env_hapus(self, nama: str) -> str:
        nama = nama.strip()
        if nama not in self.env:
            return f"Env var '{nama}' tidak tersimpan."
        del self.env[nama]
        os.environ.pop(nama, None)
        self._simpan_env()
        return f"✅ env {nama} dihapus"

    def env_dict(self) -> dict[str, str]:
        return dict(self.env)
