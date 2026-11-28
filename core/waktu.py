"""Parsing tanggal dan jam bahasa Indonesia (natural language)."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

HARI = {
    "senin": 0,
    "selasa": 1,
    "rabu": 2,
    "kamis": 3,
    "jumat": 4,
    "jum'at": 4,
    "sabtu": 5,
    "minggu": 6,
    "ahad": 6,
}

BULAN = {
    "januari": 1,
    "februari": 2,
    "maret": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "agustus": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "desember": 12,
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "jun": 6,
    "jul": 7,
    "agu": 8,
    "ags": 8,
    "sep": 9,
    "okt": 10,
    "nov": 11,
    "des": 12,
}

NAMA_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
NAMA_BULAN = [
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Mei",
    "Jun",
    "Jul",
    "Agu",
    "Sep",
    "Okt",
    "Nov",
    "Des",
]


def format_tanggal(value: date | datetime | str | None) -> str:
    if not value:
        return "-"
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value[:10])
        except ValueError:
            return value
    if isinstance(value, datetime):
        value = value.date()
    return f"{NAMA_HARI[value.weekday()]}, {value.day} {NAMA_BULAN[value.month]} {value.year}"


def parse_tanggal(teks: str, sekarang: datetime | None = None) -> date | None:
    """Kenali 'hari ini', 'besok', 'lusa', nama hari, '12/03', '12 maret 2027'."""
    if not teks:
        return None
    t = teks.lower()
    sekarang = sekarang or datetime.now()
    hari_ini = sekarang.date()

    if re.search(r"\bhari ini\b|\btoday\b", t):
        return hari_ini
    if re.search(r"\bbesok\b|\btomorrow\b", t):
        return hari_ini + timedelta(days=1)
    if re.search(r"\blusa\b", t):
        return hari_ini + timedelta(days=2)
    if re.search(r"\btadi\b|kemarin", t):
        return hari_ini - timedelta(days=1)

    for nama, indeks in HARI.items():
        if re.search(rf"\b{re.escape(nama)}\b", t):
            delta = (indeks - hari_ini.weekday()) % 7
            return hari_ini + timedelta(days=delta or 7)

    # Format angka: 2026-12-05 / 05-12-2026 / 5/12
    iso = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t)
    if iso:
        try:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        except ValueError:
            return None
    slash = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", t)
    if slash:
        d, m = int(slash.group(1)), int(slash.group(2))
        y = int(slash.group(3)) if slash.group(3) else hari_ini.year
        if len(slash.group(3) or "") == 2:
            y += 2000
        try:
            return date(y, m, d)
        except ValueError:
            return None

    # Format kata: "5 desember" / "desember 5" / "5 desember 2027"
    angka = re.search(r"\b(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?\b", t)
    if angka and angka.group(2) in BULAN:
        y = int(angka.group(3)) if angka.group(3) else hari_ini.year
        try:
            return date(y, BULAN[angka.group(2)], int(angka.group(1)))
        except ValueError:
            return None
    kata = re.search(r"\b([a-z]+)\s+(\d{1,2})(?:\s+(\d{4}))?\b", t)
    if kata and kata.group(1) in BULAN:
        y = int(kata.group(3)) if kata.group(3) else hari_ini.year
        try:
            return date(y, BULAN[kata.group(1)], int(kata.group(2)))
        except ValueError:
            return None
    return None


def parse_jam(teks: str) -> str | None:
    """Kenali 'jam 3', 'jam 15:30', 'jam 3 sore', '09.00 pagi'."""
    if not teks:
        return None
    t = teks.lower()
    pola = re.search(
        r"\b(?:jam|pukul|pukulnya|at)\s*(\d{1,2})(?:[.:](\d{2}))?\s*([a-z]*)", t
    )
    if not pola:
        pola = re.search(r"\b(\d{1,2})[.:](\d{2})\s*(pagi|siang|sore|malam|am|pm)\b", t)
    if not pola:
        return None
    jam = int(pola.group(1))
    menit = int(pola.group(2) or 0)
    penanda = pola.group(3) or ""
    if "sore" in penanda or "malam" in penanda or "pm" in penanda:
        if jam < 12:
            jam += 12
    elif "pagi" in penanda or "am" in penanda:
        if jam == 12:
            jam = 0
    elif "siang" in penanda and jam < 10:
        jam += 12
    if not (0 <= jam <= 23 and 0 <= menit <= 59):
        return None
    return f"{jam:02d}:{menit:02d}"


def hari_ini() -> date:
    return datetime.now().date()


def jam_sekarang() -> str:
    return datetime.now().strftime("%H:%M")
