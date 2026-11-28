"""Pembaca dokumen + peringkas ekstraktif (tanpa API / tanpa model besar)."""

from __future__ import annotations

import json
import re
import zlib
from html.parser import HTMLParser
from pathlib import Path

from .storage import WORKSPACE

STOPWORDS = set("""
yang di ke dari dan atau dengan untuk pada adalah ini itu ada aku kamu dia kita mereka
nya langkah oleh sebagai dalam setelah sebelum antara sampai sangat lebih paling setiap
sebuah beberapa semua dapat bisa akan sudah sedang telah tidak belum jika maka karena
agar supaya bahwa saat waktu hari ini itu hanya saja juga pun nih deh ya ya
the a an and or of to in on for with is are was were be been being this that these those
it its as at by from into about over under not no if then than so but can will just should
there here have has had do does did i you we they he she my your our their his her
""".split())


class _PenangkapTeks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.bagian: list[str] = []
        self.abaikan = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self.abaikan += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self.abaikan:
            self.abaikan -= 1

    def handle_data(self, data: str) -> None:
        if not self.abaikan and data.strip():
            self.bagian.append(data.strip())


def _dari_pdf(path: Path) -> str:
    """Coba pypdf atau pdfminer bila tersedia, lalu fallback pembaca stream sederhana."""
    try:
        from pypdf import PdfReader  # type: ignore

        return "\n".join(
            halaman.extract_text() or "" for halaman in PdfReader(str(path)).pages
        )
    except ImportError:
        pass
    except Exception:
        pass

    try:
        from pdfminer.high_level import extract_text  # type: ignore

        return extract_text(str(path))
    except ImportError:
        pass
    except Exception:
        pass

    data = path.read_bytes()
    hasil: list[str] = []
    for potongan in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        mentah = potongan.group(1)
        try:
            isi = zlib.decompress(mentah)
        except zlib.error:
            isi = mentah
        for blok in re.finditer(rb"\((?:\\.|[^\\()])*\)", isi):
            token = blok.group(0)[1:-1]
            token = re.sub(
                rb"\\([()\\nrt])",
                lambda m: {b"n": b"\n", b"r": b"\r", b"t": b"\t"}.get(
                    m.group(1), m.group(1)
                ),
                token,
            )
            try:
                hasil.append(token.decode("utf-8"))
            except UnicodeDecodeError:
                hasil.append(token.decode("latin-1", errors="ignore"))
    if not hasil:
        raise ValueError(
            "Tidak bisa membaca isi PDF. Pasang pypdf dengan: pip install pypdf"
        )
    return " ".join(hasil)


def _dari_json(path: Path) -> str:
    objek = json.loads(path.read_text(encoding="utf-8", errors="replace"))

    def jelajah(nilai: object, kedalaman: int = 0) -> list[str]:
        baris: list[str] = []
        indent = "  " * kedalaman
        if isinstance(nilai, dict):
            for k, v in nilai.items():
                if isinstance(v, (dict, list)):
                    baris.append(f"{indent}{k}:")
                    baris.extend(jelajah(v, kedalaman + 1))
                else:
                    baris.append(f"{indent}{k}: {v}")
        elif isinstance(nilai, list):
            for item in nilai:
                if isinstance(item, (dict, list)):
                    baris.extend(jelajah(item, kedalaman + 1))
                else:
                    baris.append(f"{indent}- {item}")
        else:
            baris.append(f"{indent}{nilai}")
        return baris

    return "\n".join(jelajah(objek))


def baca_dokumen(path: str | Path) -> str:
    p = Path(path).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {p}")
    if p.is_dir():
        raise IsADirectoryError(f"Ini folder, bukan file: {p}")
    ekstensi = p.suffix.lower()
    if ekstensi == ".pdf":
        return _dari_pdf(p)
    if ekstensi in {".html", ".htm", ".xml"}:
        parser = _PenangkapTeks()
        parser.feed(p.read_text(encoding="utf-8", errors="replace"))
        return "\n".join(parser.bagian)
    if ekstensi == ".json":
        return _dari_json(p)
    return p.read_text(encoding="utf-8", errors="replace")


def _kalimat(teks: str) -> list[str]:
    # Judul/peluru Markdown bukan kalimat, tapi isinya tetap dipertahankan.
    teks = re.sub(r"(?m)^\s*#{1,6}\s*", "", teks)
    teks = re.sub(r"(?m)^\s*[-*]\s+", "", teks)
    teks = re.sub(r"\s+", " ", teks).strip()
    if not teks:
        return []
    potongan = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])|(?<=[.!?])\s+", teks)
    return [s.strip() for s in potongan if len(s.strip()) > 12] or [teks]


def _kata(teks: str) -> list[str]:
    return [
        k
        for k in re.findall(r"[a-zA-ZÀ-ÿ0-9]+", teks.lower())
        if k not in STOPWORDS and len(k) > 2
    ]


def ringkas(teks: str, jumlah: int = 5) -> str:
    """Peringkasan ekstraktif: skor kata kunci + posisi + angka."""
    kalimat = _kalimat(teks)
    if not kalimat:
        return "(Dokumen kosong atau tidak ada teks yang bisa diringkas.)"
    if len(kalimat) <= jumlah:
        return "\n".join(f"{i}. {s}" for i, s in enumerate(kalimat, 1))

    frekuensi: dict[str, int] = {}
    for s in kalimat:
        for k in _kata(s):
            frekuensi[k] = frekuensi.get(k, 0) + 1

    total = sum(frekuensi.values()) or 1
    skor: list[tuple[float, int]] = []
    for indeks, s in enumerate(kalimat):
        kata = _kata(s)
        bobot = sum(frekuensi.get(k, 0) for k in kata) / total
        bobot += (
            0.06 * (len(kalimat) - indeks) / len(kalimat)
        )  # kalimat awal sedikit diutamakan
        if re.search(r"\d", s):
            bobot += 0.04  # kalimat berisi data/angka biasanya informatif
        skor.append((bobot / (1 + 0.05 * len(kata)), indeks))

    terpilih = sorted(skor, reverse=True)[:jumlah]
    terpilih.sort(key=lambda x: x[1])
    return "\n".join(f"{i}. {kalimat[idx]}" for i, (_, idx) in enumerate(terpilih, 1))


def statistik_teks(teks: str) -> dict[str, int]:
    return {
        "karakter": len(teks),
        "kata": len(re.findall(r"\b\w+\b", teks)),
        "kalimat": len(_kalimat(teks)),
        "baris": len(teks.splitlines()),
    }


def simpan_ringkasan(
    sumber: str | Path,
    ringkasan: str,
    statistik: dict[str, int],
    workspace: Path | None = None,
) -> Path:
    workspace = workspace or WORKSPACE
    folder = workspace / "dokumen"
    folder.mkdir(parents=True, exist_ok=True)
    asal = Path(sumber)
    nama = re.sub(r"[^a-zA-Z0-9_-]+", "_", asal.stem).strip("_") or "dokumen"
    target = folder / f"ringkasan_{nama}.md"
    if target.exists():
        penanda = 2
        while (folder / f"ringkasan_{nama}_{penanda}.md").exists():
            penanda += 1
        target = folder / f"ringkasan_{nama}_{penanda}.md"
    isi = (
        f"# Ringkasan: {asal.name}\n\n"
        f"- Sumber: `{asal}`\n"
        f"- Statistik: {statistik['kata']} kata, {statistik['kalimat']} kalimat, "
        f"{statistik['baris']} baris\n\n"
        f"## Isi ringkasan\n\n{ringkasan}\n"
    )
    target.write_text(isi, encoding="utf-8")
    return target
