"""Penyamaran tampilan dan privasi lokal Monday.

Fitur ini **hanya** mengurangi jejak pada perangkat/application sendiri:

* menyembunyikan chat/overlay sampai dibuka dengan PIN,
* mengganti nama tampilan (tab browser dan launcher desktop yang dihasilkan),
* mematikan penulisan riwayat chat saat mode aktif,
* membersihkan jejak pencarian/riwayat lokal yang sudah tersimpan.

Modul ini sengaja **tidak** mengubah User-Agent, tidak memutar identitas,
tidak menghindari robots.txt/CAPTCHA, dan tidak mengawasi perangkat atau
percakapan pihak lain. Pencarian web tetap memakai aturan `core/online.py`.

Semua perubahan melewati izin ``penyamaran``. Laporan dan peluncur ditulis
sebagai file nyata di ``~/.ai_assisten/workspace/penyamaran``; state ringkas
ada di ``~/.ai_assisten/data/penyamaran.json``.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import json
import re
import secrets
import tarfile
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import storage

VERSI_PENYAMARAN = "0.7.0"
NAMA_AWAL = "Monday"
BATAS_GAGAL = 5
LAMA_KUNCI = 60
PUTARAN_PIN = 200_000

BATASAN = (
    "Batas: tidak menyamar ke situs/web, tidak mengganti User-Agent, "
    "tidak menghindari deteksi/CAPTCHA, dan tidak mengawasi pihak lain. "
    "Vault hanya tersamar di perangkat ini, bukan stealth/autostart."
)


def _keadaan_awal() -> dict[str, Any]:
    return {
        "penyamaran": VERSI_PENYAMARAN,
        "aktif": False,
        "chat_tersembunyi": False,
        "nama_tampil": NAMA_AWAL,
        "pin": {
            "aktif": False,
            "garam": "",
            "hash": "",
            "gagal": 0,
            "kunci_sampai": 0.0,
        },
        "biometrik": False,
        "riwayat_dimatikan": True,
        "bersih_jejak": True,
        "jejak_dihapus": 0,
        "vault": {"item": {}, "dibuat": 0, "dibuka": 0, "dihapus": 0},
        "riwayat": [],
    }


class Penyamaran:
    def __init__(
        self,
        workspace: Path,
        konfirmasi: Callable[[str], bool],
        *,
        izin: Any = None,
        pengaturan: Any = None,
        tugas: Any = None,
    ) -> None:
        self.workspace = Path(workspace)
        self.akar = self.workspace / "penyamaran"
        self.konfirmasi = konfirmasi
        self.izin = izin
        self.pengaturan = pengaturan
        self.tugas = tugas
        self.berkas = storage.DATA_DIR / "penyamaran.json"
        self._kunci = threading.RLock()
        self._dibuka = False
        for sub in ("laporan", "jejak", "peluncur", "vault"):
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
            isi.setdefault(kunci, nilai)
        if not isinstance(isi.get("pin"), dict):
            isi["pin"] = dict(bawaan["pin"])
        else:
            for kunci, nilai in bawaan["pin"].items():
                isi["pin"].setdefault(kunci, nilai)
        if not isinstance(isi.get("vault"), dict):
            isi["vault"] = dict(bawaan["vault"])
        else:
            for kunci, nilai in bawaan["vault"].items():
                isi["vault"].setdefault(kunci, nilai)
            if not isinstance(isi["vault"].get("item"), dict):
                isi["vault"]["item"] = {}
        return isi

    def _simpan(self) -> None:
        storage.simpan_json(self.berkas, self.state)

    def _setuju(self, detail: str) -> bool:
        if self.izin is not None and hasattr(self.izin, "minta"):
            return bool(self.izin.minta("penyamaran", detail, perangkat="laptop"))
        return bool(self.konfirmasi(detail))

    def _catat(self, aksi: str, detail: str) -> None:
        with self._kunci:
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
    def _waktu() -> str:
        return datetime.now().strftime("%Y%m%d-%H%M%S")

    def _tulis(self, relasi: str, isi: str) -> Path:
        akar = self.akar.resolve()
        target = (akar / relasi).resolve()
        if target != akar and akar not in target.parents:
            raise ValueError("Path di luar folder penyamaran ditolak.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(isi, encoding="utf-8")
        return target

    def _tulis_binari(self, relasi: str, data: bytes) -> Path:
        akar = self.akar.resolve()
        target = (akar / relasi).resolve()
        if target != akar and akar not in target.parents:
            raise ValueError("Path di luar folder penyamaran ditolak.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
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
            + ["", BATASAN, ""]
        )
        return self._tulis(f"laporan/{judul}-{self._waktu()}.md", isi)

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------
    def status(self) -> str:
        aktif = "aktif" if self.state["aktif"] else "mati"
        tampil = "terkunci" if self.tersembunyi() else "terlihat"
        pin = "aktif" if self.state["pin"]["aktif"] else "mati"
        bio = "aktif" if self.state["biometrik"] else "mati"
        riwayat = "dimatikan" if self.state["riwayat_dimatikan"] else "ditulis"
        vault = len(self.state["vault"]["item"])
        return (
            "🕶️ Penyamaran & privasi lokal\n"
            f"   Versi: {VERSI_PENYAMARAN} · mode: {aktif} · chat: {tampil}\n"
            f"   Nama tampil: {self.state['nama_tampil']} · PIN: {pin} · "
            f"biometrik browser: {bio}\n"
            f"   Riwayat chat saat mode aktif: {riwayat} · "
            f"jejak dihapus: {self.state['jejak_dihapus']} · vault: {vault} item\n"
            f"   {BATASAN}\n"
            "   Contoh: `penyamaran aktif`, `atur pin 1234`, `buka chat 1234`, "
            "`vault simpan Catatan rahasia`, `vault buka Catatan 1234`, "
            "`rar aman 1234`"
        )

    def ringkasan_api(self) -> dict[str, Any]:
        return {
            "versi": self.state.get("penyamaran"),
            "aktif": bool(self.state["aktif"]),
            "tersembunyi": self.tersembunyi(),
            "nama_tampil": str(self.state["nama_tampil"]),
            "pin_aktif": bool(self.state["pin"]["aktif"]),
            "biometrik": bool(self.state["biometrik"]),
            "riwayat_dimatikan": bool(self.state["riwayat_dimatikan"]),
            "bersih_jejak": bool(self.state["bersih_jejak"]),
            "jejak_dihapus": int(self.state["jejak_dihapus"]),
            "vault_item": len(self.state["vault"]["item"]),
            "vault_dibuat": int(self.state["vault"]["dibuat"]),
            "batasan": BATASAN,
        }

    def tersembunyi(self) -> bool:
        return bool(
            self.state["aktif"] and self.state["chat_tersembunyi"] and not self._dibuka
        )

    def menulis_riwayat(self) -> bool:
        return not (self.state["aktif"] and self.state["riwayat_dimatikan"])

    # ------------------------------------------------------------------
    # Mode & PIN
    # ------------------------------------------------------------------
    def aktifkan(self, pin: str = "") -> str:
        detail = (
            "Aktifkan mode penyamaran? Chat akan disembunyikan dan riwayat "
            "chat lokal tidak ditulis selama mode aktif."
        )
        if not self._setuju(detail):
            return "Dibatalkan — mode penyamaran tidak diaktifkan."
        with self._kunci:
            if pin:
                self._pasang_pin(pin)
            self.state["aktif"] = True
            self.state["chat_tersembunyi"] = True
            self._dibuka = False
            self._simpan()
        self._laporan(
            "mode",
            [
                "Mode penyamaran: AKTIF",
                f"PIN: {'aktif' if self.state['pin']['aktif'] else 'mati'}",
                f"Nama tampil: {self.state['nama_tampil']}",
            ],
        )
        self._catat("aktifkan", "mode penyamaran aktif")
        return "🕶️ Mode penyamaran aktif — chat disembunyikan sampai dibuka. " + BATASAN

    def nonaktifkan(self, pin: str = "") -> str:
        if self.state["pin"]["aktif"] and not self._dibuka:
            if not self.cocok_pin(pin):
                return "🔒 PIN salah atau terlalu banyak percobaan. Mode tetap aktif."
        detail = "Matikan mode penyamaran"
        if self.state["bersih_jejak"]:
            detail += " dan hapus jejak/riwayat chat lokal"
        detail += "?"
        if not self._setuju(detail):
            return "Dibatalkan — mode penyamaran tetap aktif."
        with self._kunci:
            self.state["aktif"] = False
            self.state["chat_tersembunyi"] = False
            self._dibuka = False
            self._simpan()
        hasil = "🔓 Mode penyamaran dimatikan."
        if self.state["bersih_jejak"]:
            hasil += " " + self.bersihkan(izin_sudah=True)
        self._laporan("mode", ["Mode penyamaran: MATI"])
        self._catat("nonaktifkan", "mode penyamaran dimatikan")
        return hasil

    def _pasang_pin(self, pin: str) -> bool:
        nilai = str(pin or "").strip()
        if not re.fullmatch(r"\d{4,12}", nilai):
            return False
        garam = secrets.token_bytes(16)
        hash_pin = hashlib.pbkdf2_hmac(
            "sha256", nilai.encode("utf-8"), garam, PUTARAN_PIN
        )
        self.state["pin"] = {
            "aktif": True,
            "garam": garam.hex(),
            "hash": hash_pin.hex(),
            "gagal": 0,
            "kunci_sampai": 0.0,
        }
        self.state["chat_tersembunyi"] = True if self.state["aktif"] else False
        self._dibuka = False
        self._simpan()
        return True

    def atur_pin(self, pin: str) -> str:
        nilai = str(pin or "").strip()
        if not nilai:
            if not self.state["pin"]["aktif"]:
                return "Belum ada PIN yang dipasang."
            if not self._setuju("Hapus PIN pembuka tampilan? [y/N] "):
                return "Dibatalkan — PIN tidak dihapus."
            with self._kunci:
                self.state["pin"] = _keadaan_awal()["pin"]
                self._dibuka = True
                self._simpan()
            self._laporan("pin", ["PIN pembuka tampilan: DIHAPUS"])
            self._catat("hapus_pin", "PIN dihapus")
            return "🔓 PIN pembuka tampilan dihapus."
        if not re.fullmatch(r"\d{4,12}", nilai):
            return "PIN harus 4–12 digit angka."
        if not self._setuju(
            "Pasang/ganti PIN pembuka tampilan? PIN tidak akan disimpan apa adanya "
            "dan tidak ditulis ke laporan. [y/N] "
        ):
            return "Dibatalkan — PIN tidak dipasang."
        with self._kunci:
            if not self._pasang_pin(nilai):
                return "PIN harus 4–12 digit angka."
        self._laporan("pin", ["PIN pembuka tampilan: DIPASANG (PBKDF2-SHA256)"])
        self._catat("atur_pin", "PIN dipasang")
        return "🔐 PIN dipasang (disimpan sebagai hash PBKDF2, bukan teks asli)."

    def cocok_pin(self, pin: str) -> bool:
        info = self.state["pin"]
        if not info.get("aktif"):
            return True
        if float(info.get("kunci_sampai") or 0) > time.time():
            return False
        try:
            garam = bytes.fromhex(str(info["garam"]))
            diharapkan = bytes.fromhex(str(info["hash"]))
        except ValueError:
            return False
        hasil = hashlib.pbkdf2_hmac(
            "sha256", str(pin or "").encode("utf-8"), garam, PUTARAN_PIN
        )
        with self._kunci:
            if hmac.compare_digest(hasil, diharapkan):
                info["gagal"] = 0
                info["kunci_sampai"] = 0.0
                self._dibuka = True
                self._simpan()
                return True
            info["gagal"] = int(info.get("gagal") or 0) + 1
            if info["gagal"] >= BATAS_GAGAL:
                info["kunci_sampai"] = time.time() + LAMA_KUNCI
                info["gagal"] = 0
            self._simpan()
        return False

    def buka(self, pin: str = "") -> str:
        if not self.state["aktif"]:
            return "Mode penyamaran tidak aktif — tidak perlu membuka."
        if not self.state["pin"]["aktif"]:
            self._dibuka = True
            self.state["chat_tersembunyi"] = False
            self._simpan()
            return "🔓 Tampilan chat dibuka (tanpa PIN)."
        if not pin:
            return "Masukkan PIN: `buka chat 1234`."
        if self.cocok_pin(pin):
            with self._kunci:
                self.state["chat_tersembunyi"] = False
                self._simpan()
            return "🔓 Tampilan chat dibuka."
        if float(self.state["pin"].get("kunci_sampai") or 0) > time.time():
            return f"🔒 Terlalu banyak percobaan. Coba lagi dalam {LAMA_KUNCI} detik."
        sisa = BATAS_GAGAL - int(self.state["pin"].get("gagal") or 0)
        return f"🔒 PIN salah. Sisa percobaan: {max(0, sisa)}."

    # ------------------------------------------------------------------
    # Tampilan
    # ------------------------------------------------------------------
    def sembunyikan(self) -> str:
        if not self._setuju("Sembunyikan panel chat di tampilan ini? [y/N] "):
            return "Dibatalkan — chat tetap terlihat."
        with self._kunci:
            self.state["chat_tersembunyi"] = True
            if self.state["aktif"]:
                self._dibuka = False
            self._simpan()
        self._catat("sembunyikan", "panel chat disembunyikan")
        return "🕶️ Panel chat disembunyikan."

    def tampilkan(self, pin: str = "") -> str:
        if self.state["pin"]["aktif"] and self.state["aktif"] and not self._dibuka:
            if not pin or not self.cocok_pin(pin):
                return "🔒 Buka dengan PIN dulu: `buka chat <pin>`."
        if not self._setuju("Tampilkan kembali panel chat? [y/N] "):
            return "Dibatalkan — chat tetap tersembunyi."
        with self._kunci:
            self.state["chat_tersembunyi"] = False
            self._dibuka = True
            self._simpan()
        self._catat("tampilkan", "panel chat ditampilkan")
        return "💬 Panel chat ditampilkan kembali."

    def nama_samar(self, nama: str) -> str:
        nilai = re.sub(r"[^A-Za-z0-9 _.-]+", "", str(nama or "")).strip()[:40]
        if not nilai:
            nilai = "Catatan"
        if not self._setuju(
            f"Ganti nama tampilan menjadi '{nilai}' dan buat peluncur desktop samar? [y/N] "
        ):
            return "Dibatalkan — nama tampilan tidak diubah."
        with self._kunci:
            self.state["nama_tampil"] = nilai
            self._simpan()
        apa = (
            Path(__file__).resolve().parents[1] / "scripts" / "jalankan-pc.sh"
        ).resolve()
        ikon = (
            Path(__file__).resolve().parents[1] / "branding" / "monday-mark.svg"
        ).resolve()
        desktop = (
            "[Desktop Entry]\n"
            "Version=1.0\n"
            "Type=Application\n"
            f"Name={nilai}\n"
            f"Comment={nilai} — aplikasi catatan lokal\n"
            f"Exec={apa}\n"
            f"Icon={ikon}\n"
            "Terminal=true\n"
            "Categories=Utility;Office;\n"
            "StartupNotify=true\n"
        )
        peluncur = self._tulis("peluncur/monday-samar.desktop", desktop)
        self._laporan(
            "nama",
            [
                f"Nama tampilan: {nilai}",
                f"Peluncur desktop: {peluncur}",
                "Android tidak dibangun ulang; nama launcher HP diubah manual.",
            ],
        )
        self._catat("nama_samar", nilai)
        return (
            f"🏷️ Nama tampilan: {nilai}. Peluncur dibuat: {peluncur}. "
            "Nama launcher Android perlu diubah manual (APK tidak dibangun ulang)."
        )

    def atur(self, nama: str, nilai: bool) -> str:
        kunci = str(nama or "").strip().lower()
        peta = {
            "riwayat": "riwayat_dimatikan",
            "riwayat_dimatikan": "riwayat_dimatikan",
            "bersih": "bersih_jejak",
            "bersih_jejak": "bersih_jejak",
            "biometrik": "biometrik",
        }
        if kunci not in peta:
            return "Pilihan tidak dikenal: riwayat, bersih, atau biometrik."
        target = peta[kunci]
        if not self._setuju(
            f"Ubah pengaturan penyamaran {target} menjadi "
            f"{'aktif' if nilai else 'mati'}? [y/N] "
        ):
            return "Dibatalkan — pengaturan tidak diubah."
        with self._kunci:
            self.state[target] = bool(nilai)
            self._simpan()
        self._laporan("atur", [f"{target} = {bool(nilai)}"])
        self._catat("atur", f"{target}={bool(nilai)}")
        return f"✅ {target} = {'aktif' if nilai else 'mati'}"

    # ------------------------------------------------------------------
    # Vault tersamar: enkripsi lokal + RAR opsional
    # ------------------------------------------------------------------
    @staticmethod
    def _kunci_vault(pin: str, garam: bytes) -> tuple[bytes, bytes]:
        diturunkan = hashlib.pbkdf2_hmac(
            "sha256", str(pin or "").encode("utf-8"), garam, PUTARAN_PIN, dklen=64
        )
        return diturunkan[:32], diturunkan[32:]

    @staticmethod
    def _xorteks(kunci: bytes, nonce: bytes, data: bytes) -> bytes:
        blok = []
        for indeks in range((len(data) + 31) // 32):
            blok.append(
                hmac.new(
                    kunci, nonce + indeks.to_bytes(4, "big"), hashlib.sha256
                ).digest()
            )
        aliran = b"".join(blok)[: len(data)]
        return bytes(a ^ b for a, b in zip(data, aliran, strict=False))

    def _enkripsi(self, isi: str, pin: str) -> bytes:
        garam = secrets.token_bytes(16)
        nonce = secrets.token_bytes(16)
        kunci_enkripsi, kunci_mac = self._kunci_vault(pin, garam)
        data = str(isi or "").encode("utf-8")
        sandi = self._xorteks(kunci_enkripsi, nonce, data)
        kepala = b"MV1" + garam + nonce
        tag = hmac.new(kunci_mac, kepala + sandi, hashlib.sha256).digest()
        return kepala + tag + sandi

    def _dekripsi(self, data: bytes, pin: str) -> str:
        if len(data) < 3 + 16 + 16 + 32 or not data.startswith(b"MV1"):
            raise ValueError("Bukan vault Monday yang valid.")
        garam = data[3:19]
        nonce = data[19:35]
        tag = data[35:67]
        sandi = data[67:]
        kunci_enkripsi, kunci_mac = self._kunci_vault(pin, garam)
        if not hmac.compare_digest(
            tag, hmac.new(kunci_mac, data[:35] + sandi, hashlib.sha256).digest()
        ):
            raise ValueError("PIN salah atau vault rusak.")
        return self._xorteks(kunci_enkripsi, nonce, sandi).decode(
            "utf-8", errors="replace"
        )

    @staticmethod
    def _nama_berkas(nama: str) -> str:
        ringkas = hashlib.sha256(str(nama or "").encode("utf-8")).hexdigest()[:18]
        return f"catatan-{ringkas}.vlt"

    def vault_daftar(self) -> str:
        item = self.state["vault"]["item"]
        if not item:
            return "📂 Vault kosong. Simpan dengan: `vault simpan <nama> <isi>`."
        baris = [f"📂 Vault tersamar ({len(item)} item):"]
        for nama, info in sorted(item.items()):
            baris.append(f"   - {nama} · {info.get('ukuran', 0)} byte")
        baris.append("   Nama file asli sengaja disamarkan; isi terenkripsi.")
        return "\n".join(baris)

    def vault_simpan(self, nama: str, isi: str, pin: str) -> str:
        nama = re.sub(r"[^A-Za-z0-9 _.-]+", "", str(nama or "")).strip()[:40]
        if not nama:
            return "Nama vault wajib diisi."
        if not re.fullmatch(r"\d{4,12}", str(pin or "").strip()):
            return "PIN vault harus 4–12 digit angka."
        if not self._setuju(
            f"Simpan '{nama}' ke vault terenkripsi tersamar? Isi dan PIN tidak "
            "akan ditulis ke laporan. [y/N] "
        ):
            return "Dibatalkan — vault tidak diubah."
        berkas = self._tulis_binari(
            f"vault/{self._nama_berkas(nama)}", self._enkripsi(isi, pin)
        )
        with self._kunci:
            self.state["vault"]["item"][nama] = {
                "file": berkas.name,
                "ukuran": berkas.stat().st_size,
                "waktu": datetime.now().isoformat(timespec="seconds"),
            }
            self.state["vault"]["dibuat"] += 1
            self._simpan()
        self._laporan(
            "vault",
            [
                f"Vault disimpan: {nama}",
                f"File tersamar: {berkas.name}",
                "Isi terenkripsi dengan PBKDF2-HMAC-SHA256 + HMAC tag.",
            ],
        )
        self._catat("vault_simpan", nama)
        return f"🔐 Vault '{nama}' disimpan sebagai {berkas.name}."

    def vault_buka(self, nama: str, pin: str) -> str:
        info = self.state["vault"]["item"].get(str(nama or "").strip())
        if info is None:
            return f"Vault '{nama}' tidak ditemukan."
        sumber = self.akar / "vault" / str(info.get("file") or "")
        try:
            isi = self._dekripsi(sumber.read_bytes(), pin)
        except (OSError, ValueError) as err:
            return f"🔒 Gagal membuka vault: {err}"
        with self._kunci:
            self.state["vault"]["dibuka"] += 1
            self._simpan()
        self._catat("vault_buka", str(nama))
        return f"🔓 Isi vault '{nama}':\n{isi}"

    def vault_hapus(self, nama: str) -> str:
        info = self.state["vault"]["item"].get(str(nama or "").strip())
        if info is None:
            return f"Vault '{nama}' tidak ditemukan."
        if not self._setuju(f"Hapus permanen vault '{nama}'? [y/N] "):
            return "Dibatalkan — vault tidak dihapus."
        sumber = self.akar / "vault" / str(info.get("file") or "")
        try:
            sumber.unlink(missing_ok=True)
        except OSError:
            pass
        with self._kunci:
            self.state["vault"]["item"].pop(str(nama).strip(), None)
            self.state["vault"]["dihapus"] += 1
            self._simpan()
        self._laporan("vault", [f"Vault dihapus: {nama}"])
        self._catat("vault_hapus", str(nama))
        return f"🗑️ Vault '{nama}' dihapus."

    def rar_aman(self, nama: str, kata_sandi: str, sumber: str = "") -> str:
        if not re.fullmatch(r"\d{4,12}", str(kata_sandi or "").strip()):
            return "Kata sandi RAR wajib 4–12 digit angka."
        nama = re.sub(r"[^A-Za-z0-9 _.-]+", "", str(nama or "")).strip()[:40] or "aman"
        if not self._setuju(
            f"Buat arsip terenkripsi '{nama}' dari workspace penyamaran? [y/N] "
        ):
            return "Dibatalkan — arsip tidak dibuat."
        akar = self.akar.resolve()
        asal = (akar / sumber).resolve() if sumber else (akar / "vault").resolve()
        if asal != akar and akar not in asal.parents:
            return "Path sumber di luar folder penyamaran ditolak."
        if not asal.exists():
            return f"Sumber tidak ditemukan: {asal}"
        tujuan = akar / "vault" / f"{nama}-{self._waktu()}.rar"
        try:
            from rars import RarBuilder  # type: ignore[import-not-found]

            pembangun = RarBuilder(
                version="rar50", level=3, password=str(kata_sandi), encrypt_headers=True
            )
            if asal.is_dir():
                for folder in sorted(p for p in asal.rglob("*") if p.is_dir()):
                    pembangun.add_directory(
                        folder.relative_to(self.akar).as_posix(), mode=0o755
                    )
                for berkas in sorted(p for p in asal.rglob("*") if p.is_file()):
                    pembangun.add(berkas, berkas.relative_to(self.akar).as_posix())
            else:
                pembangun.add(asal, asal.relative_to(self.akar).as_posix())
            pembangun.write(tujuan, overwrite=True)
            bentuk = "RAR5 terenkripsi"
        except ImportError:
            penyangga = io.BytesIO()
            with tarfile.open(fileobj=penyangga, mode="w:gz") as tar:
                tar.add(asal, arcname=asal.name)
            tujuan = tujuan.with_suffix(".vlt")
            tujuan.write_bytes(self._enkripsi(penyangga.getvalue(), kata_sandi))
            bentuk = "tar.gz terenkripsi (.vlt; butuh rars untuk RAR asli)"
        self._laporan(
            "rar",
            [
                f"Arsip: {tujuan.name}",
                f"Bentuk: {bentuk}",
                "Kata sandi tidak ditulis ke laporan atau state.",
            ],
        )
        self._catat("rar_aman", tujuan.name)
        return f"📦 Arsip dibuat: {tujuan} ({bentuk})."

    # ------------------------------------------------------------------
    # Pembersihan jejak lokal
    # ------------------------------------------------------------------
    def bersihkan(self, izin_sudah: bool = False) -> str:
        if not izin_sudah and not self._setuju(
            "Hapus jejak pencarian dan riwayat chat pada perangkat ini? [y/N] "
        ):
            return "Dibatalkan — jejak tidak dihapus."
        berkas_hapus = 0
        for item in (self.akar / "jejak").iterdir():
            if item.is_file():
                try:
                    item.unlink()
                    berkas_hapus += 1
                except OSError:
                    pass
        jejak_lama = storage.DATA_DIR / "riwayat-pencarian.json"
        if jejak_lama.exists():
            try:
                jejak_lama.unlink()
                berkas_hapus += 1
            except OSError:
                pass
        pesan_hapus = 0
        if self.tugas is not None:
            data = getattr(self.tugas, "data", None)
            if isinstance(data, dict):
                pesan_hapus = len(data.get("riwayat") or [])
                data["riwayat"] = []
                simpan = getattr(self.tugas, "_simpan_perubahan", None)
                if callable(simpan):
                    simpan()
                else:
                    storage.simpan_data(data)
        with self._kunci:
            self.state["jejak_dihapus"] += berkas_hapus + pesan_hapus
            self._simpan()
        self._laporan(
            "bersih",
            [
                f"File jejak dihapus: {berkas_hapus}",
                f"Pesan riwayat chat dihapus: {pesan_hapus}",
                "Tidak ada jejak yang dikirim ke pihak mana pun.",
            ],
        )
        self._catat("bersihkan", f"{berkas_hapus} file, {pesan_hapus} pesan")
        return (
            f"🧹 Jejak lokal dibersihkan: {berkas_hapus} file, "
            f"{pesan_hapus} pesan riwayat."
        )
