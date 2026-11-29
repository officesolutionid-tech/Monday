"""Ekosistem Monday: konektor aplikasi lain, prompt, pengembangan, simpan/hapus.

Semua aksi yang mengubah keadaan melewati konfirmasi. File hasil selalu nyata
dan berada di ``~/.ai_assisten/workspace/ekosistem``; state ringkas ada di
``~/.ai_assisten/data/ekosistem.json``. Tidak ada API key yang dibutuhkan.
"""

from __future__ import annotations

import json
import re
import shutil
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import storage

VERSI_EKOSISTEM = "0.4.0"
JENIS_KONEKTOR = ("file", "http")
JENIS_FIELD = {
    "text": "str",
    "string": "str",
    "teks": "str",
    "number": "float",
    "angka": "float",
    "int": "int",
    "integer": "int",
    "bool": "bool",
    "boolean": "bool",
}


class Ekosistem:
    def __init__(
        self,
        workspace: Path,
        konfirmasi: Callable[[str], bool],
        *,
        izin: Any = None,
        pengaturan: Any = None,
        alat: Any = None,
    ) -> None:
        self.workspace = Path(workspace)
        self.akar = self.workspace / "ekosistem"
        self.konfirmasi = konfirmasi
        self.izin = izin
        self.pengaturan = pengaturan
        self.alat = alat
        self.berkas = storage.DATA_DIR / "ekosistem.json"
        for sub in (
            "konektor",
            "inbox",
            "prompts",
            "prompts/hasil",
            "data",
            "sistem",
            "snapshot",
        ):
            (self.akar / sub).mkdir(parents=True, exist_ok=True)
        self.state = self._muat()

    # ------------------------------------------------------------------
    # State & izin
    # ------------------------------------------------------------------
    def _muat(self) -> dict[str, Any]:
        bawaan: dict[str, Any] = {
            "versi": 1,
            "ekosistem": VERSI_EKOSISTEM,
            "konektor": {},
            "prompt": {},
            "data": {},
            "sistem": {},
            "riwayat": [],
            "terakhir_simpan": "",
        }
        if not self.berkas.exists():
            return bawaan
        try:
            isi = json.loads(self.berkas.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return bawaan
        for kunci, nilai in bawaan.items():
            isi.setdefault(kunci, nilai)
        return isi

    def _simpan(self) -> None:
        storage.simpan_json(self.berkas, self.state)

    def _setuju(self, aksi: str, detail: str) -> bool:
        if self.izin is not None and hasattr(self.izin, "minta"):
            return bool(self.izin.minta(aksi, detail, perangkat="laptop"))
        return bool(self.konfirmasi(detail))

    def _catat(self, aksi: str, detail: str) -> None:
        self.state["riwayat"].append(
            {
                "waktu": datetime.now().isoformat(timespec="seconds"),
                "aksi": aksi,
                "detail": detail,
            }
        )
        self.state["riwayat"] = self.state["riwayat"][-100:]
        self._simpan()

    @staticmethod
    def slug(teks: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", str(teks).lower()).strip("_")[:40] or "item"

    @staticmethod
    def _waktu() -> str:
        return datetime.now().strftime("%Y%m%d-%H%M%S")

    def _tulis(self, relasi: str, isi: str) -> Path:
        target = (self.akar / relasi).resolve()
        if not str(target).startswith(str(self.akar.resolve())):
            raise ValueError("Path di luar folder ekosistem ditolak.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(isi, encoding="utf-8")
        return target

    # ------------------------------------------------------------------
    # Konektor aplikasi lain
    # ------------------------------------------------------------------
    def konektor_tambah(self, nama: str, jenis: str, target: str) -> str:
        kunci = self.slug(nama)
        jenis = jenis.lower().strip()
        if jenis not in JENIS_KONEKTOR:
            return f"Jenis konektor '{jenis}' tidak dikenal. Pilih: {', '.join(JENIS_KONEKTOR)}."
        if not target.strip():
            return "Target konektor kosong."
        if not self._setuju(
            "konektor_tambah",
            f"Daftarkan konektor '{nama}' ({jenis} → {target}) ke sistem Monday? [y/N] ",
        ):
            return "Dibatalkan — konektor tidak didaftarkan."
        info = {
            "nama": nama.strip(),
            "jenis": jenis,
            "target": target.strip(),
            "aktif": True,
            "dibuat": datetime.now().isoformat(timespec="seconds"),
        }
        self.state["konektor"][kunci] = info
        self._simpan()
        berkas = self._tulis(
            f"konektor/{kunci}.json",
            json.dumps(info, indent=2, ensure_ascii=False) + "\n",
        )
        self._catat("konektor_tambah", f"{nama} ({jenis})")
        return f"🔌 Konektor **{nama}** terdaftar ({jenis}). Konfigurasi: {berkas}"

    def konektor_hapus(self, nama: str) -> str:
        kunci = self.slug(nama)
        if kunci not in self.state["konektor"]:
            return f"Konektor '{nama}' tidak ditemukan."
        if not self._setuju("konektor_hapus", f"Cabut konektor '{nama}'? [y/N] "):
            return "Dibatalkan — konektor tidak dihapus."
        del self.state["konektor"][kunci]
        self._simpan()
        berkas = self.akar / "konektor" / f"{kunci}.json"
        if berkas.exists():
            berkas.unlink()
        self._catat("konektor_hapus", nama)
        return f"🗑️ Konektor '{nama}' dicabut."

    def konektor_daftar(self) -> str:
        if not self.state["konektor"]:
            return "Belum ada konektor. Contoh: `hubungkan aplikasi kasir file /tmp/kasir-inbox`"
        baris = ["🔌 Konektor terdaftar:"]
        for kunci, info in self.state["konektor"].items():
            baris.append(
                f"  - {info['nama']} [{kunci}] · {info['jenis']} → {info['target']} · "
                f"{'aktif' if info.get('aktif') else 'mati'}"
            )
        return "\n".join(baris)

    def konektor_kirim(self, nama: str, pesan: str) -> str:
        kunci = self.slug(nama)
        info = self.state["konektor"].get(kunci)
        if info is None:
            return f"Konektor '{nama}' tidak ditemukan."
        if not pesan.strip():
            return "Pesan kosong."
        if not self._setuju(
            "konektor_kirim",
            f"Kirim pesan ke konektor '{info['nama']}' ({info['jenis']})? [y/N] ",
        ):
            return "Dibatalkan — pesan tidak dikirim."
        muat = {
            "dari": "Monday",
            "waktu": datetime.now().isoformat(timespec="seconds"),
            "konektor": info["nama"],
            "pesan": pesan.strip(),
        }
        if info["jenis"] == "file":
            berkas = self._tulis(
                f"inbox/{kunci}-{self._waktu()}.json",
                json.dumps(muat, indent=2, ensure_ascii=False) + "\n",
            )
            self._catat("konektor_kirim", f"{info['nama']} → {berkas.name}")
            return f"📤 Pesan ditulis untuk aplikasi lain: {berkas}"
        token = ""
        if self.pengaturan is not None:
            token = ""
            if self.pengaturan is not None and hasattr(self.pengaturan, "env_dict"):
                token = str(self.pengaturan.env_dict().get("MONDAY_TOKEN", ""))
        data = json.dumps(muat).encode("utf-8")
        permintaan = urllib.request.Request(
            info["target"],
            data=data,
            headers={"Content-Type": "application/json", "X-Monday-Token": token},
            method="POST",
        )
        try:
            with urllib.request.urlopen(permintaan, timeout=10) as respons:
                isi = respons.read(400).decode("utf-8", "replace")
                status = respons.status
        except (urllib.error.URLError, OSError, ValueError) as e:
            return f"⚠️ Gagal mengirim ke '{info['nama']}': {e}"
        self._catat("konektor_kirim", f"{info['nama']} → HTTP {status}")
        return f"📤 Terkirim ke '{info['nama']}' (HTTP {status}): {isi[:200]}"

    # ------------------------------------------------------------------
    # Penulis prompt CLI
    # ------------------------------------------------------------------
    def prompt_tulis(self, nama: str, isi: str) -> str:
        kunci = self.slug(nama)
        if not isi.strip():
            return "Isi prompt kosong."
        if not self._setuju(
            "prompt_tulis", f"Simpan prompt '{nama}' ke workspace? [y/N] "
        ):
            return "Dibatalkan — prompt tidak disimpan."
        isi_lengkap = isi.strip() + "\n"
        if "{{tugas}}" not in isi_lengkap:
            isi_lengkap += "\n## Tugas\n\n{{tugas}}\n"
        berkas = self._tulis(f"prompts/{kunci}.md", isi_lengkap)
        self.state["prompt"][kunci] = {
            "nama": nama.strip(),
            "berkas": f"prompts/{kunci}.md",
            "dibuat": datetime.now().isoformat(timespec="seconds"),
        }
        self._simpan()
        self._catat("prompt_tulis", nama)
        return f"✍️ Prompt **{nama}** disimpan: {berkas}\nGunakan: `pakai prompt {nama} <tugas>`"

    def prompt_daftar(self) -> str:
        if not self.state["prompt"]:
            return "Belum ada prompt. Contoh: `tulis prompt reviewer kode: ...`"
        return "📝 Prompt tersimpan:\n" + "\n".join(
            f"  - {v['nama']} [{k}]" for k, v in self.state["prompt"].items()
        )

    def prompt_pakai(self, nama: str, tugas: str = "", konteks: str = "") -> str:
        if not tugas.strip():
            # "pakai prompt demo reviewer modul pembayaran" → nama "demo reviewer",
            # sisa kalimat menjadi tugas. Cocokkan prefix terpanjang yang tersimpan.
            ucapan = " ".join(nama.strip().lower().split())
            calon = [
                info
                for info in self.state["prompt"].values()
                if ucapan.startswith(" ".join(info["nama"].strip().lower().split()))
            ]
            if calon:
                paling_panjang = max(calon, key=lambda info: len(info["nama"].strip()))
                pola = r"^\s*" + re.escape(paling_panjang["nama"].strip()) + r"\s*"
                tugas = re.sub(pola, "", nama.strip(), flags=re.I).strip()
                nama = paling_panjang["nama"]
        kunci = self.slug(nama)
        info = self.state["prompt"].get(kunci)
        if info is None:
            return f"Prompt '{nama}' tidak ditemukan."
        sumber = self.akar / info["berkas"]
        if not sumber.exists():
            return f"File prompt '{info['berkas']}' hilang."
        isi = sumber.read_text(encoding="utf-8")
        isi = isi.replace("{{tugas}}", tugas.strip() or "(tugas belum diisi)")
        isi = isi.replace("{{konteks}}", konteks.strip() or "-")
        if not self._setuju(
            "prompt_pakai",
            f"Isi prompt '{nama}' dengan tugas tersebut dan simpan hasilnya? [y/N] ",
        ):
            return "Dibatalkan — hasil prompt tidak ditulis."
        berkas = self._tulis(
            f"prompts/hasil/{kunci}-{self._waktu()}.md", isi.rstrip() + "\n"
        )
        self._catat("prompt_pakai", f"{nama}: {tugas[:60]}")
        return f"🧾 Prompt terisi dan tersimpan: {berkas}\n\n{isi[:1200]}"

    def prompt_hapus(self, nama: str) -> str:
        kunci = self.slug(nama)
        info = self.state["prompt"].pop(kunci, None)
        if info is None:
            return f"Prompt '{nama}' tidak ditemukan."
        if not self._setuju("prompt_hapus", f"Hapus prompt '{nama}'? [y/N] "):
            self.state["prompt"][kunci] = info
            return "Dibatalkan — prompt tidak dihapus."
        self._simpan()
        berkas = self.akar / info["berkas"]
        if berkas.exists():
            berkas.unlink()
        self._catat("prompt_hapus", nama)
        return f"🗑️ Prompt '{nama}' dihapus."

    # ------------------------------------------------------------------
    # Pengembangan data & sistem dengan konfirmasi
    # ------------------------------------------------------------------
    def _field(self, teks: str) -> dict[str, str]:
        hasil: dict[str, str] = {}
        for bagian in re.split(r"[,;]", teks or ""):
            if ":" not in bagian:
                continue
            nama, jenis = bagian.split(":", 1)
            nama = self.slug(nama)
            jenis = jenis.strip().lower()
            if nama:
                hasil[nama] = JENIS_FIELD.get(jenis, "str")
        if not hasil:
            hasil = {"nama": "str", "catatan": "str"}
        return hasil

    def data_rancang(self, nama: str, field: str, pratinjau: bool = False) -> str:
        kunci = self.slug(nama)
        kolom = self._field(field)
        dasar = f"data/{kunci}"
        schema = {
            "nama": nama.strip(),
            "grup": kunci,
            "versi": 1,
            "field": kolom,
            "dibuat": datetime.now().isoformat(timespec="seconds"),
        }
        contoh = {
            k: ("contoh " + k if v == "str" else 0 if v in {"int", "float"} else False)
            for k, v in kolom.items()
        }
        pengelola = self._pengelola_data(kunci, kolom)
        rencana = [
            f"{dasar}/schema.json",
            f"{dasar}/contoh.json",
            f"{dasar}/kelola.py",
            f"{dasar}/README.md",
        ]
        if pratinjau:
            return "🔍 Pratinjau — tidak ada file yang ditulis.\n" + "\n".join(
                f"  - {p}" for p in rencana
            )
        bentrokan = [p for p in rencana if (self.akar / p).exists()]
        if not self._setuju(
            "data_rancang",
            f"Buat struktur data '{nama}' ({len(rencana)} file"
            + (f", {len(bentrokan)} akan ditimpa" if bentrokan else "")
            + ")? [y/N] ",
        ):
            return "Dibatalkan — tidak ada file data yang dibuat."
        self._tulis(
            f"{dasar}/schema.json",
            json.dumps(schema, indent=2, ensure_ascii=False) + "\n",
        )
        self._tulis(
            f"{dasar}/contoh.json",
            json.dumps(contoh, indent=2, ensure_ascii=False) + "\n",
        )
        self._tulis(f"{dasar}/kelola.py", pengelola)
        self._tulis(
            f"{dasar}/README.md",
            f"# Data {nama}\n\nDibuat oleh Monday dengan konfirmasi.\n\n"
            f"Field: {', '.join(f'{k} ({v})' for k, v in kolom.items())}.\n\n"
            '```bash\npython3 kelola.py tambah \'{"nama": "contoh"}\'\npython3 kelola.py lihat\n```\n',
        )
        self.state["data"][kunci] = {"nama": nama.strip(), "field": kolom}
        self._simpan()
        self._catat("data_rancang", nama)
        return (
            "🗂️ Struktur data **"
            + nama
            + "** dibuat:\n"
            + "\n".join(f"  - {self.akar / p}" for p in rencana)
        )

    @staticmethod
    def _pengelola_data(kunci: str, kolom: dict[str, str]) -> str:
        {
            k: ("contoh" if v == "str" else 0 if v in {"int", "float"} else False)
            for k, v in kolom.items()
        }
        return f'''#!/usr/bin/env python3
"""CRUD lokal untuk grup data '{kunci}' — dibuat oleh Monday."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BERKAS = Path(__file__).with_name("data.json")


def muat() -> list[dict]:
    return json.loads(BERKAS.read_text(encoding="utf-8")) if BERKAS.exists() else []


def simpan(isi: list[dict]) -> None:
    BERKAS.write_text(json.dumps(isi, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8")


def main() -> None:
    aksi = sys.argv[1] if len(sys.argv) > 1 else "lihat"
    isi = muat()
    if aksi == "tambah" and len(sys.argv) > 2:
        isi.append(json.loads(sys.argv[2])); simpan(isi); print("✅ disimpan")
    elif aksi == "lihat":
        print(json.dumps(isi, indent=2, ensure_ascii=False))
    elif aksi == "hapus" and len(sys.argv) > 2:
        indeks = int(sys.argv[2])
        if 0 <= indeks < len(isi):
            isi.pop(indeks); simpan(isi); print("🗑️ dihapus")
        else:
            print("Indeks tidak ada")
    else:
        print("Pakai: tambah <json> | lihat | hapus <indeks>")


if __name__ == "__main__":
    main()
'''

    def sistem_rancang(self, nama: str, modul: str, pratinjau: bool = False) -> str:
        kunci = self.slug(nama)
        daftar = [m.strip() for m in re.split(r"[,;]", modul) if m.strip()] or ["utama"]
        dasar = f"sistem/{kunci}"
        rencana = [f"{dasar}/README.md", f"{dasar}/config.json", f"{dasar}/jalankan.py"]
        if pratinjau:
            return "🔍 Pratinjau — tidak ada file yang ditulis.\n" + "\n".join(
                f"  - {p}" for p in rencana
            )
        if not self._setuju(
            "sistem_rancang",
            f"Bangun kerangka sistem '{nama}' ({len(rencana)} file)? [y/N] ",
        ):
            return "Dibatalkan — sistem tidak dibangun."
        konfigurasi = {
            "nama": nama.strip(),
            "versi": "0.1.0",
            "modul": daftar,
            "ekosistem": VERSI_EKOSISTEM,
        }
        self._tulis(
            f"{dasar}/README.md",
            f"# Sistem {nama}\n\nDibuat oleh Monday dari perintah dengan konfirmasi.\n\n"
            f"Modul: {', '.join(daftar)}.\n\nJalankan: `python3 jalankan.py status`\n",
        )
        self._tulis(
            f"{dasar}/config.json",
            json.dumps(konfigurasi, indent=2, ensure_ascii=False) + "\n",
        )
        self._tulis(
            f"{dasar}/jalankan.py",
            f'''#!/usr/bin/env python3
"""Kerangka sistem {nama} — semua keluaran berupa file nyata."""

from __future__ import annotations

import json
from pathlib import Path

DIR = Path(__file__).resolve().parent
KONFIG = json.loads((DIR / "config.json").read_text(encoding="utf-8"))


def main() -> None:
    perintah = "status"
    import sys
    if len(sys.argv) > 1:
        perintah = sys.argv[1]
    hasil = DIR / "hasil"
    hasil.mkdir(exist_ok=True)
    berkas = hasil / f"{{perintah}}-{{len(list(hasil.glob('*.json'))) + 1}}.json"
    berkas.write_text(json.dumps({{"perintah": perintah, "status": "siap", "modul": KONFIG["modul"]}}, indent=2), encoding="utf-8")
    print(f"✅ {{berkas}}")


if __name__ == "__main__":
    main()
''',
        )
        self.state["sistem"][kunci] = {"nama": nama.strip(), "modul": daftar}
        self._simpan()
        self._catat("sistem_rancang", nama)
        return (
            "🏗️ Sistem **"
            + nama
            + "** dibuat:\n"
            + "\n".join(f"  - {self.akar / p}" for p in rencana)
        )

    def data_hapus(self, nama: str) -> str:
        return self._hapus_folder("data", nama)

    def sistem_hapus(self, nama: str) -> str:
        return self._hapus_folder("sistem", nama)

    def _hapus_folder(self, kategori: str, nama: str) -> str:
        kunci = self.slug(nama)
        info = self.state[kategori].pop(kunci, None)
        if info is None:
            return f"{kategori} '{nama}' tidak ditemukan."
        if not self._setuju(
            "hapus", f"Hapus {kategori} '{nama}' beserta file di dalamnya? [y/N] "
        ):
            self.state[kategori][kunci] = info
            return "Dibatalkan — tidak ada yang dihapus."
        self._simpan()
        folder = self.akar / kategori / kunci
        if folder.exists():
            shutil.rmtree(folder)
        self._catat("hapus", f"{kategori}/{nama}")
        return f"🗑️ {kategori} '{nama}' dihapus."

    # ------------------------------------------------------------------
    # Simpan, versi, dan status
    # ------------------------------------------------------------------
    def simpan(self, label: str = "") -> str:
        daftar = [
            str(p.relative_to(self.akar))
            for p in sorted(self.akar.rglob("*"))
            if p.is_file()
        ]
        snapshot = {
            "waktu": datetime.now().isoformat(timespec="seconds"),
            "label": label.strip() or "simpan manual",
            "ekosistem": VERSI_EKOSISTEM,
            "state": self.state,
            "file": daftar,
        }
        berkas = self._tulis(
            f"snapshot/{self._waktu()}.json",
            json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n",
        )
        self.state["terakhir_simpan"] = str(berkas)
        self._simpan()
        return f"💾 Simpanan dibuat: {berkas}\n{len(daftar)} file tercatat."

    def status(self) -> str:
        return (
            f"⚙️ Ekosistem Monday v{VERSI_EKOSISTEM}\n"
            f"  konektor : {len(self.state['konektor'])}\n"
            f"  prompt   : {len(self.state['prompt'])}\n"
            f"  data     : {len(self.state['data'])}\n"
            f"  sistem   : {len(self.state['sistem'])}\n"
            f"  simpanan : {self.state.get('terakhir_simpan') or '-'}\n"
            f"  riwayat  : {len(self.state['riwayat'])} aksi"
        )
