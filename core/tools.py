"""Aksi nyata: baca/tulis/edit file, pengaturan, perintah shell, update & upgrade."""

from __future__ import annotations

import ast
import difflib
import math
import operator
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from . import waktu

OPERASI = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
OPERASI_SATU = {ast.UAdd: operator.pos, ast.USub: operator.neg}
FUNGSI = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sum": sum,
    "sqrt": math.sqrt,
    "pow": math.pow,
    "log": math.log,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "floor": math.floor,
    "ceil": math.ceil,
    "pi": math.pi,
    "e": math.e,
}

# Filesystem virtual bukan file biasa; ditolak untuk semua operasi.
VIRTUAL = ("/proc/", "/sys/", "/dev/")

# Path yang dianggap sensitif → perlu konfirmasi bila diatur demikian.
SENSITIF = (
    r"(^|/)\.ssh(/|$)",
    r"(^|/)\.aws(/|$)",
    r"(^|/)\.gnupg(/|$)",
    r"(^|/)id_rsa",
    r"(^|/)id_ed25519",
    r"credentials",
    r"(^|/)\.env$",
    r"(^|/)\.config(/|$)",
    r"(^|/)\.bashrc$",
    r"(^|/)\.profile$",
    r"(^|/)\.zshrc$",
    r"^/etc(/|$)",
    r"^/usr(/|$)",
    r"^/bin(/|$)",
    r"^/sbin(/|$)",
    r"^/var(/|$)",
    r"shadow$",
    r"passwd$",
    r"sudoers",
    r"authorized_keys",
)

PERINTAH_BERBAHAYA = re.compile(
    r"(?:\brm\s+-[rRfF]+\s+(?:/|~|\.ssh|\.config|/etc|/var|/usr)"
    r"|\bmkfs\b|\bdd\s+if=|:()\s*\{|>\s*/dev/sd"
    r"|\b(?:curl|wget)[^\n|]*\|\s*(?:sh|bash|python)\b"
    r"|shutil\.rmtree\s*\(|\bos\.system\s*\()",
    re.I,
)


class AlatKerja:
    def __init__(
        self,
        workspace: Path,
        konfigurasi: dict[str, Any],
        konfirmasi: Any = None,
        env: dict[str, str] | None = None,
    ):
        self.workspace = Path(workspace).expanduser().resolve()
        self.konfigurasi = konfigurasi
        self.konfirmasi = konfirmasi or (lambda _: True)
        self.env: dict[str, str] = dict(env or {})
        self.workspace.mkdir(parents=True, exist_ok=True)

    # ---------- Keamanan path ----------
    def resolusi(self, nama: str | Path) -> Path:
        nama = str(nama)
        if not nama.strip():
            raise ValueError("Nama file belum diberikan.")
        teks = nama.strip()
        if teks == "~" or teks.startswith("~/"):
            teks = str(Path.home()) + teks[1:]
        p = Path(teks).expanduser()
        p = p if p.is_absolute() else self.workspace / p
        p = p.resolve()
        if any(str(p).startswith(awal) for awal in VIRTUAL):
            raise ValueError(f"Path virtual '{p}' tidak bisa dipakai sebagai file.")
        return p

    def tampil(self, path: Path) -> str:
        try:
            return str(Path(path).resolve().relative_to(self.workspace))
        except ValueError:
            return str(path)

    def _izin(self, path: Path, aksi: str) -> None:
        teks = str(path)
        if not self.konfigurasi.get("akses_sistem", True):
            try:
                path.relative_to(self.workspace)
            except ValueError as exc:
                raise PermissionError(
                    f"Akses sistem mati. Aktifkan dengan: `atur akses_sistem true` ({aksi}: {teks})"
                ) from exc
        sensitif = any(re.search(pola, teks) for pola in SENSITIF)
        if sensitif and self.konfigurasi.get("konfirmasi_file_sensitif", True):
            if not self.konfirmasi(f"⚠️ {aksi} file sensitif '{teks}'? [y/N] "):
                raise PermissionError(f"Dibatalkan: {teks}")

    # ---------- File ----------
    def tulis(self, nama: str, isi: str, timpa: bool = False) -> Path:
        target = self.resolusi(nama)
        self._izin(target, "Menulis")
        if target.exists() and not timpa:
            raise FileExistsError(
                f"File '{self.tampil(target)}' sudah ada. "
                "Tambahkan 'timpa' atau gunakan nama lain."
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(isi.rstrip() + "\n", encoding="utf-8")
        return target

    def tambah(self, nama: str, isi: str) -> Path:
        target = self.resolusi(nama)
        self._izin(target, "Menambah")
        target.parent.mkdir(parents=True, exist_ok=True)
        dengan = target.read_text(encoding="utf-8") if target.exists() else ""
        target.write_text(with_newline(dengan, isi), encoding="utf-8")
        return target

    def baca(self, nama: str) -> str:
        target = self.resolusi(nama)
        self._izin(target, "Membaca")
        return target.read_text(encoding="utf-8", errors="replace")

    def hapus(self, nama: str) -> Path:
        target = self.resolusi(nama)
        self._izin(target, "Menghapus")
        if not target.exists():
            raise FileNotFoundError(f"File tidak ditemukan: {target.name}")
        if target.is_dir():
            raise IsADirectoryError("Hanya file yang bisa dihapus lewat perintah ini.")
        target.unlink()
        return target

    def info(self, nama: str) -> dict[str, str]:
        target = self.resolusi(nama)
        self._izin(target, "Memeriksa")
        if not target.exists():
            raise FileNotFoundError(f"File tidak ditemukan: {target}")
        stat = target.stat()
        return {
            "path": str(target),
            "jenis": "folder" if target.is_dir() else "file",
            "ukuran": f"{stat.st_size} byte",
            "diubah": datetime.fromtimestamp(stat.st_mtime).strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "izin": oct(stat.st_mode & 0o777),
        }

    def daftar(self, nama: str = ".") -> list[str]:
        target = self.resolusi(nama)
        self._izin(target, "Melihat")
        if target.is_file():
            return [f"📄 {target.name} ({target.stat().st_size} byte)"]
        baris: list[str] = []
        for path in sorted(target.rglob("*")):
            kedalaman = len(path.relative_to(target).parts)
            if kedalaman > 3:
                continue
            indent = "  " * (kedalaman - 1)
            if path.is_dir():
                baris.append(f"{indent}📁 {path.name}/")
            else:
                baris.append(f"{indent}📄 {path.name} ({path.stat().st_size} byte)")
        if not baris:
            baris.append("(folder kosong)")
        return baris

    def edit(
        self,
        nama: str,
        ganti: str | None = None,
        dengan: str = "",
        regex: bool = False,
        semua: bool = True,
        sisip: str | None = None,
        pada: int | None = None,
        hapus_baris: int | None = None,
        backup: bool | None = None,
    ) -> dict[str, Any]:
        """Edit file dengan preview diff dan backup otomatis."""
        target = self.resolusi(nama)
        self._izin(target, "Mengedit")
        if not target.exists():
            raise FileNotFoundError(f"File tidak ditemukan: {target}")
        lama = target.read_text(encoding="utf-8", errors="replace")
        baris = lama.splitlines()
        baru = lama

        if ganti is not None:
            if not ganti:
                raise ValueError("Teks yang dicari tidak boleh kosong.")
            if regex:
                try:
                    pola = re.compile(ganti)
                except re.error as e:
                    raise ValueError(f"Regex tidak valid: {e}") from e
                baru, jumlah = pola.subn(dengan, lama, count=0 if semua else 1)
            else:
                jumlah = lama.count(ganti) if semua else (1 if ganti in lama else 0)
                baru = (
                    lama.replace(ganti, dengan)
                    if semua
                    else lama.replace(ganti, dengan, 1)
                )
            if jumlah == 0:
                raise ValueError(
                    f"Teks '{ganti}' tidak ditemukan di {self.tampil(target)}."
                )
        elif sisip is not None:
            indeks = max(0, min((pada or 1) - 1, len(baris)))
            baris.insert(indeks, sisip)
            baru = "\n".join(baris) + ("\n" if lama.endswith("\n") else "")
        elif hapus_baris is not None:
            indeks = hapus_baris - 1
            if not 0 <= indeks < len(baris):
                raise ValueError(
                    f"Nomor baris {hapus_baris} di luar jangkauan (1-{len(baris)})."
                )
            del baris[indeks]
            baru = "\n".join(baris) + ("\n" if lama.endswith("\n") else "")
        else:
            raise ValueError(
                "Operasi edit belum diberikan. Gunakan ganti, sisip, atau hapus_baris."
            )

        cadangan = ""
        if backup if backup is not None else self.konfigurasi.get("backup_edit", True):
            if lama != baru:
                cadangan = (
                    str(target) + ".bak." + datetime.now().strftime("%Y%m%d_%H%M%S")
                )
                shutil.copy2(target, cadangan)
        target.write_text(baru, encoding="utf-8")
        diff = "\n".join(
            difflib.unified_diff(
                lama.splitlines(),
                baru.splitlines(),
                fromfile="sebelum",
                tofile="sesudah",
                lineterm="",
                n=2,
            )
        )
        return {
            "path": target,
            "diff": diff or "(tidak ada perubahan)",
            "backup": cadangan,
            "perubahan": jumlah if ganti is not None else 1,
        }

    def cari(self, query: str, path: str | None = None) -> list[str]:
        pangkal = self.resolusi(path) if path else self.workspace
        self._izin(pangkal, "Mencari")
        hasil: list[str] = []
        q = query.lower()
        if pangkal.is_file():
            pangkal = pangkal.parent
        for file in sorted(pangkal.rglob("*")):
            if not file.is_file() or file.stat().st_size > 2_000_000:
                continue
            try:
                for nomor, baris in enumerate(
                    file.read_text(encoding="utf-8", errors="ignore").splitlines(), 1
                ):
                    if q in baris.lower():
                        hasil.append(
                            f"{self.tampil(file)}:{nomor}: {baris.strip()[:160]}"
                        )
                        if len(hasil) >= 40:
                            return hasil
            except OSError:
                continue
        return hasil

    # ---------- Kalkulator aman ----------
    def hitung(self, ekspresi: str) -> float | int:
        pohon = ast.parse(ekspresi.strip(), mode="eval")

        def nilai(node: ast.AST) -> float | int:
            if isinstance(node, ast.Expression):
                return nilai(node.body)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                return node.value
            if (
                isinstance(node, ast.Name)
                and node.id in FUNGSI
                and isinstance(FUNGSI[node.id], (int, float))
            ):
                return FUNGSI[node.id]
            if isinstance(node, ast.BinOp) and type(node.op) in OPERASI:
                kiri, kanan = nilai(node.left), nilai(node.right)
                if type(node.op) is ast.Pow and isinstance(kanan, (int, float)):
                    if abs(kanan) > 1000:
                        raise ValueError("Pangkat terlalu besar (maksimal 1000).")
                hasil = OPERASI[type(node.op)](kiri, kanan)
                if isinstance(hasil, int) and hasil.bit_length() > 10000:
                    raise ValueError("Hasil hitungan terlalu besar.")
                return hasil
            if isinstance(node, ast.UnaryOp) and type(node.op) in OPERASI_SATU:
                return OPERASI_SATU[type(node.op)](nilai(node.operand))
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in FUNGSI
            ):
                if node.keywords or len(node.args) > 3:
                    raise ValueError(
                        "Fungsi hanya menerima argumen positional (maksimal 3)."
                    )
                fungsi = FUNGSI[node.func.id]
                if not callable(fungsi):
                    raise ValueError(f"'{node.func.id}' bukan fungsi.")
                return fungsi(*(nilai(a) for a in node.args))
            raise ValueError(
                f"Operasi tidak diizinkan: {type(node).__name__}. Gunakan angka + - * / ( ) saja."
            )

        if len(list(ast.walk(pohon))) > 80:
            raise ValueError("Ekspresi terlalu panjang.")
        hasil = nilai(pohon)
        if isinstance(hasil, float) and hasil.is_integer():
            return int(hasil)
        return hasil

    # ---------- Perintah shell ----------
    def _batas(self, minta: int | None = None) -> int | None:
        if minta is not None:
            return minta
        nilai = int(self.konfigurasi.get("timeout_perintah", 0) or 0)
        return nilai if nilai > 0 else None

    def jalankan(self, perintah: str, timeout: int | None = None) -> dict[str, Any]:
        perintah = perintah.strip()
        if not perintah:
            raise ValueError("Perintah kosong.")
        if PERINTAH_BERBAHAYA.search(perintah):
            raise ValueError("Perintah berbahaya ditolak demi keamanan.")
        batas = self._batas(timeout)
        lingkungan = {
            k: v
            for k, v in {**os.environ, **self.env}.items()
            if not re.match(r"^(?:LD_|DYLD_|PYTHONPATH$)", k, re.I)
        }
        try:
            proses = subprocess.run(
                perintah,
                shell=True,
                cwd=self.workspace,
                capture_output=True,
                text=True,
                timeout=batas,
                env=lingkungan,
            )
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(f"Perintah melewati batas {batas} detik.") from exc
        return {
            "kode": proses.returncode,
            "stdout": proses.stdout.strip(),
            "stderr": proses.stderr.strip(),
        }

    # ---------- Update & upgrade ----------
    def manajer_paket(self) -> str:
        # Termux 'pkg' menolak root; bila kita root dan apt tersedia, pakai apt.
        if hasattr(os, "geteuid") and os.geteuid() == 0 and shutil.which("apt-get"):
            return "apt-get"
        for nama in ("pkg", "apt-get", "pacman", "apk", "dnf", "yum", "brew"):
            if shutil.which(nama):
                return nama
        return ""

    def daftar_pembaruan(self) -> str:
        manajer = self.manajer_paket()
        if not manajer:
            return "Tidak ada package manager yang dikenali."
        perintah = {
            "pkg": "pkg list-upgradable",
            "apt-get": "apt list --upgradable",
            "pacman": "pacman -Qu",
            "apk": "apk version -I",
            "dnf": "dnf check-update",
            "yum": "yum check-update",
            "brew": "brew outdated",
        }[manajer]
        hasil = self.jalankan(perintah)
        teks = (
            hasil["stdout"]
            or hasil["stderr"]
            or "(tidak ada paket yang perlu diperbarui)"
        )
        return f"📦 Package manager: {manajer}\n{teks[:4000]}"

    def perbarui(
        self, mode: str = "update", paket: str = "", pip: bool = False
    ) -> dict[str, Any]:
        manajer = self.manajer_paket()
        if pip:
            if not paket:
                raise ValueError(
                    "Sebut paket Python, misalnya: `upgrade pip requests`."
                )
            perintah = f"python3 -m pip install --upgrade {paket}"
        elif mode == "update":
            perintah = {
                "pkg": "pkg update -y",
                "apt-get": "apt-get update",
                "pacman": "pacman -Sy",
                "apk": "apk update",
                "dnf": "dnf check-update -y",
                "yum": "yum check-update -y",
                "brew": "brew update",
            }.get(manajer, "")
        elif mode == "upgrade":
            perintah = {
                "pkg": "pkg upgrade -y",
                "apt-get": "apt-get upgrade -y",
                "pacman": "pacman -Syu --noconfirm",
                "apk": "apk upgrade",
                "dnf": "dnf upgrade -y",
                "yum": "yum upgrade -y",
                "brew": "brew upgrade",
            }.get(manajer, "")
        elif mode == "paket":
            if not paket:
                raise ValueError("Sebut nama paket, misalnya: `update paket curl`.")
            perintah = {
                "pkg": f"pkg install -y {paket}",
                "apt-get": f"apt-get install -y {paket}",
                "pacman": f"pacman -S --noconfirm {paket}",
                "apk": f"apk add {paket}",
                "dnf": f"dnf install -y {paket}",
                "yum": f"yum install -y {paket}",
                "brew": f"brew install {paket}",
            }.get(manajer, "")
        else:
            raise ValueError("Mode harus: update, upgrade, paket, atau pip.")
        if not perintah:
            raise ValueError("Package manager tidak dikenali.")
        hasil = self.jalankan(perintah)
        hasil["perintah"] = perintah
        hasil["manajer"] = "pip" if pip else manajer
        return hasil

    # ---------- Laporan ----------
    def laporan(self, manajer: Any) -> Path:
        folder = self.workspace / "laporan"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"laporan_{datetime.now():%Y%m%d_%H%M}.md"
        tugas = manajer.daftar_tugas()
        agenda = manajer.daftar_agenda()
        catatan = manajer.daftar_catatan()
        statistik = manajer.statistik()

        baris = [
            "# Laporan Pribadi",
            "",
            f"Dibuat: {datetime.now():%A, %d %B %Y %H:%M}",
            "",
            "## Ringkasan",
            "",
            f"- Tugas: {statistik['tugas_selesai']}/{statistik['tugas']} selesai",
            f"- Agenda: {statistik['agenda']} acara",
            f"- Catatan: {statistik['catatan']} buah",
            "",
            "## Tugas",
            "",
            "| ID | Status | Prioritas | Judul | Tenggat |",
            "|----|--------|-----------|-------|---------|",
        ]
        for t in tugas:
            centang = "✅" if t["status"] == "done" else "⬜"
            baris.append(
                f"| {t['id']} | {centang} | {t['prioritas']} | {t['judul']} | {t['tenggat'] or '-'} |"
            )
        baris += ["", "## Agenda", ""]
        for a in agenda:
            centang = "✅" if a["status"] == "done" else "⬜"
            baris.append(
                f"- {centang} **{waktu.format_tanggal(a['tanggal'])}** {a['jam'] or ''} — {a['kegiatan']}".rstrip()
            )
        baris += ["", "## Catatan", ""]
        for c in catatan:
            baris.append(f"### {c['judul']} (#{c['id']})")
            baris.append("")
            baris.append(c["isi"] or "(kosong)")
            baris.append("")
        target.write_text("\n".join(baris) + "\n", encoding="utf-8")
        return target


def with_newline(lama: str, baru: str) -> str:
    if lama and not lama.endswith("\n"):
        lama += "\n"
    return lama + baru.rstrip() + "\n"
