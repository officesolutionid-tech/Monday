"""Identitas & Nomor setara TrueCaller-Pro secara lokal dan opsional online.

Modul ini **bukan** TrueCaller resmi, tidak memakai lisensi pihak ketiga, tidak
menyamar sebagai situs lain, dan tidak mengirim data pihak lain tanpa izin.
Nomor lengkap sengaja tidak disimpan di state maupun laporan: yang disimpan
hanya 4 digit terakhir plus hash. Salinan berkas asli tetap disimpan di folder
``kontak``/``log`` karena memang berasal dari pengguna sendiri.

Semua tulisan memakai ``storage.simpan_json`` (atomik) dan stdlib saja.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import shutil
import threading
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

try:  # Modul inti biasanya ada; tetap beri pesan ramai bila tidak tersedia.
    from . import storage
except Exception:  # pragma: no cover - hanya untuk instalasi rusak
    storage = None  # type: ignore[assignment]

VERSI_IDENTITAS = "0.7.0"

SUBFOLDER = ("kontak", "log", "hasil", "github", "laporan")
EKSTENSI_KONTAK = {".vcf", ".vcard", ".csv", ".json"}
EKSTENSI_LOG = {".json", ".csv", ".xml", ".log"}
BATAS_UNDUHAN = 8 * 1024 * 1024
TIMEOUT_WEB = 10
UA = {"User-Agent": f"Monday-Identitas/{VERSI_IDENTITAS} (stdlib urllib)"}

BATASAN: tuple[str, ...] = (
    "Ini bukan TrueCaller resmi dan tidak memakai lisensi/base data TrueCaller.",
    "Tidak menyamar ke situs mana pun; tidak ada User-Agent atau identitas palsu.",
    "Tidak mengirim data pihak lain ke internet tanpa izin eksplisit.",
    "Laporan dan state tidak menyimpan nomor lengkap, hanya 4 digit terakhir + hash.",
    "Hasil web belum terverifikasi; cocokkan kembali dengan sumber resmi.",
)


# ----------------------------------------------------------------------
# Utilitas kecil (semua stdlib)
# ----------------------------------------------------------------------
def _waktu() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def _waktu_lengkap() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _slug(teks: str, maks: int = 48) -> str:
    return (
        re.sub(r"[^a-z0-9]+", "_", str(teks or "").lower()).strip("_")[:maks] or "item"
    )


def _bersih(teks: Any, batas: int = 120, bawaan: str = "") -> str:
    hasil = re.sub(r"[\x00-\x1f<>]+", " ", str(teks if teks is not None else ""))
    hasil = re.sub(r"\s+", " ", hasil).strip()[:batas]
    return hasil or bawaan


def _nomor_bersih(nilai: Any) -> str:
    mentah = str(nilai if nilai is not None else "")
    angka = re.sub(r"\D", "", mentah)
    if not angka:
        return ""
    return ("+" if mentah.strip().startswith("+") else "") + angka


def _angka(nomor: Any) -> str:
    return re.sub(r"\D", "", str(nomor if nomor is not None else ""))


def _hash_nomor(nomor: Any) -> str:
    return hashlib.sha256(_angka(nomor).encode("utf-8")).hexdigest()[:16]


def _empat_terakhir(nomor: Any) -> str:
    angka = _angka(nomor)
    return angka[-4:] if angka else "????"


def _sampul_nomor(nomor: Any) -> str:
    return f"••••{_empat_terakhir(nomor)}#{_hash_nomor(nomor)[:10]}"


def _redam_nomor(teks: Any) -> str:
    """Samarkan deretan angka panjang (potensi nomor) dalam teks bebas."""
    return re.sub(
        r"(?<!\d)\d{8,}(?!\d)",
        lambda cocok: _sampul_nomor(cocok.group(0)),
        str(teks if teks is not None else ""),
    )


def _redam_token(teks: Any) -> str:
    return re.sub(
        r"(mny_|sk-)[A-Za-z0-9_-]{6,}",
        lambda cocok: cocok.group(1) + "••••",
        str(teks if teks is not None else ""),
    )


def _tag(nama: Any) -> str:
    return str(nama or "").split("}")[-1].lower()


def _cocok_kunci(kunci: str, kata: tuple[str, ...]) -> bool:
    kunci = re.sub(r"[^a-z0-9]", "", str(kunci).lower())
    for calon in kata:
        target = re.sub(r"[^a-z0-9]", "", calon.lower())
        if kunci == target or (len(target) >= 3 and target in kunci):
            return True
    return False


def _ambil(peta: dict[str, Any], *kata: str) -> Any:
    for kunci, nilai in peta.items():
        if _cocok_kunci(str(kunci), kata):
            return nilai
    return ""


def _indeks_kolon(header: list[str], kata: tuple[str, ...]) -> int | None:
    for indeks, nama in enumerate(header):
        if _cocok_kunci(nama, kata):
            return indeks
    return None


def _baris_csv(teks: str) -> list[list[str]]:
    return [
        list(baris)
        for baris in csv.reader(io.StringIO(teks.lstrip("\ufeff")))
        if any(str(sel).strip() for sel in baris)
    ]


def _entri_mentah(
    nama: Any, nomor: Any, waktu: Any = "", jenis: Any = "-"
) -> dict[str, str] | None:
    bersih = _nomor_bersih(nomor)
    if not bersih:
        return None
    return {
        "nama": _bersih(nama, 80, "Tanpa nama"),
        "nomor": bersih,
        "waktu": _bersih(waktu, 60, _waktu_lengkap()),
        "jenis": _bersih(jenis, 30, "-"),
    }


def _dari_vcf(teks: str) -> list[dict[str, str]]:
    baris: list[str] = []
    for fisik in teks.splitlines():
        if fisik[:1] in (" ", "\t") and baris:
            baris[-1] += fisik[1:]
        else:
            baris.append(fisik)

    hasil: list[dict[str, str]] = []
    kartu: dict[str, Any] = {}

    def simpan() -> None:
        if not kartu:
            return
        nama = kartu.get("fn") or kartu.get("n") or "Tanpa nama"
        for tel in kartu.get("tel", []):
            entri = _entri_mentah(nama, tel, kartu.get("waktu", ""), "kontak")
            if entri:
                hasil.append(entri)
        kartu.clear()

    for baris_vcf in baris:
        # vCard: kunci;parameter:nilai
        if baris_vcf.upper().startswith("BEGIN:VCARD"):
            simpan()
            kartu = {"tel": []}
            continue
        if baris_vcf.upper().startswith("END:VCARD"):
            simpan()
            continue
        if ":" not in baris_vcf:
            continue
        kunci, nilai = baris_vcf.split(":", 1)
        kunci = kunci.split(";", 1)[0].strip().lower()
        nilai = nilai.strip()
        if kunci == "tel":
            kartu.setdefault("tel", []).append(nilai)
        elif kunci == "fn":
            kartu["fn"] = nilai
        elif kunci == "n":
            bagian = nilai.split(";")
            keluarga = bagian[0].strip() if bagian else ""
            depan = bagian[1].strip() if len(bagian) > 1 else ""
            kartu["n"] = f"{depan} {keluarga}".strip()
        elif kunci in {"rev", "last-modified"}:
            kartu["waktu"] = nilai
    simpan()
    return hasil


def _dari_csv_kontak(teks: str) -> list[dict[str, str]]:
    baris = _baris_csv(teks)
    if not baris:
        return []
    header = [x.strip().lower() for x in baris[0]]
    i_nama = _indeks_kolon(header, ("nama", "name", "fn", "fullname", "display"))
    i_nomor = _indeks_kolon(
        header, ("nomor", "no", "phone", "tel", "telepon", "mobile", "number")
    )
    i_waktu = _indeks_kolon(header, ("waktu", "time", "date", "tanggal", "timestamp"))
    mulai = 1 if i_nama is not None and i_nomor is not None else 0
    if i_nama is None:
        i_nama = 0
    if i_nomor is None:
        i_nomor = 1 if len(baris[0]) > 1 else None

    hasil: list[dict[str, str]] = []
    for baris_data in baris[mulai:]:
        if i_nomor is None or i_nomor >= len(baris_data):
            continue
        entri = _entri_mentah(
            baris_data[i_nama] if i_nama < len(baris_data) else "",
            baris_data[i_nomor],
            (
                baris_data[i_waktu]
                if i_waktu is not None and i_waktu < len(baris_data)
                else ""
            ),
            "kontak",
        )
        if entri:
            hasil.append(entri)
    return hasil


def _senarai_dari_json(data: Any) -> list[Any]:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for kunci in (
            "kontak",
            "contacts",
            "log",
            "panggilan",
            "data",
            "items",
            "hasil",
        ):
            if isinstance(data.get(kunci), list):
                return data[kunci]
        if data and all(
            isinstance(nilai, (str, int, float)) for nilai in data.values()
        ):
            return [{"nama": kunci, "nomor": nilai} for kunci, nilai in data.items()]
        return [data]
    return []


def _dari_json_kontak(teks: str) -> list[dict[str, str]]:
    hasil: list[dict[str, str]] = []
    for item in _senarai_dari_json(json.loads(teks)):
        if not isinstance(item, dict):
            continue
        nomor = _ambil(
            item, "nomor", "no", "phone", "tel", "telepon", "mobile", "number"
        )
        entri = _entri_mentah(
            _ambil(item, "nama", "name", "fn", "fullname", "display"),
            nomor,
            _ambil(item, "waktu", "time", "date", "tanggal", "timestamp"),
            "kontak",
        )
        if entri:
            hasil.append(entri)
    return hasil


def _parsing_kontak(teks: str, ekstensi: str) -> list[dict[str, str]]:
    if ekstensi in {".vcf", ".vcard"}:
        return _dari_vcf(teks)
    if ekstensi == ".csv":
        return _dari_csv_kontak(teks)
    if ekstensi == ".json":
        return _dari_json_kontak(teks)
    return []


def _dari_csv_log(teks: str) -> list[dict[str, str]]:
    baris = _baris_csv(teks)
    if not baris:
        return []
    header = [x.strip().lower() for x in baris[0]]
    i_nama = _indeks_kolon(header, ("nama", "name", "caller", "from", "nomer"))
    i_nomor = _indeks_kolon(
        header, ("nomor", "no", "phone", "number", "tel", "telepon", "from")
    )
    i_waktu = _indeks_kolon(header, ("waktu", "time", "date", "tanggal", "timestamp"))
    i_jenis = _indeks_kolon(header, ("jenis", "type", "tipe", "direction", "arah"))
    mulai = 1 if i_nomor is not None else 0
    if i_nomor is None:
        i_nomor = 1 if len(baris[0]) > 1 else None
    hasil: list[dict[str, str]] = []
    for baris_data in baris[mulai:]:
        if i_nomor is None or i_nomor >= len(baris_data):
            continue
        entri = _entri_mentah(
            (
                baris_data[i_nama]
                if i_nama is not None and i_nama < len(baris_data)
                else ""
            ),
            baris_data[i_nomor],
            (
                baris_data[i_waktu]
                if i_waktu is not None and i_waktu < len(baris_data)
                else ""
            ),
            (
                baris_data[i_jenis]
                if i_jenis is not None and i_jenis < len(baris_data)
                else "-"
            ),
        )
        if entri:
            hasil.append(entri)
    return hasil


def _dari_json_log(teks: str) -> list[dict[str, str]]:
    hasil: list[dict[str, str]] = []
    for item in _senarai_dari_json(json.loads(teks)):
        if not isinstance(item, dict):
            continue
        nomor = _ambil(
            item,
            "nomor",
            "no",
            "phone",
            "number",
            "tel",
            "telepon",
            "from",
            "caller",
            "panggilan",
        )
        entri = _entri_mentah(
            _ambil(item, "nama", "name", "caller", "from", "nomer"),
            nomor,
            _ambil(item, "waktu", "time", "date", "tanggal", "timestamp", "duration"),
            _ambil(item, "jenis", "type", "tipe", "direction", "arah") or "-",
        )
        if entri:
            hasil.append(entri)
    return hasil


def _dari_xml_log(teks: str) -> list[dict[str, str]]:
    akar = ET.fromstring(teks)
    elemen = list(akar)
    if not elemen:
        elemen = [akar]
    hasil: list[dict[str, str]] = []
    for item in elemen:
        info: dict[str, Any] = {_tag(k): v for k, v in item.attrib.items()}
        for anak in item:
            info[_tag(anak.tag)] = (anak.text or "").strip()
        if not info and (item.text or "").strip():
            info["teks"] = item.text.strip()
        nomor = _ambil(
            info,
            "nomor",
            "no",
            "phone",
            "number",
            "tel",
            "telepon",
            "from",
            "caller",
        )
        if not nomor and "teks" in info:
            nomor = info["teks"]
        entri = _entri_mentah(
            _ambil(info, "nama", "name", "caller", "from"),
            nomor,
            _ambil(info, "waktu", "time", "date", "tanggal", "timestamp", "duration"),
            _ambil(info, "jenis", "type", "tipe", "direction", "arah") or "-",
        )
        if entri:
            hasil.append(entri)
    return hasil


def _dari_log_mentah(teks: str) -> list[dict[str, str]]:
    hasil: list[dict[str, str]] = []
    for baris in teks.splitlines():
        angka = re.findall(r"\+?\d[\d\s().-]{5,}\d", baris)
        if not angka:
            continue
        nomor = angka[0]
        sisa = baris.replace(nomor, " ").strip(" |-–—,")
        bagian = [x.strip() for x in re.split(r"[|;,]", sisa) if x.strip()]
        entri = _entri_mentah(
            bagian[0] if bagian else "",
            nomor,
            bagian[-1] if len(bagian) > 1 else "",
            "-",
        )
        if entri:
            hasil.append(entri)
    return hasil


def _parsing_log(teks: str, ekstensi: str) -> list[dict[str, str]]:
    if ekstensi == ".json":
        return _dari_json_log(teks)
    if ekstensi == ".csv":
        return _dari_csv_log(teks)
    if ekstensi == ".xml":
        return _dari_xml_log(teks)
    if ekstensi == ".log":
        return _dari_log_mentah(teks)
    return []


def _keadaan_awal() -> dict[str, Any]:
    return {
        "versi": 1,
        "identitas": VERSI_IDENTITAS,
        "kontak": {"jumlah": 0, "berkas": [], "terakhir": ""},
        "log": {"jumlah": 0, "berkas": [], "terakhir": ""},
        "cari_online": {},
        "github": {},
        "aliran": [],
        "riwayat": [],
        "terakhir_simpan": "",
    }


class Identitas:
    """Identitas & Nomor: kontak/log lokal, web opsional, GitHub publik, aliran."""

    def __init__(
        self,
        workspace: Path,
        konfirmasi: Callable[[str], bool],
        *,
        izin: Any = None,
        online: Any = None,
        kemampuan: Any = None,
        perangkat: Any = None,
    ) -> None:
        if storage is None:
            raise RuntimeError(
                "Modul inti core.storage tidak tersedia. "
                "Perbaiki pemasangan Monday sebelum memakai Identitas."
            )
        self.workspace = Path(workspace)
        self.akar = self.workspace / "identitas"
        self.konfirmasi = konfirmasi
        self.izin = izin
        self.online = online
        self.kemampuan = kemampuan
        self.perangkat = perangkat
        self.berkas = Path(storage.DATA_DIR) / "identitas.json"
        self._kunci = threading.RLock()

        self.berkas.parent.mkdir(parents=True, exist_ok=True)
        self.akar.mkdir(parents=True, exist_ok=True)
        for sub in SUBFOLDER:
            (self.akar / sub).mkdir(parents=True, exist_ok=True)

        baru = not self.berkas.exists()
        self.state = storage.baca_json(self.berkas, _keadaan_awal())
        for kunci, nilai in _keadaan_awal().items():
            self.state.setdefault(
                kunci, nilai if not isinstance(nilai, dict) else dict(nilai)
            )
        for kunci in ("kontak", "log"):
            if not isinstance(self.state.get(kunci), dict):
                self.state[kunci] = _keadaan_awal()[kunci]
            else:
                for sub_kunci, nilai in _keadaan_awal()[kunci].items():
                    self.state[kunci].setdefault(
                        sub_kunci,
                        list(nilai) if isinstance(nilai, list) else nilai,
                    )
        if baru:
            self._simpan()

    # ------------------------------------------------------------------
    # State, izin, dan path
    # ------------------------------------------------------------------
    def _simpan(self) -> bool:
        try:
            storage.simpan_json(self.berkas, self.state)
            return True
        except Exception:  # pragma: no cover - kegagalan disk ditangani ramai
            return False

    def _catat(self, aksi: str, detail: str) -> None:
        with self._kunci:
            self.state["riwayat"].append(
                {
                    "waktu": _waktu_lengkap(),
                    "aksi": aksi,
                    "detail": _bersih(_redam_nomor(detail), 240),
                }
            )
            self.state["riwayat"] = self.state["riwayat"][-150:]
            self.state["terakhir_simpan"] = _waktu_lengkap()
            self._simpan()

    def _minta_izin(self, detail: str) -> bool:
        """Izin eksplisit. Tidak ada izin diam-diam untuk aksi berisiko."""
        if self.izin is not None and hasattr(self.izin, "minta"):
            try:
                return bool(self.izin.minta("identitas", detail, perangkat="laptop"))
            except Exception:
                return False
        try:
            return bool(self.konfirmasi(detail))
        except Exception:
            return False

    def _resolusi(self, path: Any) -> Path:
        teks = str(path if path is not None else "").strip()
        if not teks or "\x00" in teks:
            raise ValueError("Path tidak valid.")
        if ".." in Path(teks.replace("\\", "/")).parts:
            raise ValueError("Path mengandung '..' ditolak.")
        calon = Path(teks).expanduser()
        if not calon.is_absolute():
            calon = self.workspace / calon
        hasil = calon.resolve()
        akar = self.workspace.resolve()
        if hasil != akar and akar not in hasil.parents:
            raise ValueError("Path di luar workspace ditolak.")
        return hasil

    def _tulis(self, relasi: str, isi: str) -> Path:
        rel = str(relasi or "").replace("\\", "/")
        if not rel or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ValueError("Path tulis tidak sah.")
        target = (self.akar / rel).resolve()
        akar = self.akar.resolve()
        if target != akar and akar not in target.parents:
            raise ValueError("Path tulis di luar folder identitas ditolak.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(isi, encoding="utf-8")
        return target

    def _tambah(self, target: Path, bagian: str) -> Path:
        """Tulis laporan secara bertahap (Append) untuk aliran."""
        hasil = target.resolve()
        akar = self.akar.resolve()
        if hasil != akar and akar not in hasil.parents:
            raise ValueError("Path laporan di luar folder identitas ditolak.")
        hasil.parent.mkdir(parents=True, exist_ok=True)
        with hasil.open("a", encoding="utf-8") as berkas:
            berkas.write(str(bagian).rstrip() + "\n\n")
        return hasil

    def _relatif(self, path: Path) -> str:
        try:
            return Path(path).resolve().relative_to(self.akar.resolve()).as_posix()
        except (ValueError, OSError):
            return Path(path).name

    def _salin(self, sumber: Path, sub: str) -> Path:
        nama = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(sumber).name).strip("._")
        nama = nama or "berkas"
        dasar = Path(nama).stem
        akhiran = Path(nama).suffix
        calon = self.akar / sub / f"{dasar}-{_waktu()}{akhiran}"
        calon.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(sumber), str(calon))
        return calon

    def _baca_indeks(self, sub: str) -> list[dict[str, Any]]:
        berkas = self.akar / sub / "indeks.json"
        if not berkas.exists():
            return []
        try:
            isi = json.loads(berkas.read_text(encoding="utf-8"))
            if isinstance(isi, dict) and isinstance(isi.get("entri"), list):
                return [x for x in isi["entri"] if isinstance(x, dict)]
        except (OSError, ValueError):
            return []
        return []

    def _tulis_indeks(self, sub: str, entri: list[dict[str, Any]]) -> bool:
        berkas = self.akar / sub / "indeks.json"
        isi = {
            "versi": 1,
            "jenis": sub,
            "jumlah": len(entri),
            "entri": entri,
            "catatan": "Nomor lengkap tidak disimpan; hanya 4 digit terakhir + hash.",
        }
        try:
            storage.simpan_json(berkas, isi)
            return True
        except Exception:
            return False

    def _index(
        self, mentah: dict[str, str], jenis: str, salinan: Path
    ) -> dict[str, Any]:
        nomor = mentah.get("nomor", "")
        return {
            "nama": _bersih(mentah.get("nama"), 80, "Tanpa nama"),
            "nomor_hash": _hash_nomor(nomor),
            "empat_terakhir": _empat_terakhir(nomor),
            "sumber": self._relatif(salinan),
            "waktu": _bersih(mentah.get("waktu"), 60, _waktu_lengkap()),
            "jenis": jenis,
            "tipe": _bersih(mentah.get("jenis"), 24, "-"),
        }

    def _redam(self, teks: Any, *nomor: Any) -> str:
        hasil = _redam_nomor(teks)
        label = _sampul_nomor(nomor[0] if nomor else "")
        for nilai in nomor:
            asli = str(nilai if nilai is not None else "").strip()
            if len(asli) >= 4:
                hasil = hasil.replace(asli, label)
        angka = _angka(nomor[0] if nomor else "")
        if len(angka) >= 4:
            hasil = re.sub(r"(?<!\d)" + re.escape(angka) + r"(?!\d)", label, hasil)
        return hasil

    # ------------------------------------------------------------------
    # Status & API
    # ------------------------------------------------------------------
    def status(self) -> str:
        kontak = len(self._baca_indeks("kontak"))
        log = len(self._baca_indeks("log"))
        aktif = bool(getattr(self.online, "aktif", False))
        web = "aktif (opsional)" if aktif else "lokal / tidak tersedia"
        baris = [
            "🪪 Identitas & Nomor — versi " + VERSI_IDENTITAS,
            f"   Kontak: {kontak} entri · log panggilan: {log} entri",
            f"   Workspace: {self.akar}",
            f"   State atomik: {self.berkas}",
            f"   Web: {web} (hanya dipakai setelah izin)",
            "   Perintah: identitas · impor kontak <path> · impor log <path> · "
            "cari nomor <angka> · cari online <angka> · github <repo> <jalur> · aliran <topik>",
            "",
            "Batasan:",
        ]
        baris += [f"   • {batasan}" for batasan in BATASAN]
        return "\n".join(baris)

    def ringkasan_api(self) -> dict[str, Any]:
        perintah = {
            "identitas": (
                "status",
                "Ringkasan modul, jumlah data, dan batasan.",
                False,
            ),
            "impor kontak": (
                "impor_kontak(path)",
                "Impor VCF/CSV/JSON ke kontak/.",
                True,
            ),
            "impor log": ("impor_log(path)", "Impor JSON/CSV/XML log panggilan.", True),
            "cari nomor": (
                "cari(nomor)",
                "Cari offline di kontak/log, maksimal 10.",
                False,
            ),
            "cari online": (
                "cari_online(nomor)",
                "Cari web setelah izin; laporan di hasil/.",
                True,
            ),
            "github": (
                "github(repo, jalur)",
                "Unduh raw file GitHub publik + cache lokal.",
                True,
            ),
            "aliran": (
                "aliran(topik)",
                "Laporan bertahap: web + perangkat + jaringan.",
                True,
            ),
        }
        hasil: dict[str, Any] = {
            "versi": VERSI_IDENTITAS,
            "izin": "identitas",
            "perangkat_izin": "laptop",
            "batasan": list(BATASAN),
            "detail": {
                nama: {
                    "metode": metode,
                    "keterangan": keterangan,
                    "butuh_izin": butuh_izin,
                }
                for nama, (metode, keterangan, butuh_izin) in perintah.items()
            },
        }
        for nama, (metode, _keterangan, _butuh) in perintah.items():
            hasil[nama] = metode
        hasil["metode"] = {
            "status": "status()",
            "ringkasan_api": "ringkasan_api()",
            "impor_kontak": "impor_kontak(path)",
            "impor_log": "impor_log(path)",
            "cari": "cari(nomor)",
            "cari_online": "cari_online(nomor)",
            "github": "github(repo, jalur)",
            "aliran": "aliran(topik)",
        }
        return hasil

    # ------------------------------------------------------------------
    # Impor kontak & log
    # ------------------------------------------------------------------
    def impor_kontak(self, path: Any) -> str:
        try:
            sumber = self._resolusi(path)
        except (ValueError, OSError) as galat:
            return f"⚠️ {_bersih(str(galat), 160)}"
        if not sumber.is_file():
            return f"⚠️ File kontak tidak ditemukan: {sumber.name}"
        ekstensi = sumber.suffix.lower()
        if ekstensi not in EKSTENSI_KONTAK:
            return (
                f"⚠️ Jenis '{ekstensi or 'tanpa ekstensi'}' belum didukung. "
                "Gunakan berkas VCF, CSV, atau JSON."
            )
        izin_detail = f"Impor kontak dari '{sumber.name}' ({ekstensi}) ke workspace identitas? [y/N] "
        if not self._minta_izin(izin_detail):
            return "Dibatalkan — kontak tidak diimpor."
        try:
            teks = sumber.read_text(encoding="utf-8-sig", errors="replace")
            mentah = _parsing_kontak(teks, ekstensi)
            salinan = self._salin(sumber, "kontak")
        except Exception as galat:  # noqa: BLE001 - berkas pengguna bisa apa saja
            return (
                f"⚠️ Gagal membaca kontak ({type(galat).__name__}: "
                f"{_bersih(str(galat), 120)})."
            )

        baru = [self._index(item, "kontak", salinan) for item in mentah]
        semua = self._baca_indeks("kontak") + baru
        if not self._tulis_indeks("kontak", semua):
            return "⚠️ Kontak terbaca, tetapi indeks gagal ditulis. Coba lagi."
        with self._kunci:
            info = self.state["kontak"]
            info["jumlah"] = len(semua)
            info["terakhir"] = _waktu_lengkap()
            if salinan.name not in info["berkas"]:
                info["berkas"].append(salinan.name)
            info["berkas"] = info["berkas"][-50:]
            self._catat(
                "impor_kontak", f"{sumber.name}: {len(baru)} kontak → {salinan.name}"
            )
        pesan = (
            f"📇 Kontak dari **{sumber.name}** terbaca ({len(baru)} entri).\n"
            f"   Salinan asli: `{salinan}`\n"
            f"   Indeks: `{self.akar / 'kontak' / 'indeks.json'}`\n"
            "   Di indeks, nomor hanya disimpan sebagai 4 digit terakhir + hash."
        )
        if baru:
            contoh = ", ".join(
                _bersih(item.get("nama"), 40, "Tanpa nama") for item in baru[:3]
            )
            pesan += f"\n   Contoh: {contoh}" + (" …" if len(baru) > 3 else "")
        else:
            pesan += "\n   Tidak ada entri dengan nomor yang bisa dikenali."
        return pesan

    def impor_log(self, path: Any) -> str:
        try:
            sumber = self._resolusi(path)
        except (ValueError, OSError) as galat:
            return f"⚠️ {_bersih(str(galat), 160)}"
        if not sumber.is_file():
            return f"⚠️ File log tidak ditemukan: {sumber.name}"
        ekstensi = sumber.suffix.lower()
        if ekstensi not in EKSTENSI_LOG:
            return (
                f"⚠️ Jenis '{ekstensi or 'tanpa ekstensi'}' belum didukung. "
                "Gunakan log JSON, CSV, atau XML."
            )
        izin_detail = f"Impor log panggilan dari '{sumber.name}' ({ekstensi}) ke workspace identitas? [y/N] "
        if not self._minta_izin(izin_detail):
            return "Dibatalkan — log tidak diimpor."
        try:
            teks = sumber.read_text(encoding="utf-8-sig", errors="replace")
            mentah = _parsing_log(teks, ekstensi)
            salinan = self._salin(sumber, "log")
        except Exception as galat:  # noqa: BLE001
            return (
                f"⚠️ Gagal membaca log ({type(galat).__name__}: "
                f"{_bersih(str(galat), 120)})."
            )

        baru = [self._index(item, "log", salinan) for item in mentah]
        semua = self._baca_indeks("log") + baru
        if not self._tulis_indeks("log", semua):
            return "⚠️ Log terbaca, tetapi indeks gagal ditulis. Coba lagi."
        with self._kunci:
            info = self.state["log"]
            info["jumlah"] = len(semua)
            info["terakhir"] = _waktu_lengkap()
            if salinan.name not in info["berkas"]:
                info["berkas"].append(salinan.name)
            info["berkas"] = info["berkas"][-50:]
            self._catat(
                "impor_log", f"{sumber.name}: {len(baru)} panggilan → {salinan.name}"
            )
        pesan = (
            f"📞 Log panggilan dari **{sumber.name}** terbaca ({len(baru)} entri panggilan).\n"
            f"   Salinan asli: `{salinan}`\n"
            f"   Indeks: `{self.akar / 'log' / 'indeks.json'}`\n"
            "   Nomor di indeks dibatasi menjadi 4 digit terakhir + hash."
        )
        if baru:
            contoh = ", ".join(
                _bersih(item.get("nama"), 40, "Tanpa nama") for item in baru[:3]
            )
            pesan += f"\n   Contoh: {contoh}" + (" …" if len(baru) > 3 else "")
        else:
            pesan += "\n   Tidak ada panggilan dengan nomor yang bisa dikenali."
        return pesan

    # ------------------------------------------------------------------
    # Pencarian offline & online
    # ------------------------------------------------------------------
    def cari(self, nomor: Any) -> str:
        angka = _nomor_bersih(nomor)
        if not angka:
            return "Sebut nomor yang dicari. Contoh: `cari nomor 081234567890`."
        hashes = _hash_nomor(angka)
        empat = _empat_terakhir(angka)
        derivat = _angka(angka)
        kata = str(nomor or "").strip().lower()

        ditemukan: list[dict[str, Any]] = []
        for sub in ("kontak", "log"):
            for entri in self._baca_indeks(sub):
                cocok = entri.get("nomor_hash") == hashes
                if (
                    not cocok
                    and len(derivat) <= 4
                    and entri.get("empat_terakhir") == empat
                ):
                    cocok = True
                if (
                    not cocok
                    and len(kata) >= 3
                    and not re.search(r"\d", kata)
                    and kata in str(entri.get("nama", "")).lower()
                ):
                    cocok = True
                if cocok:
                    ditemukan.append(
                        {
                            "nama": _bersih(entri.get("nama"), 80, "Tanpa nama"),
                            "sumber": _bersih(entri.get("sumber"), 120, sub),
                            "waktu": _bersih(entri.get("waktu"), 60, "-"),
                            "tipe": _bersih(entri.get("tipe"), 24, "-"),
                            "jenis": entri.get("jenis", sub),
                        }
                    )
        ditemukan.sort(key=lambda item: str(item["waktu"]), reverse=True)
        ditemukan = ditemukan[:10]

        label = _sampul_nomor(angka)
        baris = [f"🔍 Hasil pencarian lokal untuk **{label}**"]
        if not ditemukan:
            baris.append("   Belum ada kecocokan di kontak atau log panggilan.")
        for indeks, item in enumerate(ditemukan, 1):
            baris.append(
                f"   {indeks}. **{item['nama']}** — sumber: `{item['sumber']}` · "
                f"waktu: {item['waktu']} · jenis: {item['jenis']}"
                + (f" ({item['tipe']})" if item["tipe"] != "-" else "")
            )
        baris.append(
            "\n   Pencarian ini murni lokal: tanpa izin, tanpa jaringan, tanpa nomor lengkap di layar."
        )
        return "\n".join(baris)

    def cari_online(self, nomor: Any) -> str:
        angka = _nomor_bersih(nomor)
        if len(_angka(angka)) < 4:
            return "Sebut nomor yang ingin dicari (minimal 4 angka). Contoh: `cari online 081234567890`."
        label = _sampul_nomor(angka)
        if not self._minta_izin(
            f"Kirim nomor {label} ke layanan web untuk mencari identitas? [y/N] "
        ):
            return "Dibatalkan — nomor tidak dikirim ke internet."

        lokal = self.cari(angka)
        web = ""
        sumber = "tidak tersedia"
        if self.online is not None and hasattr(self.online, "cari_web"):
            sumber = "DuckDuckGo/Wikipedia melalui modul online"
            try:
                web = str(self.online.cari_web(angka) or "").strip()
            except Exception as galat:  # noqa: BLE001
                web = (
                    f"(pencarian web gagal: {type(galat).__name__}: "
                    f"{_bersih(str(galat), 100)})"
                )
        else:
            web = "(modul online tidak tersedia; tidak ada nomor yang dikirim)"

        web = self._redam(web, angka, str(nomor))
        lokal = self._redam(lokal, angka, str(nomor))
        isi = (
            f"# Pencarian identitas — {label}\n\n"
            f"Waktu: {_waktu_lengkap()}\n"
            f"Nomor: {label} (nomor lengkap tidak disimpan di laporan ini)\n"
            "Izin: disetujui eksplisit sebelum nomor dikirim ke web.\n\n"
            "## Hasil web\n\n"
            + (web or "(tidak ada hasil)")[:4000]
            + f"\n\nSumber: {sumber}\n\n"
            "## Petunjuk lokal (offline)\n\n"
            + lokal[:4000]
            + "\n\n## Batasan\n\n"
            + "\n".join(f"- {item}" for item in BATASAN)
            + "\n"
        )
        try:
            berkas = self._tulis(f"hasil/cari-{_waktu()}.md", isi)
        except (ValueError, OSError) as galat:
            return f"⚠️ Hasil sudah diperoleh, tetapi laporan gagal ditulis: {galat}"

        with self._kunci:
            self.state["cari_online"][_hash_nomor(angka)] = {
                "waktu": _waktu_lengkap(),
                "empat_terakhir": _empat_terakhir(angka),
                "nomor_hash": _hash_nomor(angka),
                "sumber": sumber,
                "laporan": self._relatif(berkas),
                "ada_hasil": bool(web) and not web.startswith("("),
            }
            self._catat("cari_online", f"{label} → {self._relatif(berkas)}")

        ringkas = web.splitlines()[0][:280] if web else "(tidak ada hasil web)"
        return (
            f"🌐 Pencarian untuk **{label}** selesai.\n"
            f"   {ringkas}\n"
            f"   Laporan: `{berkas}`\n"
            "   Nomor lengkap tidak disimpan di laporan maupun state."
        )

    # ------------------------------------------------------------------
    # GitHub publik + cache lokal
    # ------------------------------------------------------------------
    def github(self, repo: Any, jalur: Any) -> str:
        teks_repo = str(repo if repo is not None else "").strip()
        if "github.com/" in teks_repo:
            alamat = teks_repo if "://" in teks_repo else "https://" + teks_repo
            teks_repo = "/".join(
                [
                    bagian
                    for bagian in urllib.parse.urlparse(alamat).path.split("/")
                    if bagian
                ][:2]
            )
        teks_repo = teks_repo.rstrip("/")
        if teks_repo.lower().endswith(".git"):
            teks_repo = teks_repo[:-4]
        bagian_repo = teks_repo.split("/")
        if len(bagian_repo) != 2 or not all(
            re.fullmatch(r"[A-Za-z0-9_.-]+", bagian) for bagian in bagian_repo
        ):
            return "⚠️ Repo harus berbentuk `pemilik/repo` (atau URL GitHub publik)."
        repo_bersih = "/".join(bagian_repo)

        jalur_bersih = (
            str(jalur if jalur is not None else "").strip().replace("\\", "/")
        )
        if not jalur_bersih or jalur_bersih.startswith("/"):
            return "⚠️ Jalur file harus relatif terhadap repo, misalnya `README.md`."
        if ".." in Path(jalur_bersih).parts:
            return "⚠️ Jalur mengandung '..' ditolak."
        jalur_bersih = re.sub(r"^(\./)+", "", jalur_bersih).strip("/")
        if not jalur_bersih:
            return "⚠️ Jalur file kosong setelah dibersihkan."

        if not self._minta_izin(
            f"Unduh '{jalur_bersih}' dari GitHub publik ({repo_bersih}) ke workspace identitas? [y/N] "
        ):
            return "Dibatalkan — file tidak diunduh."

        aman = "/".join(
            re.sub(r"[^A-Za-z0-9._-]+", "_", bagian).strip("._") or "bagian"
            for bagian in jalur_bersih.split("/")
        )
        target = self.akar / "github" / _slug(repo_bersih, 40) / aman
        try:
            target_resolusi = target.resolve()
            akar = self.akar.resolve()
            if akar not in target_resolusi.parents:
                raise ValueError("Path unduhan di luar folder identitas ditolak.")
        except (ValueError, OSError) as galat:
            return f"⚠️ {_bersih(str(galat), 160)}"

        galal: list[str] = []
        for ref in ("HEAD", "main", "master"):
            url = (
                "https://raw.githubusercontent.com/"
                f"{repo_bersih}/{ref}/{jalur_bersih}"
            )
            try:
                permintaan = urllib.request.Request(url, headers=UA)
                with urllib.request.urlopen(permintaan, timeout=TIMEOUT_WEB) as respons:
                    data = respons.read(BATAS_UNDUHAN + 1)
                if len(data) > BATAS_UNDUHAN:
                    return (
                        f"⚠️ File terlalu besar (>{BATAS_UNDUHAN} byte). "
                        "Unduhan dibatalkan."
                    )
                target_resolusi.parent.mkdir(parents=True, exist_ok=True)
                target_resolusi.write_bytes(data)
                kunci = f"{repo_bersih}::{jalur_bersih}"
                with self._kunci:
                    self.state["github"][kunci] = {
                        "waktu": _waktu_lengkap(),
                        "repo": repo_bersih,
                        "jalur": jalur_bersih,
                        "sumber": url,
                        "berkas": self._relatif(target_resolusi),
                        "ukuran": len(data),
                        "mode": "unduhan",
                    }
                    self._catat(
                        "github", f"{repo_bersih}/{jalur_bersih} ({len(data)} byte)"
                    )
                return (
                    f"📥 File **{Path(jalur_bersih).name}** tersimpan: `{target_resolusi}`\n"
                    f"   Sumber: {url}\n"
                    f"   Ukuran: {len(data)} byte · GitHub publik, tanpa data pribadi."
                )
            except (urllib.error.URLError, OSError, ValueError) as eror:
                galal.append(f"{ref}: {type(eror).__name__}")

        cache = target_resolusi
        if not cache.exists():
            calon = sorted(
                (self.akar / "github" / _slug(repo_bersih, 40)).rglob(
                    Path(jalur_bersih).name
                )
            )
            cache = calon[0] if calon else cache
        if cache.exists():
            with self._kunci:
                self.state["github"][f"{repo_bersih}::{jalur_bersih}"] = {
                    "waktu": _waktu_lengkap(),
                    "repo": repo_bersih,
                    "jalur": jalur_bersih,
                    "sumber": "cache lokal",
                    "berkas": self._relatif(cache),
                    "ukuran": cache.stat().st_size,
                    "mode": "cache",
                }
                self._catat("github_cache", f"{repo_bersih}/{jalur_bersih}")
            return (
                f"📂 Unduhan gagal ({', '.join(galal)}). "
                f"Memakai salinan cache lokal: `{cache}`\n"
                "   Perbarui koneksi bila ingin versi terbaru dari GitHub."
            )
        return (
            "⚠️ Gagal mengunduh dari GitHub publik ("
            + ", ".join(galal)
            + ") dan cache lokal tidak ditemukan. Periksa koneksi atau jalur file."
        )

    # ------------------------------------------------------------------
    # Aliran bertahap
    # ------------------------------------------------------------------
    def _ringkas_objek(self, objek: Any) -> str:
        if objek is None:
            return ""
        if hasattr(objek, "daftar"):
            try:
                data = objek.daftar()
                if isinstance(data, list):
                    bersih: list[str] = []
                    for item in data[:10]:
                        if isinstance(item, dict):
                            item = {
                                kunci: nilai
                                for kunci, nilai in item.items()
                                if not any(
                                    kata in str(kunci).lower()
                                    for kata in ("token", "kunci", "secret")
                                )
                            }
                        bersih.append(str(item)[:180])
                    if bersih:
                        return _redam_token(", ".join(bersih))
            except Exception:
                pass
        for nama_metode in ("ringkas", "status"):
            if hasattr(objek, nama_metode):
                try:
                    keluaran = getattr(objek, nama_metode)()
                    if keluaran:
                        return _redam_token(str(keluaran)[:600])
                except Exception:
                    pass
        return _redam_token(str(objek)[:200])

    def _data_perangkat(self) -> str:
        baris: list[str] = []
        if self.perangkat is not None:
            isi = self._ringkas_objek(self.perangkat)
            baris.append("Perangkat: " + (isi or "tidak ada perangkat terdaftar"))
        if self.kemampuan is not None:
            # ``Kemampuan`` menyimpan manajer perangkat di atribut ``perangkat``.
            manajer = getattr(self.kemampuan, "perangkat", None)
            if manajer is not None and manajer is not self.perangkat:
                isi = self._ringkas_objek(manajer)
                baris.append("Perangkat dari kemampuan: " + (isi or "tidak tersedia"))
            elif hasattr(self.kemampuan, "perangkat_status"):
                try:
                    baris.append(
                        "Perangkat dari kemampuan: "
                        + _redam_token(str(self.kemampuan.perangkat_status())[:600])
                    )
                except Exception as galat:
                    baris.append(
                        f"Perangkat dari kemampuan: gagal dibaca ({type(galat).__name__})"
                    )
        if not baris:
            baris.append(
                "Perangkat: modul perangkat/kemampuan tidak tersedia pada sesi ini."
            )
        return "\n".join(baris)

    def _data_jaringan(self) -> str:
        if self.kemampuan is None:
            return "Jaringan: modul kemampuan tidak tersedia pada sesi ini."
        for nama_metode in ("jaringan_daftar", "jaringan_status"):
            if hasattr(self.kemampuan, nama_metode):
                try:
                    keluaran = str(getattr(self.kemampuan, nama_metode)() or "").strip()
                    return "Jaringan: " + (
                        _redam_token(keluaran[:900]) or "belum ada data"
                    )
                except Exception as galat:  # noqa: BLE001
                    return f"Jaringan: gagal dibaca ({type(galat).__name__})."
        keadaan = getattr(self.kemampuan, "state", None)
        if isinstance(keadaan, dict) and isinstance(keadaan.get("jaringan"), dict):
            jaringan = keadaan["jaringan"]
            target = jaringan.get("target", [])
            perangkat = jaringan.get("perangkat", [])
            return (
                f"Jaringan: {len(target)} target tersimpan, "
                f"{len(perangkat)} perangkat terakhir terdeteksi "
                f"(pindai: {jaringan.get('terakhir_pindai') or '-'})."
            )
        return "Jaringan: belum ada data jaringan lokal."

    def aliran(self, topik: Any) -> str:
        topik_mentah = str(topik if topik is not None else "").strip()
        if not topik_mentah:
            return "Sebut topik aliran. Contoh: `aliran pembaruan perangkat kantor`."
        topik_bersih = self._redam(_bersih(topik_mentah, 100), topik_mentah)
        if not self._minta_izin(
            f"Jalankan aliran '{topik_bersih[:60]}' dengan menggabungkan web, "
            "perangkat, dan jaringan lokal? [y/N] "
        ):
            return "Dibatalkan — aliran tidak dijalankan."

        try:
            berkas = self.akar / "hasil" / f"aliran-{_waktu()}.md"
            self._tambah(
                berkas,
                f"# Aliran — {topik_bersih}\n\n"
                f"Waktu: {_waktu_lengkap()}\n"
                "Mode: laporan bertahap, ditulis sedemi sedikit ke file nyata.\n",
            )
        except (ValueError, OSError) as galat:
            return f"⚠️ Laporan aliran gagal dibuat: {_bersih(str(galat), 160)}"

        # Tahap 1 — web (opsional)
        web = ""
        sumber_web = "tidak tersedia"
        if self.online is not None and hasattr(self.online, "cari_web"):
            sumber_web = "DuckDuckGo/Wikipedia melalui modul online"
            try:
                web = str(self.online.cari_web(topik_mentah) or "").strip()
            except Exception as galat:  # noqa: BLE001
                web = f"(pencarian web gagal: {type(galat).__name__})"
        else:
            web = "(modul online tidak tersedia; aliran tetap berjalan offline)"
        web = _redam_nomor(web)
        try:
            self._tambah(
                berkas,
                "## 1. Hasil web\n\n"
                + (web or "(tidak ada hasil)")[:4000]
                + f"\n\nSumber: {sumber_web}",
            )
        except OSError:
            return f"⚠️ Laporan aliran gagal ditulis (tahap web): `{berkas}`"

        # Tahap 2 — perangkat
        perangkat = _redam_nomor(self._data_perangkat())
        try:
            self._tambah(
                berkas,
                "## 2. Data perangkat\n\n"
                + perangkat
                + "\n\nSumber: modul perangkat / kemampuan (lokal)",
            )
        except OSError:
            return f"⚠️ Laporan aliran gagal ditulis (tahap perangkat): `{berkas}`"

        # Tahap 3 — jaringan
        jaringan = _redam_nomor(self._data_jaringan())
        try:
            self._tambah(
                berkas,
                "## 3. Jaringan lokal\n\n"
                + jaringan
                + "\n\nSumber: modul kemampuan (pindai/target tersimpan)",
            )
        except OSError:
            return f"⚠️ Laporan aliran gagal ditulis (tahap jaringan): `{berkas}`"

        # Tahap 4 — batasan
        batasan_tambahan = (
            "Aliran ini tidak menyamar ke situs, tidak menjanjikan hasil web sebagai "
            "kebenaran, dan hanya memakai perangkat/jaringan yang tersedia di sesi ini.",
        )
        try:
            self._tambah(
                berkas,
                "## 4. Sumber & batasan\n\n"
                + "\n".join(f"- {item}" for item in (*BATASAN, *batasan_tambahan)),
            )
        except OSError:
            return f"⚠️ Laporan aliran gagal ditulis (tahap batasan): `{berkas}`"

        with self._kunci:
            self.state["aliran"].append(
                {
                    "waktu": _waktu_lengkap(),
                    "topik": topik_bersih[:100],
                    "laporan": self._relatif(berkas),
                    "sumber": ["web", "perangkat", "jaringan"],
                }
            )
            self.state["aliran"] = self.state["aliran"][-20:]
            self._catat("aliran", f"{topik_bersih[:60]} → {self._relatif(berkas)}")

        return (
            f"🌊 Aliran **{topik_bersih}** selesai dan ditulis bertahap.\n"
            f"   Laporan: `{berkas}`\n"
            f"   Bagian: web ({sumber_web}), perangkat, jaringan lokal, batasan.\n"
            "   Topik dan laporan sudah disaring dari nomor lengkap."
        )
