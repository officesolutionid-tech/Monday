"""Diagnostik akses superuser/root, UEFI, dan uji statis APK Monday.

Modul ini **hanya memeriksa dan melaporkan** keadaan perangkat/application:

* identitas pengguna, kernel, perangkat Android, dan firmware (read-only);
* mode boot UEFI/BIOS dan status Secure Boot (tanpa menulis variabel EFI);
* uji statis APK: arsip, manifest, tanda tangan, dan hash SHA-256;
* eksekusi perintah biasa/privileged dengan izin eksplisit per aksi.

Modul ini sengaja **tidak** melakukan rooting, **tidak** unlock bootloader,
**tidak** mengubah firmware/OTA, **tidak** menulis variabel EFI/UEFI, dan
**tidak** menghindari CAPTCHA atau lisensi apa pun.

Pemeriksaan (``status``, ``ringkasan_api``, ``periksa``, ``uefi``) boleh tanpa
izin. Uji APK dan ``jalankan`` wajib melewati izin ``hakakses`` (atau callback
``konfirmasi``). State ringkas ada di ``~/.ai_assisten/data/hakakses.json``;
laporan dan salinan APK ada di ``~/.ai_assisten/workspace/hakakses``.
"""

from __future__ import annotations

import hashlib
import re
import shlex
import shutil
import subprocess
import threading
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import storage

VERSI_HAKAKSES = "0.7.0"
BATAS_DIAGNOSTIK = 5
BATAS_EKSEKUSI = 30
BATAS_RINGKAS = 1800
MAKS_BARIS = 30
GUID_SECURE_BOOT = "8be4df61-93ca-11d2-aa0d-00e098032b8c"
NAMA_EFIVAR = f"SecureBoot-{GUID_SECURE_BOOT}"
META_SHELL = (";", "&", "|", ">", "<", "$(", "${", "`", "\n", "\r", "\x00")

# Perintah yang dilarang keras meskipun pengguna menyetujui: ini menyentuh
# rooting, bootloader, firmware/OTA, atau variabel UEFI.
_DILARANG = re.compile(
    r"(?i)(?:\b(?:root|rooting|rooted|magisk|supersu|kingroot|kingo|twrp|"
    r"unlock|unlocked|unlocking|bootloader|fastboot|odin|flash|flashing|"
    r"fwupdmgr|efivar|bcfg|setenforce|mkfs|wipefs|parted|fdisk|losetup|"
    r"dd|ddrescue|mount|umount|chown|chmod|chattr|setcap|"
    r"reboot|shutdown|poweroff|halt)\b"
    r"|(?:^|\s)(?:sudo\s+)?rm\s+-[a-z]*r"
    r"|/(?:sys/firmware|dev/(?:block|sd|nvme|mmc)|efs|boot|system)(?:/|\b))"
)

BATASAN = (
    "Batasan: read-only secara default, hak elevated hanya dengan izin per aksi; "
    "tidak rooting, tidak unlock bootloader/OTA, tidak mengubah firmware/UEFI, "
    "tidak menulis variabel EFI, dan tidak bypass CAPTCHA/lisensi."
)

PERINTAH_CLI = (
    "hakakses",
    "periksa akses",
    "uefi",
    "uji apk [path]",
    "jalankan root <perintah>",
)


def _keadaan_awal() -> dict[str, Any]:
    return {
        "hakakses": VERSI_HAKAKSES,
        "periksa_terakhir": "",
        "uefi_terakhir": "",
        "apk": [],
        "eksekusi": [],
        "riwayat": [],
    }


def _ringkas(teks: Any, batas: int = BATAS_RINGKAS, baris: int = MAKS_BARIS) -> str:
    """Potong keluaran perintah supaya laporan tetap mudah dibaca."""
    bersih = str(teks or "").strip()
    if not bersih:
        return "-"
    potongan = bersih.splitlines()
    if len(potongan) > baris:
        potongan = potongan[:baris] + [f"… {len(potongan) - baris} baris lagi"]
    hasil = "\n".join(potongan)
    return hasil if len(hasil) <= batas else hasil[:batas] + " …"


def _indent(teks: str, ruang: str = "      ") -> str:
    return "\n".join(ruang + baris for baris in str(teks).splitlines())


def _slug(nama: str) -> str:
    return (
        re.sub(r"[^a-z0-9._-]+", "-", str(nama or "").lower()).strip("-")[:60] or "item"
    )


class HakAkses:
    """Pemeriksa akses, UEFI, dan APK dengan izin eksplisit per tindakan."""

    def __init__(
        self,
        workspace: Path,
        konfirmasi: Callable[[str], bool],
        *,
        izin: Any = None,
    ) -> None:
        self.workspace = Path(workspace)
        self.akar = self.workspace / "hakakses"
        self.konfirmasi = konfirmasi
        self.izin = izin
        self.berkas = storage.DATA_DIR / "hakakses.json"
        self._kunci = threading.RLock()
        for sub in ("laporan", "apk"):
            (self.akar / sub).mkdir(parents=True, exist_ok=True)
        self.state = self._muat()

    # ------------------------------------------------------------------
    # State, izin, dan penulisan
    # ------------------------------------------------------------------
    def _muat(self) -> dict[str, Any]:
        bawaan = _keadaan_awal()
        isi = storage.baca_json(self.berkas, bawaan)
        for kunci, nilai in bawaan.items():
            if isinstance(nilai, list) and not isinstance(isi.get(kunci), list):
                isi[kunci] = []
        return isi

    def _simpan(self) -> None:
        storage.simpan_json(self.berkas, self.state)

    def _setuju(self, detail: str) -> bool:
        """Minta izin. Gagal/tanpa jawaban dianggap tidak menyetujui."""
        try:
            if self.izin is not None and hasattr(self.izin, "minta"):
                return bool(self.izin.minta("hakakses", detail, perangkat="laptop"))
            return bool(self.konfirmasi(detail))
        except Exception:
            return False

    def _catat(self, aksi: str, detail: str) -> None:
        with self._kunci:
            self.state["riwayat"].append(
                {
                    "waktu": datetime.now().isoformat(timespec="seconds"),
                    "aksi": aksi,
                    "detail": str(detail)[:400],
                }
            )
            self.state["riwayat"] = self.state["riwayat"][-100:]
            self._simpan()

    @staticmethod
    def _waktu() -> str:
        return datetime.now().strftime("%Y%m%d-%H%M%S-%f")

    def _tulis(self, relasi: str, isi: str) -> Path:
        akar = self.akar.resolve()
        target = (akar / relasi).resolve()
        if target != akar and akar not in target.parents:
            raise ValueError("Path di luar folder hakakses ditolak.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(isi, encoding="utf-8")
        return target

    def _laporan(self, nama: str, baris: list[str]) -> Path:
        isi = "\n".join(
            [
                f"# Laporan {nama} — Monday {VERSI_HAKAKSES}",
                "",
                f"Waktu: {datetime.now().isoformat(timespec='seconds')}",
                "",
            ]
            + baris
            + ["", "---", BATASAN, ""]
        )
        return self._tulis(f"laporan/{_slug(nama)}-{self._waktu()}.md", isi)

    # ------------------------------------------------------------------
    # Ringkasan
    # ------------------------------------------------------------------
    def status(self) -> str:
        jumlah_apk = len(self.state.get("apk") or [])
        jumlah_jalankan = len(self.state.get("eksekusi") or [])
        return (
            "🔐 Hak akses & diagnostik Monday\n"
            f"   Versi: {VERSI_HAKAKSES} · modus: read-only (default)\n"
            "   Perintah privileged/manipulasi APK: izin per aksi (wajib)\n"
            f"   Uji APK: {jumlah_apk} · eksekusi tercatat: {jumlah_jalankan}\n"
            f"   Workspace: {self.akar}\n"
            f"   {BATASAN}\n"
            f"   Contoh: {', '.join('`' + p + '`' for p in PERINTAH_CLI)}"
        )

    def ringkasan_api(self) -> dict[str, Any]:
        return {
            "versi": VERSI_HAKAKSES,
            "modus": "read-only",
            "izin_privileged": "per aksi",
            "workspace": str(self.akar),
            "berkas": str(self.berkas),
            "jumlah_apk": len(self.state.get("apk") or []),
            "jumlah_eksekusi": len(self.state.get("eksekusi") or []),
            "perintah_cli": list(PERINTAH_CLI),
            "batasan": BATASAN,
        }

    # ------------------------------------------------------------------
    # Pemeriksaan read-only
    # ------------------------------------------------------------------
    def _diagnostik(self, label: str, args: list[str]) -> str:
        """Jalankan satu pemeriksaan; ramah bila alat tidak ada."""
        try:
            hasil = subprocess.run(
                args,
                shell=False,
                capture_output=True,
                text=True,
                timeout=BATAS_DIAGNOSTIK,
                stdin=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            return f"  • {label}: {args[0]} tidak tersedia di perangkat ini."
        except subprocess.TimeoutExpired:
            return f"  • {label}: waktu habis setelah {BATAS_DIAGNOSTIK} detik."
        except (OSError, ValueError) as exc:
            return f"  • {label}: gagal dibaca ({exc})."

        keluaran = _ringkas(hasil.stdout)
        galat = str(hasil.stderr or "").strip()
        if galat:
            keluaran = keluaran + "\n" + _ringkas(galat, batas=400, baris=4)
        if hasil.returncode != 0:
            return f"  • {label} (kode {hasil.returncode}):\n{_indent(keluaran)}"
        return f"  • {label}:\n{_indent(keluaran)}"

    @staticmethod
    def _command_v(nama: str) -> str:
        lokasi = shutil.which(nama)
        return f"  • command -v {nama}: {lokasi or 'tidak ditemukan'}"

    def periksa(self) -> str:
        """Kumpulkan informasi sistem. Tidak meminta izin dan tidak mengubah apa pun."""
        satu: list[tuple[str, list[str]]] = [
            ("id -u", ["id", "-u"]),
            ("whoami", ["whoami"]),
            ("uname -a", ["uname", "-a"]),
            ("adb devices", ["adb", "devices"]),
            ("fastboot devices", ["fastboot", "devices"]),
            ("getprop via adb", ["adb", "shell", "getprop"]),
            ("dmidecode", ["dmidecode"]),
            ("fwupdmgr get-devices", ["fwupdmgr", "get-devices"]),
            ("bootctl status", ["bootctl", "status"]),
            ("lsblk", ["lsblk"]),
        ]
        baris = [
            "🔎 Pemeriksaan akses (read-only, tanpa izin)",
            f"   Versi: {VERSI_HAKAKSES}",
            "",
            "   Hak elevated:",
            self._command_v("sudo"),
            self._command_v("su"),
            "",
            "   Perangkat & firmware:",
        ]
        baris.extend(self._diagnostik(label, args) for label, args in satu)
        baris.extend(
            [
                "",
                "   Pemeriksaan ini hanya membaca; tidak ada perubahan sistem.",
                BATASAN,
            ]
        )
        laporan = self._laporan(
            "periksa",
            [
                "- Hak elevated: lihat `command -v sudo/su` di bawah.",
                "- Alat yang tidak tersedia ditandai, bukan dianggap gagal.",
                "",
                "```text",
                "\n".join(baris),
                "```",
            ],
        )
        with self._kunci:
            self.state["periksa_terakhir"] = datetime.now().isoformat(
                timespec="seconds"
            )
            self._catat("periksa", f"laporan: {laporan}")
        baris.append(f"   Laporan: {laporan}")
        return "\n".join(baris)

    @staticmethod
    def _baca_teks(path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return ""

    def _secure_boot(self) -> str:
        """Baca status Secure Boot dari sysfs/efivar tanpa menulis variabel."""
        efivars = Path("/sys/firmware/efi/efivars")
        for nama in (NAMA_EFIVAR, f"SetupMode-{GUID_SECURE_BOOT}"):
            path = efivars / nama
            try:
                data = path.read_bytes()
            except OSError:
                continue
            nilai = int(data[-1]) if data else 0
            if nama.startswith("SecureBoot"):
                return f"{'aktif' if nilai else 'mati'} (dari sysfs)"
            return f"{'mati (setup mode)' if nilai else 'aktif'} (dari sysfs SetupMode)"
        try:
            hasil = subprocess.run(
                ["efivar", "-n", f"{GUID_SECURE_BOOT}-SecureBoot"],
                shell=False,
                capture_output=True,
                text=True,
                timeout=BATAS_DIAGNOSTIK,
                stdin=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            return "tidak bisa dibaca (efivar tidak tersedia dan sysfs kosong)"
        except subprocess.TimeoutExpired:
            return f"tidak bisa dibaca (efivar waktu habis {BATAS_DIAGNOSTIK} detik)"
        except OSError as exc:
            return f"tidak bisa dibaca ({exc})"
        teks = f"{hasil.stdout or ''}\n{hasil.stderr or ''}".lower()
        if "0x01" in teks or re.search(r"\b01\b", teks):
            return "aktif (dari efivar)"
        if "0x00" in teks or re.search(r"\b00\b", teks):
            return "mati (dari efivar)"
        return "tidak dapat dipastikan dari efivar"

    @staticmethod
    def _nilai_dmidecode(teks: str, kunci: str) -> str:
        for baris in teks.splitlines():
            if baris.strip().lower().startswith(kunci.lower()):
                return baris.split(":", 1)[-1].strip()
        return ""

    def _firmware(self) -> str:
        vendor = versi = rilis = ""
        try:
            hasil = subprocess.run(
                ["dmidecode", "-t", "bios"],
                shell=False,
                capture_output=True,
                text=True,
                timeout=BATAS_DIAGNOSTIK,
                stdin=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            teks = ""
        except subprocess.TimeoutExpired:
            teks = ""
        except OSError:
            teks = ""
        else:
            teks = f"{hasil.stdout or ''}\n{hasil.stderr or ''}"
            vendor = self._nilai_dmidecode(teks, "Vendor:")
            versi = self._nilai_dmidecode(teks, "Version:")
            rilis = self._nilai_dmidecode(teks, "Release Date:")
        if not vendor:
            vendor = self._baca_teks(Path("/sys/class/dmi/id/bios_vendor"))
        if not versi:
            versi = self._baca_teks(Path("/sys/class/dmi/id/bios_version"))
        if not vendor and not versi:
            return "tidak tersedia (dmidecode tidak bisa dibaca; sysfs juga kosong)"
        bagian = []
        if vendor:
            bagian.append(f"vendor {vendor}")
        if versi:
            bagian.append(f"versi {versi}")
        if rilis:
            bagian.append(f"rilis {rilis}")
        return ", ".join(bagian)

    def uefi(self) -> str:
        """Deteksi EFI/BIOS, Secure Boot, dan firmware. Tidak menulis EFI."""
        efi = Path("/sys/firmware/efi").is_dir()
        mode = "EFI (/sys/firmware/efi tersedia)" if efi else "BIOS/legacy"
        secure = self._secure_boot() if efi else "tidak relevan pada mode BIOS"
        firmware = self._firmware()
        baris = [
            "🔐 UEFI & firmware (read-only)",
            f"   Mode boot: {mode}",
            f"   Secure Boot: {secure}",
            f"   Firmware: {firmware}",
            "",
            "   Tidak ada variabel EFI yang ditulis; firmware/UEFI tidak diubah.",
            BATASAN,
        ]
        laporan = self._laporan(
            "uefi",
            [
                f"- Mode boot: {mode}",
                f"- Secure Boot: {secure}",
                f"- Firmware: {firmware}",
                "- Variabel EFI: tidak ada yang ditulis.",
            ],
        )
        with self._kunci:
            self.state["uefi_terakhir"] = datetime.now().isoformat(timespec="seconds")
            self._catat("uefi", f"laporan: {laporan}")
        baris.append(f"   Laporan: {laporan}")
        return "\n".join(baris)

    # ------------------------------------------------------------------
    # Uji statis APK (membutuhkan izin)
    # ------------------------------------------------------------------
    @staticmethod
    def _apk_awal() -> Path:
        return Path(__file__).resolve().parents[1] / "android" / "monday.apk"

    @staticmethod
    def _hash(path: Path) -> str:
        penyerap = hashlib.sha256()
        with path.open("rb") as berkas:
            for potongan in iter(lambda: berkas.read(1024 * 1024), b""):
                penyerap.update(potongan)
        return penyerap.hexdigest()

    @staticmethod
    def _string_axml(data: bytes) -> list[str]:
        potongan = data[:200_000]
        kandidat = [
            x.decode("ascii", "ignore")
            for x in re.findall(rb"[\x20-\x7e]{4,}", potongan)
        ]
        teks16 = potongan.decode("utf-16-le", errors="ignore")
        kandidat.extend(re.findall(r"[\x20-\x7e]{4,}", teks16))
        dilihat: set[str] = set()
        hasil: list[str] = []
        for nilai in kandidat:
            nilai = nilai.strip()
            if nilai and nilai not in dilihat:
                dilihat.add(nilai)
                hasil.append(nilai)
        return hasil

    def _manifest(self, target: Path, data: bytes) -> list[str]:
        baris: list[str] = []
        if not data:
            return ["- Manifest: AndroidManifest.xml tidak ada di dalam APK."]
        try:
            teks = data[:200_000].decode("utf-8")
        except UnicodeDecodeError:
            teks = ""
        if "<manifest" in teks:
            paket = re.search(r"package\s*=\s*['\"]([^'\"]+)", teks)
            versi = re.search(r"android:versionName\s*=\s*['\"]([^'\"]+)", teks)
            baris.append(
                f"- Manifest (teks) package: {paket.group(1) if paket else '-'}"
            )
            baris.append(
                f"- Manifest (teks) versionName: {versi.group(1) if versi else '-'}"
            )

        try:
            hasil = subprocess.run(
                ["aapt", "dump", "badging", str(target)],
                shell=False,
                capture_output=True,
                text=True,
                timeout=BATAS_DIAGNOSTIK,
                stdin=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            baris.append("- aapt tidak tersedia — manifest biner dibaca langsung.")
        except subprocess.TimeoutExpired:
            baris.append(
                f"- aapt waktu habis {BATAS_DIAGNOSTIK} detik — pakai manifest biner."
            )
        except OSError as exc:
            baris.append(f"- aapt gagal dibaca ({exc}) — pakai manifest biner.")
        else:
            keluaran = hasil.stdout or ""
            info = re.search(
                r"package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",
                keluaran,
            )
            if info:
                baris.append(
                    f"- aapt package: {info.group(1)} · kode {info.group(2)} · "
                    f"versi {info.group(3)}"
                )
            label = re.search(r"application-label:'([^']*)'", keluaran)
            sdk = re.search(r"sdkVersion:'([^']+)'", keluaran)
            target_sdk = re.search(r"targetSdkVersion:'([^']+)'", keluaran)
            if label:
                baris.append(f"- aapt label: {label.group(1)}")
            if sdk or target_sdk:
                baris.append(
                    f"- aapt SDK: min {sdk.group(1) if sdk else '-'} · "
                    f"target {target_sdk.group(1) if target_sdk else '-'}"
                )
            izin = re.findall(r"uses-permission: name='([^']+)'", keluaran)
            if izin:
                baris.append("- aapt izin: " + ", ".join(izin[:10]))

        string = self._string_axml(data)
        paket = next(
            (
                s
                for s in string
                if re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]*", s)
                and s.count(".") >= 1
                and not s.startswith("android.")
                and "permission" not in s.lower()
            ),
            "",
        )
        izin_biner = [s for s in string if s.startswith("android.permission.")]
        baris.append(f"- String manifest biner: {len(string)} potongan terbaca.")
        if paket:
            baris.append(f"- Paket terdeteksi dari string: {paket}")
        if izin_biner:
            baris.append("- Izin terdeteksi: " + ", ".join(izin_biner[:10]))
        return baris

    def _tanda_tangan(self, target: Path) -> list[str]:
        try:
            hasil = subprocess.run(
                ["apksigner", "verify", "--print-certs", str(target)],
                shell=False,
                capture_output=True,
                text=True,
                timeout=BATAS_DIAGNOSTIK,
                stdin=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            return ["- apksigner tidak tersedia — verifikasi tanda tangan dilewati."]
        except subprocess.TimeoutExpired:
            return [f"- apksigner waktu habis {BATAS_DIAGNOSTIK} detik."]
        except OSError as exc:
            return [f"- apksigner gagal dijalankan ({exc})."]
        if hasil.returncode == 0:
            return [
                "- apksigner: tanda tangan terverifikasi.",
                "- Sertifikat: " + _ringkas(hasil.stdout, batas=700, baris=8),
            ]
        return [
            "- apksigner: tanda tangan belum terverifikasi — "
            + _ringkas(hasil.stderr or hasil.stdout, batas=400, baris=4)
        ]

    def apk(self, apk_path: str = "") -> str:
        """Uji statis APK: arsip, manifest, tanda tangan, dan SHA-256."""
        nilai = str(apk_path or "").strip()
        target = Path(nilai).expanduser() if nilai else self._apk_awal()
        if not target.is_file():
            return (
                f"📦 APK tidak ditemukan: {target}. "
                "Berikan path APK atau biarkan kosong untuk "
                f"{self._apk_awal()}."
            )
        if not self._setuju(
            f"Uji statis APK '{target.name}' ({target})? File hanya dibaca, "
            "tidak dipasang atau diubah; laporan disimpan di workspace."
        ):
            return "Dibatalkan — APK tidak diuji."

        try:
            sha = self._hash(target)
            with zipfile.ZipFile(target) as bundel:
                rusak = bundel.testzip()
                jumlah = len(bundel.namelist())
                try:
                    manifest = bundel.read("AndroidManifest.xml")
                except KeyError:
                    manifest = b""
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            return f"⚠️ APK tidak bisa dibaca sebagai arsip ZIP: {exc}"

        arsip = (
            f"rusak pada {rusak}" if rusak else f"valid ({jumlah} entri, uji CRC lulus)"
        )
        baris = [
            f"- File: `{target}`",
            f"- Ukuran: {target.stat().st_size} byte",
            f"- SHA-256: `{sha}`",
            f"- Arsip: {arsip}",
            "- Metode: statis saja — APK tidak dipasang, dijalankan, atau dimodifikasi.",
            "",
            "## Manifest",
        ]
        baris.extend(self._manifest(target, manifest))
        baris.extend(["", "## Tanda tangan"])
        baris.extend(self._tanda_tangan(target))

        salinan = self.akar / "apk" / f"{_slug(target.stem)}-{self._waktu()}.apk"
        try:
            shutil.copy2(target, salinan)
            kopi = f"Salinan: `{salinan}`"
        except OSError as exc:
            kopi = f"Salinan gagal dibuat ({exc})."
        laporan = self._laporan("apk", baris + ["", kopi])
        with self._kunci:
            self.state["apk"].append(
                {
                    "waktu": datetime.now().isoformat(timespec="seconds"),
                    "sumber": str(target),
                    "sha256": sha,
                    "arsip": arsip,
                    "laporan": str(laporan),
                }
            )
            self.state["apk"] = self.state["apk"][-20:]
            self._catat("uji_apk", f"{target.name} · {sha[:12]}")
        return (
            f"📦 Uji statis selesai: {target.name}\n"
            f"   SHA-256: `{sha}`\n"
            f"   Arsip: {arsip}\n"
            f"   Laporan: {laporan}\n"
            f"   {BATASAN}"
        )

    # ------------------------------------------------------------------
    # Eksekusi perintah (membutuhkan izin, dengan pagar keamanan)
    # ------------------------------------------------------------------
    def jalankan(self, perintah: str, *, privileged: bool = False) -> str:
        """Jalankan perintah tanpa shell; izin wajib, rooting/unlock dilarang."""
        teks = str(perintah or "").strip()
        if not teks:
            return "⚠️ Perintah kosong — tidak ada yang dijalankan."
        for meta in META_SHELL:
            if meta in teks:
                return (
                    "⛔ Ditolak — perintah mengandung meta shell "
                    f"`{meta}` (; & | > < $() backtick). Tidak ada yang dijalankan."
                )
        if _DILARANG.search(teks):
            return (
                "⛔ Ditolak — perintah termasuk rooting, unlock bootloader/OTA, "
                "flash firmware, atau perubahan UEFI. Tidak ada yang dijalankan."
            )
        if privileged and not (shutil.which("sudo") or shutil.which("su")):
            return (
                "⚠️ Hak elevated diminta, tetapi sudo/su tidak tersedia. "
                "Perintah tidak dijalankan."
            )
        try:
            args = shlex.split(teks)
        except ValueError:
            return "⚠️ Perintah tidak bisa diparsing (tanda kutip belum tertutup)."
        if not args:
            return "⚠️ Perintah kosong — tidak ada yang dijalankan."

        hem = "dengan hak sudo/su" if privileged else "tanpa hak elevated"
        if not self._setuju(
            f"Jalankan perintah {hem}: {teks[:200]}? Keluaran disimpan di workspace. "
            "Tidak untuk rooting/unlock/perubahan firmware."
        ):
            return "Dibatalkan — perintah tidak dijalankan."

        if privileged:
            if shutil.which("sudo") and args[0] not in ("sudo", "su"):
                args = ["sudo"] + args
            elif shutil.which("su") and args[0] not in ("sudo", "su"):
                args = ["su", "-c", " ".join(args)]

        try:
            hasil = subprocess.run(
                args,
                shell=False,
                capture_output=True,
                text=True,
                timeout=BATAS_EKSEKUSI,
                stdin=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            self._catat("jalankan_gagal", f"{teks[:120]} · tidak tersedia")
            return f"⚠️ Perintah '{args[0]}' tidak tersedia di perangkat ini."
        except subprocess.TimeoutExpired:
            self._catat("jalankan_gagal", f"{teks[:120]} · waktu habis")
            return f"⏱️ Perintah waktu habis setelah {BATAS_EKSEKUSI} detik dan dihentikan."
        except OSError as exc:
            self._catat("jalankan_gagal", f"{teks[:120]} · {exc}")
            return f"⚠️ Perintah gagal dijalankan: {exc}"

        status = "berhasil" if hasil.returncode == 0 else f"kode {hasil.returncode}"
        laporan = self._laporan(
            "jalankan",
            [
                f"- Perintah: `{teks}`",
                f"- Hak elevated: {'ya' if privileged else 'tidak'}",
                f"- Status: {status}",
                "- Keluaran:",
                "```text",
                _ringkas(hasil.stdout, batas=4000, baris=80),
                "```",
                "- Galat:",
                "```text",
                _ringkas(hasil.stderr, batas=2000, baris=40),
                "```",
                "- Dijalankan dengan `shell=False`, tanpa meta shell.",
            ],
        )
        with self._kunci:
            self.state["eksekusi"].append(
                {
                    "waktu": datetime.now().isoformat(timespec="seconds"),
                    "perintah": teks[:300],
                    "privileged": bool(privileged),
                    "status": status,
                    "laporan": str(laporan),
                }
            )
            self.state["eksekusi"] = self.state["eksekusi"][-50:]
            self._catat("jalankan", f"{hem}: {teks[:120]}")
        gabungan = _ringkas(
            f"{hasil.stdout or ''}\n{hasil.stderr or ''}".strip() or "(tanpa keluaran)"
        )
        return (
            f"✅ Perintah selesai ({status}).\n"
            f"   Keluaran:\n{_indent(gabungan)}\n"
            f"   Laporan: {laporan}\n"
            f"   {BATASAN}"
        )
