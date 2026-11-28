"""Sistem AI terpadu Monday: Claude, DeepSeek, Grok, Meta, Canva, Kimi,
Qwen3, AIpreneur, chatbot, video generator, dan summary AI.

Default tetap lokal: tiap sistem punya implementasi nyata yang menghasilkan
file. Bila mode online aktif dan API key sistem tersedia, jawaban diambil dari
penyedia terkait; bila gagal, otomatis jatuh ke implementasi lokal.
"""

from __future__ import annotations

import ast
import csv
import io
import json
import os
import re
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import docs
from .video import PembuatVideo

# nama -> (label, env API key, endpoint, model, gaya)
SISTEM: dict[str, dict[str, str]] = {
    "claude": {
        "label": "Claude Pro",
        "env": "ANTHROPIC_API_KEY",
        "base": "https://api.anthropic.com/v1",
        "model": "claude-3-5-sonnet-latest",
        "gaya": "analisis mendalam, terstruktur, hati-hati",
    },
    "deepseek": {
        "label": "DeepSeek",
        "env": "DEEPSEEK_API_KEY",
        "base": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "gaya": "reasoning kode dan algoritma",
    },
    "grok": {
        "label": "Grok",
        "env": "XAI_API_KEY",
        "base": "https://api.x.ai/v1",
        "model": "grok-3",
        "gaya": "riset terkini dan sudut pandang segar",
    },
    "meta": {
        "label": "Meta AI / Llama",
        "env": "META_API_KEY",
        "base": "https://api.llama.com/v1",
        "model": "llama-3.3-70b-instruct",
        "gaya": "percakapan ramah dan persona sosial",
    },
    "canva": {
        "label": "Canva-style Designer",
        "env": "",
        "base": "",
        "model": "svg-lokal",
        "gaya": "desain poster/slide SVG nyata",
    },
    "kimi": {
        "label": "Kimi K3",
        "env": "MOONSHOT_API_KEY",
        "base": "https://api.moonshot.cn/v1",
        "model": "kimi-k3",
        "gaya": "konteks panjang dan ringkasan dokumen besar",
    },
    "qwen3": {
        "label": "Qwen3",
        "env": "DASHSCOPE_API_KEY",
        "base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen3-235b-a22b",
        "gaya": "multibahasa dan teknis",
    },
    "aipreneur": {
        "label": "AIpreneur",
        "env": "",
        "base": "",
        "model": "lokal",
        "gaya": "rencana bisnis dan validasi ide",
    },
    "chatbot": {
        "label": "AI Chatbot",
        "env": "",
        "base": "",
        "model": "lokal",
        "gaya": "persona chatbot yang bisa dipakai ulang",
    },
    "video": {
        "label": "AI Video Generator",
        "env": "",
        "base": "",
        "model": "ffmpeg-lokal",
        "gaya": "storyboard, frame, narasi, MP4",
    },
    "summary": {
        "label": "Summary AI",
        "env": "",
        "base": "",
        "model": "ekstraktif-lokal",
        "gaya": "ringkasan eksekutif + poin tindakan",
    },
    "gemini": {
        "label": "Gemini Data Insight",
        "env": "GEMINI_API_KEY",
        "base": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.0-flash",
        "gaya": "analisis data tabular + visualisasi SVG",
    },
    "mistral": {
        "label": "Mistral Code Audit",
        "env": "MISTRAL_API_KEY",
        "base": "https://api.mistral.ai/v1",
        "model": "mistral-large-latest",
        "gaya": "audit kode statis + saran refaktor",
    },
    "mermaid": {
        "label": "Diagram AI / Mermaid",
        "env": "OPENAI_API_KEY",
        "base": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "gaya": "peta alur node + panah, rapi dan bisa dikoreksi",
    },
}

# Sistem ini tetap menghasilkan file lokal walaupun mode online aktif;
# catatan API (bila ada) disisipkan ke dalam file, bukan menggantikannya.
SISTEM_BERKAS = {"gemini", "mistral", "mermaid"}

ALIAS: dict[str, str] = {
    "claude pro": "claude",
    "claude": "claude",
    "deepseek": "deepseek",
    "deep seek": "deepseek",
    "grok": "grok",
    "x ai": "grok",
    "meta ai": "meta",
    "meta": "meta",
    "llama": "meta",
    "canva": "canva",
    "desain": "canva",
    "poster": "canva",
    "kimi k3": "kimi",
    "kimi": "kimi",
    "moonshot": "kimi",
    "qwen3": "qwen3",
    "qwen 3": "qwen3",
    "qwen": "qwen3",
    "ai preneur": "aipreneur",
    "aipreneur": "aipreneur",
    "preneur": "aipreneur",
    "ai chatbot": "chatbot",
    "chatbot": "chatbot",
    "bot": "chatbot",
    "ai video generator": "video",
    "video generator": "video",
    "video": "video",
    "summary ai": "summary",
    "ringkas ai": "summary",
    "summary": "summary",
    "gemini": "gemini",
    "gemini ai": "gemini",
    "google ai": "gemini",
    "bard": "gemini",
    "mistral": "mistral",
    "mistral ai": "mistral",
    "audit kode": "mistral",
    "review kode": "mistral",
    "mermaid": "mermaid",
    "diagram": "mermaid",
    "diagram ai": "mermaid",
    "peta alur": "mermaid",
    "flowchart": "mermaid",
}


class ManajerAISistem:
    def __init__(
        self,
        konfigurasi: dict[str, Any],
        online: Any = None,
        workspace: Path | None = None,
        izin: Any = None,
        auto: bool = False,
        peminta: Any = None,
    ):
        self.konfigurasi = konfigurasi
        self.online = online
        self.workspace = Path(workspace or Path.home() / ".ai_assisten" / "workspace")
        self.izin = izin
        self.auto = bool(auto)
        self._auto_thread = threading.local()
        self.peminta = peminta
        self.akar = self.workspace / "ai"
        self.akar.mkdir(parents=True, exist_ok=True)
        self.video = PembuatVideo(
            self.workspace, konfigurasi, izin=izin, auto=self.auto, peminta=peminta
        )

    # ------------------------------------------------------------------
    @staticmethod
    def slug(teks: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", str(teks).lower()).strip("_")[:32] or "hasil"

    @staticmethod
    def _esc(teks: str) -> str:
        return (
            str(teks)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    @staticmethod
    def normal(nama: str) -> str:
        kunci = re.sub(r"\s+", " ", str(nama or "").strip().lower())
        if kunci in ALIAS:
            return ALIAS[kunci]
        for alias, nilai in ALIAS.items():
            if kunci.startswith(alias + " ") or kunci.endswith(" " + alias):
                return nilai
        return kunci if kunci in SISTEM else ""

    @contextmanager
    def auto_sementara(self, nilai: bool):
        """Auto-izin hanya untuk utas/permintaan ini, bukan state global."""
        ada = hasattr(self._auto_thread, "auto")
        lama = getattr(self._auto_thread, "auto", False)
        self._auto_thread.auto = bool(nilai)
        try:
            yield
        finally:
            if ada:
                self._auto_thread.auto = lama
            else:
                delattr(self._auto_thread, "auto")

    def _izin(self, detail: str) -> bool:
        if getattr(self._auto_thread, "auto", self.auto) or self.izin is None:
            return True
        perangkat = self.peminta() if callable(self.peminta) else "laptop"
        if hasattr(self.izin, "minta"):
            return bool(self.izin.minta("bangun", detail, perangkat=perangkat))
        return bool(self.izin(detail))

    def _tulis(self, relatif: str, isi: str) -> str:
        target = self.akar / relatif
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(isi.rstrip() + "\n", encoding="utf-8")
        try:
            tampil = str(target.resolve().relative_to(self.workspace.resolve()))
        except ValueError:
            tampil = str(target)
        return tampil

    def _dokumen(self, perintah: str) -> tuple[str, str]:
        cocok = re.search(
            r"([\w./~\\-]+\.(?:pdf|txt|md|csv|json|html?|py|log))\b", perintah, re.I
        )
        if not cocok:
            return "", perintah.strip()
        nama = cocok.group(1)
        p = Path(nama).expanduser()
        if not p.is_absolute() and not p.exists():
            p = self.workspace / nama
        try:
            return str(p), docs.baca_dokumen(p)
        except (OSError, ValueError):
            return "", perintah.strip()

    def _catatan_online(self, info: dict[str, str], topik: str) -> str:
        """Catatan singkat dari API sistem; kosong bila offline/gagal."""
        env = info.get("env", "")
        if not (
            self.online is not None
            and getattr(self.online, "aktif", False)
            and env
            and os.getenv(env, "").strip()
        ):
            return ""
        try:
            return str(
                self.online.tanya_llm(
                    f"Kamu berperan sebagai {info['label']} dengan gaya {info['gaya']}. "
                    "Tulis satu paragraf maksimal 80 kata yang bisa disisipkan ke dalam "
                    "file hasil. Jawab dalam bahasa yang sama dengan topik.\n\n"
                    + topik,
                    [],
                    kunci=os.getenv(env, "").strip(),
                    base=info.get("base", ""),
                    model=info.get("model", ""),
                )
            ).strip()
        except Exception:
            return ""

    # ------------------------------------------------------------------
    def daftar(self) -> str:
        aktif = str(self.konfigurasi.get("sistem_ai_aktif", "") or "-")
        baris = [f"🧠 Sistem AI Monday (aktif: **{aktif}**)", ""]
        for kunci, info in SISTEM.items():
            env = info["env"]
            kunci_api = bool(env and os.getenv(env, "").strip())
            status = "online siap" if kunci_api else "lokal"
            baris.append(
                f"  {kunci:10} {info['label']:22} [{status:11}] — {info['gaya']}"
            )
        baris += [
            "",
            "Pakai: `claude <topik>`, `deepseek <fungsi>`, `grok <topik>`, `canva poster <topik>`,",
            "       `kimi ringkas <file>`, `qwen3 <topik>`, `aipreneur <ide>`, `chatbot <nama>`,",
            "       `video generator <topik>`, `ringkas ai <file>`, `gemini <file.csv>`,",
            "       `audit kode <file.py>`, `peta alur <langkah>`.",
            "Aktifkan API key lewat `atur env NAMA_API_KEY kunci`, lalu `mode online`.",
            "Tanpa API key semua sistem tetap menghasilkan file nyata secara lokal.",
        ]
        return "\n".join(baris)

    def pilih(self, nama: str) -> str:
        kunci = self.normal(nama)
        if not kunci:
            return "Sistem tidak dikenal. Ketik `sistem ai` untuk melihat daftar."
        self.konfigurasi["sistem_ai_aktif"] = kunci
        from .storage import simpan_konfigurasi

        simpan_konfigurasi(self.konfigurasi)
        return f"✅ Sistem AI aktif: **{SISTEM[kunci]['label']}**"

    def kenali(self, teks: str) -> tuple[str, str]:
        """Kembalikan (kunci sistem, sisa perintah) dari awal kalimat."""
        kalimat = str(teks or "").strip()
        if not kalimat:
            return "", ""
        kunci = self.normal(kalimat)
        if not kunci:
            return "", kalimat
        untuk = sorted(ALIAS, key=len, reverse=True)
        for alias in untuk:
            if ALIAS[alias] == kunci and kalimat.lower().startswith(alias):
                return kunci, kalimat[len(alias) :].strip(" .,!:")
        return kunci, ""

    def jalankan(self, nama: str, perintah: str = "") -> str:
        if not nama.strip() and perintah.strip().lower() in {
            "sistem ai",
            "daftar ai",
            "ai",
            "daftar sistem",
        }:
            return self.daftar()
        kunci, sisa = self.kenali(nama or perintah)
        topik = sisa or (perintah.strip() if perintah.strip() != nama.strip() else "")
        if not kunci:
            if not topik:
                return self.daftar()
            kunci = str(self.konfigurasi.get("sistem_ai_aktif", "") or "").strip()
            if kunci not in SISTEM:
                return self.daftar()
        info = SISTEM[kunci]
        topik = topik or info["label"]

        if not self._izin(f"Jalankan sistem {info['label']}: {topik[:100]}"):
            return "Dibatalkan (izin sistem AI ditolak)."

        if (
            kunci not in SISTEM_BERKAS
            and self.online is not None
            and getattr(self.online, "aktif", False)
            and info["env"]
            and os.getenv(info["env"], "").strip()
        ):
            try:
                jawaban = self.online.tanya_llm(
                    f"Kamu berperan sebagai {info['label']} dengan gaya {info['gaya']}. "
                    f"Jawab singkat, jelas, dalam bahasa yang sama dengan pertanyaan.\n\n{topik}",
                    [],
                )
                return f"🌐 {info['label']}: {jawaban}"
            except Exception:
                pass  # jatuh ke implementasi lokal

        peta = {
            "claude": self._claude,
            "deepseek": self._deepseek,
            "grok": self._grok,
            "meta": self._meta,
            "canva": self._canva,
            "kimi": self._kimi,
            "qwen3": self._qwen3,
            "aipreneur": self._aipreneur,
            "chatbot": self._chatbot,
            "video": self._video,
            "summary": self._summary,
            "gemini": self._gemini,
            "mistral": self._mistral,
            "mermaid": self._mermaid,
        }
        return peta[kunci](topik)

    # ------------------------------------------------------------------
    # Implementasi lokal (selalu menghasilkan file nyata)
    def _claude(self, topik: str) -> str:
        isi = f"""# Analisis Mendalam — {topik}

_Dibuat Monday dengan gaya Claude Pro (lokal)._

## 1. Konteks
{topik} perlu dipahami dari tujuan akhir, bukan sekadar daftar tugas. Tuliskan siapa yang terdampak dan apa yang berubah bila berhasil.

## 2. Tujuan & kriteria selesai
- Tujuan utama: (tulis satu kalimat terukur)
- Kriteria selesai: (mis. file/status yang bisa diverifikasi)
- Batasan: waktu, dana, dan akses yang tersedia

## 3. Faktor kritis
1. Informasi paling menentukan: …
2. Ketergantungan utama: …
3. Asumsi yang perlu diuji: …

## 4. Risiko & mitigasi
| Risiko | Dampak | Mitigasi |
|---|---|---|
| Data belum lengkap | Keputusan meleset | Kumpulkan sumber sebelum memutus |
| Ruang lingkup melebar | Waktu habis | Batasi pada MVP |

## 5. Rekomendasi
Mulai dari langkah paling murah yang bisa dibalik. Uji satu asumsi, ukur hasilnya, lalu baru tambahkan kompleksitas.

## 6. Rencana 7 hari
- Hari 1–2: riset & batasan
- Hari 3–4: draf solusi
- Hari 5: uji kecil
- Hari 6: perbaiki
- Hari 7: finalisasi & simpan hasil
"""
        return f"🧠 Analisis Claude-style dibuat: `{self._tulis(f'claude/analisis_{self.slug(topik)}.md', isi)}`"

    def _deepseek(self, topik: str) -> str:
        nama = self.slug(topik)
        isi = f'''#!/usr/bin/env python3
"""Modul {topik} — kerangka DeepSeek-style (lokal, bisa dikoreksi)."""

from __future__ import annotations


def selesaikan(data: list[str]) -> list[str]:
    """Selesaikan {topik}.

    TODO: ganti implementasi contoh ini dengan logika asli.
    """
    if not data:
        return []
    return [str(item).strip() for item in data if str(item).strip()]


def uji() -> None:
    assert selesaikan([" a ", "", "b"]) == ["a", "b"]
    assert selesaikan([]) == []
    print("semua uji lulus")


if __name__ == "__main__":
    uji()
'''
        return f"🧠 Modul DeepSeek-style dibuat: `{self._tulis(f'deepseek/{nama}.py', isi)}`"

    def _grok(self, topik: str) -> str:
        ringkasan = ""
        if self.online is not None and getattr(self.online, "aktif", False):
            try:
                ringkasan = self.online.cari_web(topik)
            except Exception:
                ringkasan = ""
        isi = f"""# Riset Grok-style — {topik}

_Dibuat Monday. {'Sumber web terakhir disertakan di bawah.' if ringkasan else 'Mode online mati; isi ini kerangka riset lokal.'}_

## Pertanyaan tajam
1. Apa yang berubah tentang **{topik}** dalam 12 bulan terakhir?
2. Siapa yang paling diuntungkan dan siapa yang dirugikan?
3. Apa narasi yang paling sering dipakai orang, dan apa yang tidak mereka katakan?

## Sudut pandang alternatif
- Dari sisi pengguna awam: …
- Dari sisi pelaku industri: …
- Dari sisi regulator: …

## Data terkini
{ringkasan or 'Nyalakan `mode online` lalu ulangi perintah untuk mengambil ringkasan web.'}

## Langkah verifikasi
- Cek tanggal sumber.
- Bandingkan dua sumber independen.
- Tulis kesimpulan satu paragraf.
"""
        return f"🧠 Riset Grok-style dibuat: `{self._tulis(f'grok/riset_{self.slug(topik)}.md', isi)}`"

    def _meta(self, topik: str) -> str:
        persona = {
            "nama": topik[:60],
            "versi": "1.0",
            "gaya": "ramah, ringkas, empati",
            "bahasa": "id-ID",
            "sapaan": "Halo! Ada yang bisa saya bantu hari ini?",
            "aturan": [
                "Jawab maksimal 3 paragraf",
                "Tanyakan satu pertanyaan lanjutan bila informasi kurang",
                "Jangan mengaku sebagai manusia",
            ],
            "contoh": [
                {"user": "Halo", "assisten": "Halo! Cerita dong, mau kerjakan apa?"},
            ],
        }
        isi = json.dumps(persona, ensure_ascii=False, indent=2)
        return f"🧠 Persona Meta-style dibuat: `{self._tulis(f'meta/persona_{self.slug(topik)}.json', isi)}`"

    def _canva(self, topik: str) -> str:
        judul = self._esc(topik[:48])
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">
  <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0%" stop-color="#7c8cff"/><stop offset="100%" stop-color="#b06bff"/>
  </linearGradient></defs>
  <rect width="1200" height="675" fill="#0b1020"/>
  <rect x="40" y="40" width="1120" height="595" rx="40" fill="url(#g)" opacity="0.22"/>
  <circle cx="990" cy="150" r="190" fill="#3ddc97" opacity="0.18"/>
  <text x="100" y="210" fill="#9fb0ff" font-size="30" font-family="sans-serif">DESAIN BY MONDAY</text>
  <text x="100" y="360" fill="#ffffff" font-size="74" font-weight="bold" font-family="sans-serif">{judul}</text>
  <text x="100" y="440" fill="#e8edff" font-size="32" font-family="sans-serif">Poster/slide siap diedit · SVG nyata</text>
  <rect x="100" y="520" width="260" height="64" rx="18" fill="#7c8cff"/>
  <text x="140" y="562" fill="#ffffff" font-size="26" font-family="sans-serif">Pelajari lagi →</text>
</svg>
"""
        slug = self.slug(topik)
        svg_path = self._tulis(f"canva/{slug}.svg", svg)
        html = f"""<!doctype html><html lang="id"><meta charset="utf-8">
<title>{judul}</title><style>body{{margin:0;background:#0b1020;display:grid;place-items:center;min-height:100vh}}
img{{width:min(1200px,96vw);border-radius:20px;box-shadow:0 24px 80px #0008}}</style>
<img src="{slug}.svg" alt="{judul}"></html>"""
        html_path = self._tulis(f"canva/{slug}.html", html)
        return f"🎨 Desain Canva-style dibuat: `{svg_path}` + pratinjau `{html_path}`"

    def _kimi(self, topik: str) -> str:
        path, isi = self._dokumen(topik)
        potong = isi[:24000]
        ringkasan = (
            docs.ringkas(potong, 12)
            if potong.strip()
            else "(tidak ada teks untuk diringkas)"
        )
        kalimat = docs._kalimat(potong)
        Bab = "\n".join(f"{i}. {kalimat[i][:140]}" for i in range(min(len(kalimat), 8)))
        isi_md = f"""# Ringkasan Konteks Panjang — Kimi K3 style

Sumber: `{path or 'teks perintah'}` · {docs.statistik_teks(potong)['kata']} kata diproses.

## Ringkasan eksekutif
{ringkasan}

## Kerangka isi (8 bagian awal)
{Bab or '-'}

## Hal yang perlu ditindaklanjuti
- [ ] Verifikasi angka/tanggal penting
- [ ] Tandai bagian yang kurang jelas
- [ ] Simpan versi final ke workspace
"""
        dasar = Path(path).stem if path else topik
        return f"🧠 Ringkasan Kimi-style dibuat: `{self._tulis(f'kimi/ringkasan_{self.slug(dasar)}.md', isi_md)}`"

    def _qwen3(self, topik: str) -> str:
        isi = f"""# Qwen3-style — {topik}

_Dibuat lokal. Jika mode online aktif dengan `DASHSCOPE_API_KEY`, jawaban diambil dari Qwen3._

## Penjelasan ringkas
{topik} dapat dijelaskan dalam tiga lapisan: apa, mengapa, dan bagaimana.

## Glosarium
| Istilah | Arti singkat |
|---|---|
| {topik[:30]} | Topik utama yang dibahas |
| Konteks | Kondisi yang memengaruhi makna |
| Implementasi | Cara menerapkan di dunia nyata |

## Contoh penggunaan
1. Tuliskan tujuan dalam satu kalimat.
2. Uraikan menjadi 3 langkah.
3. Ukur hasilnya.

## Terjemahan bila diperlukan
Gunakan perintah `mode online` + `DASHSCOPE_API_KEY` untuk terjemahan yang lebih akurat.
"""
        return f"🧠 Catatan Qwen3-style dibuat: `{self._tulis(f'qwen3/catatan_{self.slug(topik)}.md', isi)}`"

    def _aipreneur(self, topik: str) -> str:
        isi = f"""# Rencana AIpreneur — {topik}

## 1. Masalah
Siapa yang merasakan masalah ini, seberapa sering, dan apa biayanya saat ini?

## 2. Solusi minimum (MVP)
- Fitur inti: {topik} dalam bentuk paling sederhana
- Janji nilai: hasil terasa dalam < 10 menit pertama
- Bukti: satu pengguna mencoba dan mau pakai lagi

## 3. Pasar & segmentasi
| Segmen | Kebutuhan | Kanal |
|---|---|---|
| Awal | … | Komunitas / DM |
| Lanjutan | … | Marketplace / SEO |

## 4. Model pendapatan
- Freemium → langganan
- Paket jasa setup
- Lisensi untuk tim

## 5. Validasi 30 hari
1. Wawancara 10 calon pengguna
2. Buat landing page + formulir
3. Uji 3 harga
4. Catat tingkat konversi

## 6. Metrik utama
Aktivasi · retensi 7 hari · konversi · CAC.

## 7. Langkah besok
Tulis satu kalimat penawaran dan kirim ke 5 orang.
"""
        return f"🚀 Rencana AIpreneur dibuat: `{self._tulis(f'aipreneur/rencana_{self.slug(topik)}.md', isi)}`"

    def _chatbot(self, topik: str) -> str:
        data = {
            "nama": topik[:60],
            "versi": "1.0",
            "bahasa": "id-ID",
            "sapaan": f"Halo, saya {topik[:40]}. Ada yang bisa saya bantu?",
            "gaya": "ramah, singkat, tidak mengaku manusia",
            "maks_kalimat": 3,
            "intents": [
                {"pola": ["halo", "hai"], "jawaban": "Halo! Mau bahas apa hari ini?"},
                {
                    "pola": ["bisa apa"],
                    "jawaban": "Saya bisa menjawab pertanyaan dan mencatat tugas.",
                },
                {"pola": ["terima kasih"], "jawaban": "Sama-sama!"},
            ],
            "jawaban_fallback": "Saya belum yakin. Bisa dijelaskan ulang?",
            "pemakaian": "Salin file ini ke config bot Anda, atau pakai lewat Monday CLI.",
        }
        return f"🤖 Persona chatbot dibuat: `{self._tulis(f'chatbot/{self.slug(topik)}.json', json.dumps(data, ensure_ascii=False, indent=2))}`"

    def _video(self, topik: str) -> str:
        return self.video.buat(topik)

    def _summary(self, topik: str) -> str:
        path, isi = self._dokumen(topik)
        teks = isi or topik
        if not teks.strip():
            return "Sebut file atau teks yang ingin diringkas. Contoh: `ringkas ai laporan.pdf`."
        ringkasan = docs.ringkas(teks, 8)
        stat = docs.statistik_teks(teks)
        kalimat = docs._kalimat(teks)
        poin = (
            "\n".join(f"- {k[:160]}" for k in kalimat[:8])
            or "- (tidak ada kalimat terdeteksi)"
        )
        isi_md = f"""# Ringkasan AI — {Path(path).name if path else 'teks'}

## Eksekutif
{ringkasan}

## Statistik
- Kata: {stat['kata']} · Kalimat: {stat['kalimat']} · Karakter: {stat['karakter']}
- Sumber: `{path or 'perintah'}`

## Poin penting
{poin}

## Tindakan berikutnya
- [ ] Tandai bagian yang perlu klarifikasi
- [ ] Simpan ke dokumen final bila sudah disetujui
"""
        return f"📝 Ringkasan AI dibuat: `{self._tulis(f'summary/ringkasan_{self.slug(topik)}.md', isi_md)}`"

    # ------------------------------------------------------------------
    # Gemini Data Insight: CSV/teks → tabel + grafik SVG + pratinjau HTML.
    def _tabel_gemini(self, teks: str, topik: str) -> list[tuple[str, float]]:
        hasil: list[tuple[str, float]] = []
        for baris in teks.splitlines()[:200]:
            cocok = re.match(
                r"^\s*([^,;:=]{1,60})\s*[,;:=]\s*(-?[\d][\d.,]*)\s*$", baris
            )
            if not cocok:
                continue
            try:
                nilai = float(cocok.group(2).replace(",", "."))
            except ValueError:
                continue
            hasil.append((cocok.group(1).strip().strip("\"'"), nilai))
        if hasil:
            return hasil[:12]
        kata = re.findall(r"[A-Za-zÀ-ÿ]{4,}", topik)[:5]
        return [(w.title(), float((i + 1) * 10)) for i, w in enumerate(kata)] or [
            ("Contoh A", 10.0),
            ("Contoh B", 25.0),
            ("Contoh C", 15.0),
        ]

    def _grafik_gemini(self, baris: list[tuple[str, float]], judul: str) -> str:
        lebar = 1100
        tinggi = 120 + 52 * len(baris)
        maks = max((abs(n) for _, n in baris), default=1) or 1
        batang: list[str] = []
        for i, (label, nilai) in enumerate(baris):
            panjang = max(4.0, abs(nilai) / maks * 660)
            y = 150 + i * 52
            batang.append(
                f'  <text x="40" y="{y}" fill="#e8edff" font-size="24" '
                f'font-family="sans-serif">{self._esc(label[:28])}</text>\n'
                f'  <rect x="300" y="{y - 24}" width="{panjang:.0f}" height="30" '
                'rx="8" fill="#7c8cff"/>\n'
                f'  <text x="{300 + panjang + 10:.0f}" y="{y}" fill="#9fb0ff" '
                f'font-size="22" font-family="sans-serif">{nilai:g}</text>'
            )
        isi = "\n".join(batang)
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{lebar}" height="{tinggi}" viewBox="0 0 {lebar} {tinggi}">
  <rect width="{lebar}" height="{tinggi}" fill="#0b1020"/>
  <text x="40" y="70" fill="#ffffff" font-size="36" font-weight="bold" font-family="sans-serif">{self._esc(judul[:48])}</text>
{isi}
</svg>
"""

    def _gemini(self, topik: str) -> str:
        path, isi = self._dokumen(topik)
        baris = self._tabel_gemini(isi or topik, topik)
        catatan = self._catatan_online(SISTEM["gemini"], topik)
        slug = self.slug(Path(path).stem if path else topik)
        total = sum(abs(n) for _, n in baris) or 1

        keluaran = io.StringIO()
        penulis = csv.writer(keluaran)
        penulis.writerow(["label", "nilai", "persentase"])
        for label, nilai in baris:
            penulis.writerow([label, f"{nilai:g}", f"{abs(nilai) / total * 100:.1f}%"])

        svg = self._grafik_gemini(baris, topik[:48])
        html = f"""<!doctype html><html lang="id"><meta charset="utf-8">
<title>{self._esc(topik[:48])}</title><style>body{{margin:0;background:#0b1020;color:#e8edff;font-family:sans-serif;padding:24px}}
img{{width:min(1100px,96vw)}}pre{{white-space:pre-wrap;color:#9fb0ff}}</style>
<img src="grafik_{slug}.svg" alt="Grafik {self._esc(topik[:48])}">
<h3>Catatan online</h3><pre>{self._esc(catatan) or '(lokal, tanpa catatan API)'}</pre></html>"""
        return (
            "📊 Analisis Gemini-style dibuat: "
            f"`{self._tulis(f'gemini/grafik_{slug}.svg', svg)}` + "
            f"`{self._tulis(f'gemini/data_{slug}.csv', keluaran.getvalue())}` + "
            f"`{self._tulis(f'gemini/pratinjau_{slug}.html', html)}`"
        )

    # ------------------------------------------------------------------
    # Mistral Code Audit: AST stdlib → laporan JSON + HTML.
    def _audit_mistral(self, kode: str, topik: str, sumber: str) -> dict[str, Any]:
        laporan: dict[str, Any] = {
            "topik": topik[:120],
            "sumber": sumber,
            "ringkasan": {},
            "fungsi": [],
            "kelas": [],
            "impor": [],
            "temuan": [],
        }
        try:
            pohon = ast.parse(kode)
        except SyntaxError as e:
            laporan["temuan"].append(
                {
                    "tingkat": "error",
                    "baris": e.lineno or 0,
                    "pesan": e.msg or "sintaks invalid",
                }
            )
            return laporan

        for node in ast.walk(pohon):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                panjang = (
                    (getattr(node, "end_lineno", node.lineno) or node.lineno)
                    - node.lineno
                    + 1
                )
                laporan["fungsi"].append(
                    {
                        "nama": node.name,
                        "baris": node.lineno,
                        "panjang": panjang,
                    }
                )
                if panjang > 40:
                    laporan["temuan"].append(
                        {
                            "tingkat": "peringatan",
                            "baris": node.lineno,
                            "pesan": f"{node.name} terlalu panjang ({panjang} baris)",
                        }
                    )
            elif isinstance(node, ast.ClassDef):
                laporan["kelas"].append({"nama": node.name, "baris": node.lineno})
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                laporan["impor"].append(ast.unparse(node))
            elif isinstance(node, ast.ExceptHandler) and node.type is None:
                laporan["temuan"].append(
                    {
                        "tingkat": "peringatan",
                        "baris": node.lineno,
                        "pesan": "bare except menyembunyikan error",
                    }
                )
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in {"eval", "exec"}
            ):
                laporan["temuan"].append(
                    {
                        "tingkat": "bahaya",
                        "baris": node.lineno,
                        "pesan": f"pemanggilan {node.func.id}()",
                    }
                )

        laporan["ringkasan"] = {
            "fungsi": len(laporan["fungsi"]),
            "kelas": len(laporan["kelas"]),
            "impor": len(laporan["impor"]),
            "temuan": len(laporan["temuan"]),
        }
        return laporan

    def _laporan_html_mistral(self, laporan: dict[str, Any], catatan: str) -> str:
        temuan = laporan["temuan"] or [
            {"tingkat": "-", "baris": "-", "pesan": "Tidak ada temuan"}
        ]
        baris = "\n".join(
            "<tr><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                self._esc(t.get("tingkat", "")),
                self._esc(t.get("baris", "")),
                self._esc(t.get("pesan", "")),
            )
            for t in temuan
        )
        ring = laporan["ringkasan"]
        return f"""<!doctype html><html lang="id"><meta charset="utf-8">
<title>Audit {self._esc(laporan['topik'][:48])}</title><style>body{{margin:0;background:#0b1020;color:#e8edff;font-family:sans-serif;padding:24px}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #334; padding:8px; text-align:left}}pre{{white-space:pre-wrap;color:#9fb0ff}}</style>
<h2>Audit kode: {self._esc(laporan['topik'][:60])}</h2>
<p>Sumber: `{self._esc(laporan['sumber'])}` · fungsi {ring['fungsi']} · kelas {ring['kelas']} · impor {ring['impor']} · temuan {ring['temuan']}</p>
<table><tr><th>Tingkat</th><th>Baris</th><th>Temuan</th></tr>{baris}</table>
<h3>Catatan online</h3><pre>{self._esc(catatan) or '(lokal, tanpa catatan API)'}</pre></html>"""

    def _mistral(self, topik: str) -> str:
        path, isi = self._dokumen(topik)
        kode = isi or "def contoh():\n    return 1\n"
        catatan = self._catatan_online(SISTEM["mistral"], topik)
        laporan = self._audit_mistral(kode, topik, path or "teks perintah")
        laporan["catatan_online"] = catatan
        slug = self.slug(Path(path).stem if path else topik)
        isi_json = json.dumps(laporan, ensure_ascii=False, indent=2)
        html = self._laporan_html_mistral(laporan, catatan)
        return (
            "🧠 Audit Mistral-style dibuat: "
            f"`{self._tulis(f'mistral/audit_{slug}.json', isi_json)}` + "
            f"`{self._tulis(f'mistral/laporan_{slug}.html', html)}`"
        )

    # ------------------------------------------------------------------
    # Diagram AI: teks/langkah → sumber Mermaid + SVG + pratinjau HTML.
    def _langkah_mermaid(self, topik: str) -> list[str]:
        path, isi = self._dokumen(topik)
        sumber = isi or topik
        langkah: list[str] = []
        for baris in sumber.splitlines()[:50]:
            bersih = re.sub(r"^\s*(?:\d+[.)-]|[-*])\s*", "", baris).strip(" \t#")
            if bersih:
                langkah.append(bersih[:60])
        if len(langkah) < 2 and re.search(r"→|->|=>", sumber):
            langkah = [
                p.strip().strip("\"'")[:60]
                for p in re.split(r"→|->|=>", sumber)
                if p.strip()
            ]
        if len(langkah) < 2:
            langkah = [topik[:60]] if topik.strip() else []
        return (["Mulai", *langkah, "Selesai"])[:10] or ["Mulai", "Selesai"]

    def _src_mermaid(self, judul: str, langkah: list[str], catatan: str) -> str:
        def aman(teks: str) -> str:
            return str(teks).replace('"', "'").replace("\n", " ")[:60]

        huruf = "ABCDEFGHIJ"
        baris = ["flowchart TD", f'  T["{self._esc(judul[:48])}"]']
        for i, lang in enumerate(langkah):
            baris.append(f'  {huruf[i]}["{aman(lang)}"]')
            baris.append(f'  {"T" if i == 0 else huruf[i - 1]} --> {huruf[i]}')
        if catatan:
            baris.append("  %% Catatan online: " + " ".join(catatan.split())[:200])
        return "\n".join(baris) + "\n"

    def _svg_mermaid(self, judul: str, langkah: list[str]) -> str:
        tinggi = 140 + 90 * len(langkah)
        kotak: list[str] = []
        for i, lang in enumerate(langkah):
            y = 110 + i * 90
            kotak.append(
                f'  <rect x="190" y="{y}" width="620" height="56" rx="14" '
                'fill="#1b2450" stroke="#7c8cff"/>\n'
                f'  <text x="220" y="{y + 36}" fill="#ffffff" font-size="24" '
                f'font-family="sans-serif">{self._esc(lang[:52])}</text>'
            )
            if i:
                kotak.append(
                    f'  <line x1="500" y1="{y - 34}" x2="500" y2="{y}" '
                    'stroke="#9fb0ff" stroke-width="3" marker-end="url(#panah)"/>'
                )
        isi = "\n".join(kotak)
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{tinggi}" viewBox="0 0 1000 {tinggi}">
  <defs><marker id="panah" markerWidth="10" markerHeight="10" refX="5" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#9fb0ff"/></marker></defs>
  <rect width="1000" height="{tinggi}" fill="#0b1020"/>
  <text x="40" y="60" fill="#ffffff" font-size="32" font-weight="bold" font-family="sans-serif">{self._esc(judul[:48])}</text>
{isi}
</svg>
"""

    def _mermaid(self, topik: str) -> str:
        catatan = self._catatan_online(SISTEM["mermaid"], topik)
        langkah = self._langkah_mermaid(topik)
        slug = self.slug(topik)
        sumber = self._src_mermaid(topik[:48], langkah, catatan)
        svg = self._svg_mermaid(topik[:48], langkah)
        html = f"""<!doctype html><html lang="id"><meta charset="utf-8">
<title>{self._esc(topik[:48])}</title><style>body{{margin:0;background:#0b1020;color:#e8edff;font-family:sans-serif;padding:24px}}
img{{width:min(1000px,96vw)}}pre{{white-space:pre-wrap;color:#9fb0ff}}</style>
<img src="diagram_{slug}.svg" alt="Diagram {self._esc(topik[:48])}">
<h3>Sumber Mermaid</h3><pre>{self._esc(sumber)}</pre></html>"""
        return (
            "🗺️ Diagram Mermaid-style dibuat: "
            f"`{self._tulis(f'mermaid/diagram_{slug}.mmd', sumber)}` + "
            f"`{self._tulis(f'mermaid/diagram_{slug}.svg', svg)}` + "
            f"`{self._tulis(f'mermaid/pratinjau_{slug}.html', html)}`"
        )
