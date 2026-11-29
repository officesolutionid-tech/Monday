"""Toolchain lokal + file explorer "Pro" untuk Monday.

Mendukung Python, Java, C++, JSON, dan beberapa perintah Termux. Semua kerja
dilakukan offline, tanpa API key, tanpa dependency pihak ketiga, dan hanya di
dalam workspace ``~/.ai_assisten/workspace/ruangkerja``.

State ringkas ditulis atomik ke ``~/.ai_assisten/data/ruangkerja.json`` lewat
``storage.simpan_json``. Source, stdout/stderr, dan laporan ``.md`` ditulis
sebagai file nyata di subfolder masing-masing. Aksi yang menulis, menyusun,
menjalankan, atau menghapus wajib mendapat izin lebih dulu.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import storage

VERSI_RUANGKERJA = "0.7.0"

SUBFOLDER = ("python", "java", "cpp", "json", "termux", "explorer", "laporan")
AKSI_EXPLORER = ("daftar", "baca", "cari", "tulis", "hapus")
PERINTAH_TERMUX = {
    "termux-info": ["termux-info"],
    "pkg list-installed": ["pkg", "list-installed"],
    "termux-battery-status": ["termux-battery-status"],
    "uname -a": ["uname", "-a"],
    "whoami": ["whoami"],
    "pwd": ["pwd"],
    "ls": ["ls"],
}
META_SHELL = re.compile(r"[;&|><$`\\(){}\[\]\"'\n\r*!#]")
BATAS_BACA = 200_000
BATAS_CARI = 200
BATAS_DAFTAR = 200
BATAS_WAKTU = 30
BATAS_DETEKSI = 5
BATAS_CARI_UKURAN = 2_000_000

BATASAN = (
    "Batas: hanya workspace Monday, tidak akses path sistem, tidak sudo/su/root, "
    "dan tidak install otomatis — pasang alat manual lewat pkg/manajer paket."
)


def _keadaan_awal() -> dict[str, Any]:
    return {
        "ruangkerja": VERSI_RUANGKERJA,
        "versi": 1,
        "statistik": {
            k: 0 for k in ("python", "java", "cpp", "json", "termux", "explorer")
        },
        "riwayat": [],
        "terakhir_simpan": "",
    }


class RuangKerja:
    def __init__(
        self,
        workspace: Path,
        konfirmasi: Callable[[str], bool],
        *,
        izin: Any = None,
        pengaturan: Any = None,
    ) -> None:
        self.workspace = Path(workspace).resolve()
        self.akar = self.workspace / "ruangkerja"
        self.konfirmasi = konfirmasi
        self.izin = izin
        self.pengaturan = pengaturan
        self.berkas = storage.DATA_DIR / "ruangkerja.json"
        self.workspace.mkdir(parents=True, exist_ok=True)
        for sub in SUBFOLDER:
            (self.akar / sub).mkdir(parents=True, exist_ok=True)
        self.state = self._muat()

    # ------------------------------------------------------------------
    # State, izin, dan penulisan file
    # ------------------------------------------------------------------
    def _muat(self) -> dict[str, Any]:
        bawaan = _keadaan_awal()
        if not self.berkas.exists():
            return bawaan
        try:
            isi = json.loads(self.berkas.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return bawaan
        if not isinstance(isi, dict):
            return bawaan
        for kunci, nilai in bawaan.items():
            isi.setdefault(kunci, dict(nilai) if isinstance(nilai, dict) else nilai)
        if not isinstance(isi.get("statistik"), dict):
            isi["statistik"] = dict(bawaan["statistik"])
        else:
            for kunci, nilai in bawaan["statistik"].items():
                isi["statistik"].setdefault(kunci, nilai)
        if not isinstance(isi.get("riwayat"), list):
            isi["riwayat"] = []
        return isi

    def _simpan(self) -> None:
        self.state["terakhir_simpan"] = datetime.now().isoformat(timespec="seconds")
        storage.simpan_json(self.berkas, self.state)

    def _setuju(self, detail: str) -> bool:
        try:
            if self.izin is not None and hasattr(self.izin, "minta"):
                return bool(self.izin.minta("ruangkerja", detail, perangkat="laptop"))
            return bool(self.konfirmasi(detail))
        except Exception:
            return False

    def _catat(self, aksi: str, detail: str) -> None:
        self.state["riwayat"].append(
            {
                "waktu": datetime.now().isoformat(timespec="seconds"),
                "aksi": aksi,
                "detail": str(detail)[:300],
            }
        )
        self.state["riwayat"] = self.state["riwayat"][-100:]
        kunci = aksi.split("_", 1)[0]
        if kunci in self.state["statistik"]:
            self.state["statistik"][kunci] += 1
        self._simpan()

    @staticmethod
    def _waktu() -> str:
        return datetime.now().strftime("%Y%m%d-%H%M%S-%f")

    @staticmethod
    def slug(teks: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", str(teks).lower()).strip("_")[:40] or "item"

    def _path(self, sub: str, relasi: str = "") -> Path:
        """Path relatif terhadap satu subfolder; tolak absolute dan ``..``."""
        if sub not in SUBFOLDER:
            raise ValueError(f"Subfolder '{sub}' tidak dikenal.")
        akar = (self.akar / sub).resolve()
        teks = str(relasi or "").strip().replace("\\", "/")
        if not teks or teks in (".", "./"):
            return akar
        if "\x00" in teks or Path(teks).is_absolute() or re.match(r"^[A-Za-z]:/", teks):
            raise ValueError("Path absolut tidak diizinkan di ruang kerja.")
        bagian = [b for b in teks.split("/") if b not in ("", ".")]
        if any(b == ".." for b in bagian):
            raise ValueError("Path '..' tidak diizinkan di ruang kerja.")
        target = (akar / Path(*bagian)).resolve()
        if target != akar and akar not in target.parents:
            raise ValueError("Path di luar ruang kerja ditolak.")
        return target

    def _tulis(self, sub: str, relasi: str, isi: str) -> Path:
        target = self._path(sub, relasi)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(isi, encoding="utf-8")
        return target

    def _laporan(self, judul: str, baris: list[str]) -> Path:
        isi = "\n".join(
            [
                f"# {judul}",
                "",
                f"Waktu: {datetime.now().isoformat(timespec='seconds')}",
                "",
            ]
            + [f"- {b}" for b in baris]
            + ["", "## Batasan", BATASAN, ""]
        )
        return self._tulis("laporan", f"{self.slug(judul)}-{self._waktu()}.md", isi)

    @staticmethod
    def _cuplikan(teks: str, batas: int = 1500) -> str:
        bersih = str(teks or "").strip()
        return bersih if len(bersih) <= batas else bersih[:batas] + "\n… (dipotong)"

    # ------------------------------------------------------------------
    # Status & deteksi (read-only, tanpa izin)
    # ------------------------------------------------------------------
    def _jumlah_file(self) -> dict[str, int]:
        hasil: dict[str, int] = {}
        for sub in SUBFOLDER:
            akar = self.akar / sub
            try:
                hasil[sub] = sum(1 for p in akar.rglob("*") if p.is_file())
            except OSError:
                hasil[sub] = 0
        return hasil

    def status(self) -> str:
        jumlah = self._jumlah_file()
        izin = "manajer izin" if self.izin is not None else "konfirmasi"
        return "\n".join(
            [
                "🧰 Ruang Kerja Monday",
                f"   Versi: {VERSI_RUANGKERJA} · root: {self.akar}",
                "   Subfolder: " + ", ".join(SUBFOLDER),
                "   File: " + ", ".join(f"{k}={v}" for k, v in jumlah.items()),
                f"   Riwayat: {len(self.state['riwayat'])} tindakan · izin: {izin}",
                "   CLI (rencana): `toolchain`, `python <kode>`, `java <kode>`, "
                "`cpp <kode>`, `json <teks>`, `termux <perintah>`, "
                "`explorer daftar|baca|cari|tulis|hapus`",
                f"   {BATASAN}",
            ]
        )

    def ringkasan_api(self) -> dict[str, Any]:
        return {
            "versi": VERSI_RUANGKERJA,
            "tanpa_api_key": True,
            "offline": True,
            "workspace": str(self.akar),
            "folder": {sub: str(self.akar / sub) for sub in SUBFOLDER},
            "jumlah_file": self._jumlah_file(),
            "metode": [
                "status",
                "ringkasan_api",
                "deteksi",
                "jalankan_python",
                "kompilasi_java",
                "kompilasi_cpp",
                "json_valid",
                "termux",
                "explorer",
            ],
            "aksi_explorer": list(AKSI_EXPLORER),
            "perintah_termux": list(PERINTAH_TERMUX),
            "izin": "izin.minta" if self.izin is not None else "konfirmasi",
            "statistik": dict(self.state["statistik"]),
            "batasan": BATASAN,
        }

    def _versi(self, argv: list[str]) -> str:
        try:
            hasil = subprocess.run(
                argv,
                cwd=str(self.workspace),
                timeout=BATAS_DETEKSI,
                capture_output=True,
                text=True,
                shell=False,
            )
        except (OSError, subprocess.SubprocessError):
            return ""
        if hasil.returncode != 0:
            return ""
        teks = (hasil.stdout or hasil.stderr or "").strip().splitlines()
        return teks[0].strip()[:120] if teks else "tersedia"

    def deteksi(self) -> str:
        """Cek alat yang tersedia; read-only, tidak meminta izin."""
        baris = ["🔎 Deteksi toolchain (read-only):"]
        for label, nama in (
            ("Python", "python3"),
            ("Java", "java"),
            ("javac", "javac"),
        ):
            exe = shutil.which(nama)
            if not exe:
                baris.append(f"  ✗ {label}: '{nama}' tidak ditemukan di PATH")
                continue
            versi = self._versi([exe, "--version"]) or self._versi([exe, "-version"])
            baris.append(f"  ✓ {label}: {exe} — {versi or 'tersedia'}")

        kompiler = [n for n in ("g++", "clang++") if shutil.which(n)]
        if kompiler:
            for nama in kompiler:
                exe = shutil.which(nama) or nama
                versi = self._versi([exe, "--version"])
                baris.append(f"  ✓ C++ ({nama}): {exe} — {versi or 'tersedia'}")
        else:
            baris.append("  ✗ C++: g++/clang++ tidak ditemukan di PATH")

        python = shutil.which("python3") or sys.executable
        if importlib.util.find_spec("json.tool") is not None:
            bantuan = self._versi([python, "-m", "json.tool", "--help"])
            baris.append(
                f"  ✓ json.tool: bawaan Python {python} — {bantuan or 'tersedia'}"
            )
        else:
            baris.append("  ✗ json.tool: modul bawaan Python tidak ditemukan")

        for label, nama in (("Termux info", "termux-info"), ("pkg", "pkg")):
            exe = shutil.which(nama)
            if not exe:
                baris.append(f"  ✗ {label}: '{nama}' tidak ditemukan (bukan Termux?)")
                continue
            versi = self._versi([exe, "--version"])
            baris.append(f"  ✓ {label}: {exe} — {versi or 'tersedia'}")

        baris += [
            "",
            "Alat yang belum ada tidak dipasang otomatis — pasang manual bila perlu.",
            BATASAN,
        ]
        return "\n".join(baris)

    # ------------------------------------------------------------------
    # Eksekusi aman & hasil
    # ------------------------------------------------------------------
    def _jalankan(self, argv: list[str]) -> dict[str, Any]:
        try:
            hasil = subprocess.run(
                argv,
                cwd=str(self.workspace),
                timeout=BATAS_WAKTU,
                capture_output=True,
                text=True,
                shell=False,
            )
            return {
                "perintah": list(argv),
                "kode": hasil.returncode,
                "stdout": hasil.stdout or "",
                "stderr": hasil.stderr or "",
                "galat": "",
            }
        except FileNotFoundError:
            return {
                "perintah": list(argv),
                "kode": 127,
                "stdout": "",
                "stderr": "",
                "galat": f"Perintah tidak ditemukan: {argv[0] if argv else '-'}",
            }
        except subprocess.TimeoutExpired:
            return {
                "perintah": list(argv),
                "kode": 124,
                "stdout": "",
                "stderr": "",
                "galat": f"Waktu habis setelah {BATAS_WAKTU} detik.",
            }
        except OSError as exc:
            return {
                "perintah": list(argv),
                "kode": 1,
                "stdout": "",
                "stderr": "",
                "galat": f"Gagal menjalankan: {exc}",
            }

    def _simpan_hasil(
        self, sub: str, dasar: str, hasil: dict[str, Any]
    ) -> tuple[Path, Path]:
        out = self._tulis(sub, f"{dasar}.stdout.txt", hasil["stdout"])
        err = self._tulis(sub, f"{dasar}.stderr.txt", hasil["stderr"] or hasil["galat"])
        return out, err

    # ------------------------------------------------------------------
    # Toolchain
    # ------------------------------------------------------------------
    def jalankan_python(self, kode: str) -> str:
        if not str(kode).strip():
            return "⚠️ Kode Python kosong."
        python = shutil.which("python3") or sys.executable
        if not python:
            return (
                "⚠️ python3 tidak ditemukan. Pasang manual; tidak ada install otomatis."
            )
        if not self._setuju(
            f"Tulis dan jalankan kode Python ({len(str(kode))} karakter) "
            f"di workspace? [y/N] "
        ):
            return "Dibatalkan — kode Python tidak ditulis atau dijalankan."

        dasar = f"python-{self._waktu()}"
        sumber = self._tulis("python", f"{dasar}.py", str(kode).rstrip() + "\n")
        hasil = self._jalankan([python, str(sumber)])
        out, err = self._simpan_hasil("python", dasar, hasil)
        laporan = self._laporan(
            "Python",
            [
                f"Source: {sumber}",
                f"Perintah: {python} {sumber.name}",
                f"Kode keluar: {hasil['kode']}",
                f"stdout: {out}",
                f"stderr: {err}",
                f"Galat: {hasil['galat'] or '-'}",
            ],
        )
        self._catat("python", str(sumber))
        rincian = self._cuplikan(hasil["galat"] or hasil["stderr"] or hasil["stdout"])
        return (
            f"🐍 Python selesai (kode {hasil['kode']}).\n{rincian or '(tanpa keluaran)'}"
            f"\nSource: {sumber}\nstdout: {out}\nstderr: {err}\nLaporan: {laporan}"
        )

    @staticmethod
    def _nama_kelas(nama: str) -> str:
        bersih = re.sub(r"[^A-Za-z0-9_$]", "", str(nama).strip())[:40]
        if not bersih or not re.match(r"[A-Za-z_$]", bersih):
            bersih = "Utama" + bersih
        return bersih[:40]

    @staticmethod
    def _siap_java(kode: str, nama_kelas: str) -> str:
        teks = str(kode).strip()
        if not teks:
            return ""
        if re.search(r"\b(class|interface|enum|record)\b", teks):
            return teks + "\n"
        baris = teks.splitlines()
        impor = [b.strip() for b in baris if b.strip().startswith("import ")]
        badan = [b for b in baris if not b.strip().startswith("import ")]
        isi = "\n".join("    " + b for b in badan)
        awal = "\n".join(impor) + "\n\n" if impor else ""
        return (
            f"{awal}public class {nama_kelas} {{\n"
            f"    public static void main(String[] args) {{\n{isi}\n    }}\n}}\n"
        )

    def kompilasi_java(self, kode: str, nama: str = "Utama") -> str:
        javac = shutil.which("javac")
        if not javac:
            return "⚠️ javac tidak ditemukan. Pasang JDK manual; tidak ada install otomatis."
        kelas = self._nama_kelas(nama)
        sumber_teks = self._siap_java(kode, kelas)
        if not sumber_teks.strip():
            return "⚠️ Kode Java kosong."
        if not self._setuju(
            f"Tulis dan kompilasi kode Java sebagai kelas {kelas} di workspace? [y/N] "
        ):
            return "Dibatalkan — kode Java tidak ditulis atau dikompilasi."

        dasar = f"java-{self._waktu()}"
        sumber = self._tulis("java", f"{kelas}-{dasar}.java", sumber_teks)
        tujuan = self._path("java", f"kelas/{dasar}")
        tujuan.mkdir(parents=True, exist_ok=True)
        hasil = self._jalankan([javac, "-d", str(tujuan), str(sumber)])
        out, err = self._simpan_hasil("java", f"{kelas}-{dasar}", hasil)
        laporan = self._laporan(
            "Java",
            [
                f"Source: {sumber}",
                f"Kelas: {kelas}",
                f"Perintah: {javac} -d {tujuan} {sumber.name}",
                f"Kode keluar: {hasil['kode']}",
                f"stdout: {out}",
                f"stderr: {err}",
                f"Galat: {hasil['galat'] or '-'}",
                f"Jalankan manual (butuh izin): java -cp {tujuan} {kelas}",
            ],
        )
        self._catat("java", str(sumber))
        rincian = self._cuplikan(hasil["galat"] or hasil["stderr"] or hasil["stdout"])
        return (
            f"☕ Java {'terkompilasi' if hasil['kode'] == 0 else 'gagal'} "
            f"(kode {hasil['kode']}).\n{rincian or '(tanpa keluaran)'}"
            f"\nSource: {sumber}\nKelas: {tujuan}\nstdout: {out}\nstderr: {err}"
            f"\nLaporan: {laporan}"
        )

    @staticmethod
    def _nama_cpp(nama: str) -> str:
        return (
            re.sub(r"[^A-Za-z0-9_-]", "", str(nama).strip()).strip("-_")[:40] or "utama"
        )

    def kompilasi_cpp(self, kode: str, nama: str = "utama") -> str:
        compiler = next(
            (shutil.which(n) for n in ("g++", "clang++") if shutil.which(n)), ""
        )
        if not compiler:
            return "⚠️ g++/clang++ tidak ditemukan. Pasang compiler manual; tanpa install otomatis."
        if not str(kode).strip():
            return "⚠️ Kode C++ kosong."
        if not self._setuju(
            f"Tulis dan kompilasi kode C++ sebagai '{nama}' di workspace? [y/N] "
        ):
            return "Dibatalkan — kode C++ tidak ditulis atau dikompilasi."

        dasar = f"cpp-{self._waktu()}"
        aman = self._nama_cpp(nama)
        sumber = self._tulis("cpp", f"{aman}-{dasar}.cpp", str(kode).rstrip() + "\n")
        biner = self._path("cpp", f"bin/{dasar}-{aman}")
        biner.parent.mkdir(parents=True, exist_ok=True)
        hasil = self._jalankan([compiler, "-std=c++17", str(sumber), "-o", str(biner)])
        out, err = self._simpan_hasil("cpp", f"{aman}-{dasar}", hasil)
        laporan = self._laporan(
            "C++",
            [
                f"Source: {sumber}",
                f"Compiler: {compiler}",
                f"Perintah: {compiler} -std=c++17 {sumber.name} -o {biner.name}",
                f"Kode keluar: {hasil['kode']}",
                f"Biner: {biner if biner.exists() else '-'}",
                f"stdout: {out}",
                f"stderr: {err}",
                f"Galat: {hasil['galat'] or '-'}",
            ],
        )
        self._catat("cpp", str(sumber))
        rincian = self._cuplikan(hasil["galat"] or hasil["stderr"] or hasil["stdout"])
        return (
            f"⚙️ C++ {'terkompilasi' if hasil['kode'] == 0 else 'gagal'} "
            f"(kode {hasil['kode']}).\n{rincian or '(tanpa keluaran)'}"
            f"\nSource: {sumber}\nBiner: {biner if biner.exists() else '-'}"
            f"\nstdout: {out}\nstderr: {err}\nLaporan: {laporan}"
        )

    def json_valid(self, teks: str, nama: str = "data") -> str:
        try:
            data = json.loads(str(teks))
        except json.JSONDecodeError as exc:
            return (
                f"⚠️ JSON tidak valid: {exc.msg} "
                f"(baris {exc.lineno}, kolom {exc.colno})."
            )
        if not self._setuju(
            f"Validasi, format, dan simpan JSON '{self.slug(nama)}' di workspace? [y/N] "
        ):
            return "Dibatalkan — JSON tidak ditulis."

        dasar = f"json-{self._waktu()}"
        rapi = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        berkas = self._tulis("json", f"{self.slug(nama)}-{dasar}.json", rapi)
        out = self._tulis(
            "json",
            f"{self.slug(nama)}-{dasar}.stdout.txt",
            f"JSON valid: {type(data).__name__}, {len(rapi.encode('utf-8'))} byte.",
        )
        err = self._tulis("json", f"{self.slug(nama)}-{dasar}.stderr.txt", "")
        laporan = self._laporan(
            "JSON",
            [
                f"Nama: {nama}",
                f"Hasil: {berkas}",
                f"stdout: {out}",
                f"stderr: {err}",
                "json.tool tersedia sebagai modul bawaan Python (tidak ada dependency).",
            ],
        )
        self._catat("json", str(berkas))
        return (
            f"✅ JSON valid dan diformat ({type(data).__name__}).\n"
            f"File: {berkas}\nstdout: {out}\nstderr: {err}\nLaporan: {laporan}"
        )

    @staticmethod
    def _di_termux() -> bool:
        awalan = str(os.environ.get("PREFIX", "")).lower()
        if "com.termux" in awalan or "/termux" in awalan:
            return True
        if Path("/data/data/com.termux").exists():
            return True
        return bool(shutil.which("termux-info"))

    def termux(self, perintah: str) -> str:
        bersih = " ".join(str(perintah or "").strip().split())
        if not bersih:
            return "⚠️ Perintah kosong."
        if META_SHELL.search(bersih):
            return "⚠️ Meta-shell (; & | > < $() backtick, dll.) tidak diizinkan."
        kata = bersih.lower().split()
        if any(k in {"sudo", "su", "root"} for k in kata):
            return "⚠️ sudo/su/root tidak dipakai oleh ruang kerja ini."
        argv = PERINTAH_TERMUX.get(bersih)
        if argv is None:
            return (
                f"⚠️ Perintah '{bersih}' tidak ada dalam allowlist. "
                f"Diizinkan: {', '.join(PERINTAH_TERMUX)}."
            )
        if not self._di_termux():
            return (
                "📱 Termux tidak terdeteksi di perangkat ini. Perintah ini hanya jalan "
                "di aplikasi Termux (Android). Cara pasang: buka F-Droid → cari Termux → "
                "pasang → jalankan Monday dari dalam Termux. Tidak ada instalasi otomatis."
            )
        if not self._setuju(
            f"Jalankan perintah Termux '{bersih}' di workspace? [y/N] "
        ):
            return "Dibatalkan — perintah Termux tidak dijalankan."

        dasar = f"termux-{self._waktu()}-{self.slug(bersih)}"
        hasil = self._jalankan(argv)
        out, err = self._simpan_hasil("termux", dasar, hasil)
        laporan = self._laporan(
            "Termux",
            [
                f"Perintah: {bersih}",
                f"Argumen: {argv}",
                f"Kode keluar: {hasil['kode']}",
                f"stdout: {out}",
                f"stderr: {err}",
                f"Galat: {hasil['galat'] or '-'}",
                f"cwd: {self.workspace}",
            ],
        )
        self._catat("termux", bersih)
        rincian = self._cuplikan(hasil["galat"] or hasil["stderr"] or hasil["stdout"])
        return (
            f"📱 Termux '{bersih}' selesai (kode {hasil['kode']}).\n"
            f"{rincian or '(tanpa keluaran)'}"
            f"\nstdout: {out}\nstderr: {err}\nLaporan: {laporan}"
        )

    # ------------------------------------------------------------------
    # Explorer (semua jalur relatif terhadap explorer/)
    # ------------------------------------------------------------------
    def explorer(self, aksi: str, jalur: str = "", isi: str = "") -> str:
        aksi = str(aksi or "").strip().lower()
        if aksi not in AKSI_EXPLORER:
            return (
                f"⚠️ Aksi explorer '{aksi}' tidak dikenal. "
                f"Pilih: {', '.join(AKSI_EXPLORER)}."
            )
        try:
            if aksi == "daftar":
                return self._explorer_daftar(jalur)
            if aksi == "baca":
                return self._explorer_baca(jalur)
            if aksi == "cari":
                return self._explorer_cari(jalur, isi)
            if aksi == "tulis":
                if not str(jalur).strip():
                    return "⚠️ Berikan jalur file relatif untuk ditulis."
                if not self._setuju(
                    f"Tulis file explorer '{str(jalur).strip()}' di workspace? [y/N] "
                ):
                    self._catat("explorer_tulis", f"ditolak: {jalur}")
                    return "Dibatalkan — file tidak ditulis."
                berkas = self._tulis("explorer", str(jalur), str(isi))
                self._catat("explorer_tulis", str(berkas))
                return f"✍️ Ditulis: {berkas} ({len(str(isi))} karakter)"
            if not str(jalur).strip():
                return "⚠️ Berikan jalur file relatif untuk dihapus."
            target = self._path("explorer", str(jalur))
            if not target.exists():
                return f"Berkas tidak ditemukan: {jalur}"
            if target.is_dir():
                return "⚠️ Hapus folder tidak didukung — hanya file yang bisa dihapus."
            if not self._setuju(f"Hapus file explorer '{str(jalur).strip()}'? [y/N] "):
                self._catat("explorer_hapus", f"ditolak: {jalur}")
                return "Dibatalkan — file tidak dihapus."
            target.unlink()
            self._catat("explorer_hapus", str(jalur))
            return f"🗑️ Dihapus: {target}"
        except ValueError as exc:
            return f"⚠️ {exc}"
        except OSError as exc:
            return f"⚠️ Gagal mengakses explorer: {exc}"

    def _explorer_daftar(self, jalur: str) -> str:
        target = self._path("explorer", str(jalur))
        if not target.is_dir():
            return "⚠️ Jalur bukan folder. Contoh: `explorer daftar` atau `explorer daftar catatan`."
        entri = sorted(target.iterdir(), key=lambda p: p.name.lower())
        baris = [f"📁 explorer/{str(jalur).strip() or '.'}"]
        for item in entri[:BATAS_DAFTAR]:
            if item.is_dir():
                baris.append(f"  📁 {item.name}/")
            else:
                try:
                    ukuran = f" · {item.stat().st_size} byte"
                except OSError:
                    ukuran = ""
                baris.append(f"  📄 {item.name}{ukuran}")
        if len(entri) > BATAS_DAFTAR:
            baris.append(f"  … {len(entri) - BATAS_DAFTAR} entri lainnya (dipotong)")
        if not entri:
            baris.append("  (kosong)")
        self._catat("explorer_daftar", str(jalur))
        return "\n".join(baris)

    def _explorer_baca(self, jalur: str) -> str:
        if not str(jalur).strip():
            return "⚠️ Berikan jalur file relatif untuk dibaca."
        target = self._path("explorer", str(jalur))
        if not target.is_file():
            return f"⚠️ Bukan file atau tidak ditemukan: {jalur}"
        with target.open("rb") as berkas:
            data = berkas.read(BATAS_BACA + 1)
        potong = len(data) > BATAS_BACA
        isi = data[:BATAS_BACA].decode("utf-8", "replace")
        self._catat("explorer_baca", str(jalur))
        akhir = (
            "\n\n… (dibaca maksimal 200.000 byte, sisanya dipotong)" if potong else ""
        )
        return f"📄 {jalur} ({len(data[:BATAS_BACA])} byte)\n\n{isi}{akhir}"

    def _explorer_cari(self, jalur: str, isi: str) -> str:
        kata = str(isi or "").strip().lower()
        if not kata:
            return "⚠️ Berikan kata kunci pencarian lewat argumen `isi`."
        akar = self._path("explorer", str(jalur))
        if not akar.is_dir():
            return "⚠️ Jalur pencarian bukan folder."
        hasil: list[str] = []
        try:
            berkas = sorted(akar.rglob("*"), key=lambda p: str(p).lower())
        except OSError as exc:
            return f"⚠️ Gagal mencari: {exc}"
        for item in berkas:
            if len(hasil) >= BATAS_CARI:
                break
            relasi = str(item.relative_to(akar))
            if kata in item.name.lower():
                hasil.append(f"  📄 {relasi} (nama file)")
            if not item.is_file():
                continue
            try:
                if item.stat().st_size > BATAS_CARI_UKURAN:
                    continue
                teks = item.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for nomor, baris in enumerate(teks.splitlines(), 1):
                if kata in baris.lower():
                    hasil.append(f"  {relasi}:{nomor}: {baris.strip()[:160]}")
                    if len(hasil) >= BATAS_CARI:
                        break
        self._catat("explorer_cari", f"{kata} di {jalur or '.'}")
        if not hasil:
            return f"Tidak ada hasil untuk '{kata}' di explorer/{jalur or '.'}."
        ekor = f"\n… hasil dibatasi {BATAS_CARI}" if len(hasil) >= BATAS_CARI else ""
        return (
            f"🔎 {len(hasil)} hasil untuk '{kata}' di explorer/{jalur or '.'}:\n"
            + "\n".join(hasil)
            + ekor
        )
