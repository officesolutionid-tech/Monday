"""Pembuat video lokal: storyboard + frame SVG + render MP4 via FFmpeg.

Ini bukan model difusi; Monday menyusun naskah, storyboard, frame vektor,
narasi TTS (espeak-ng bila ada), lalu merakitnya jadi MP4 nyata dengan FFmpeg.
Semua hasil berupa file yang bisa dibuka dan dikoreksi.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import waktu


class PembuatVideo:
    def __init__(
        self,
        workspace: Path,
        konfigurasi: dict[str, Any],
        izin: Any = None,
        auto: bool = False,
        peminta: Any = None,
    ):
        self.workspace = Path(workspace)
        self.konfigurasi = konfigurasi
        self.izin = izin
        self.auto = bool(auto)
        self._auto_thread = threading.local()
        self.peminta = peminta
        self.akar = self.workspace / "ai" / "video"
        self.akar.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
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

    @staticmethod
    def slug(teks: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", teks.lower()).strip("_")[:32] or "video"

    def _naskah(self, topik: str, jumlah: int = 4) -> list[dict[str, str]]:
        topik = topik.strip() or "Monday"
        langkah = [
            ("Pembukaan", f"Halo, ini Monday. Video ini membahas {topik}."),
            (
                "Gambaran",
                f"Secara singkat, {topik} adalah topik yang bisa kita kerjakan bertahap.",
            ),
            (
                "Langkah",
                "Mulai dari tujuan, kumpulkan informasi, lalu buat draf pertama.",
            ),
            ("Penutup", "Uji hasilnya, perbaiki, dan simpan file akhir di workspace."),
        ]
        hasil = []
        for i, (judul, narasi) in enumerate(langkah[:jumlah], 1):
            poin = [
                f"{topik}",
                f"Bagian {i}: {judul}",
                "Kerjakan bertahap dan simpan hasilnya.",
            ]
            hasil.append({"judul": judul, "narasi": narasi, "poin": poin})
        return hasil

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
    def _frame_svg(judul: str, poin: list[str], nomor: int, total: int) -> str:
        isi_poin = "\n".join(
            f'    <text x="120" y="{390 + i * 58}" fill="#e8edff" font-size="34" '
            f'font-family="sans-serif">{PembuatVideo._esc(p)}</text>'
            for i, p in enumerate(poin[:3])
        )
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720">
  <defs>
    <linearGradient id="latar" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0b1020"/>
      <stop offset="100%" stop-color="#2a1a5e"/>
    </linearGradient>
  </defs>
  <rect width="1280" height="720" fill="url(#latar)"/>
  <circle cx="1050" cy="150" r="230" fill="#7c8cff" opacity="0.18"/>
  <text x="120" y="150" fill="#9fb0ff" font-size="28" font-family="sans-serif">MONDAY · {nomor}/{total}</text>
  <text x="120" y="290" fill="#ffffff" font-size="64" font-weight="bold" font-family="sans-serif">{PembuatVideo._esc(judul)}</text>
{isi_poin}
</svg>
"""

    # ------------------------------------------------------------------
    def buat(
        self,
        topik: str,
        render: bool = True,
        jumlah_frame: int = 4,
        durasi: float = 3.0,
    ) -> str:
        topik = (topik or "").strip()
        if not topik:
            return "Topik video apa? Contoh: `video generator profil toko kopi`."
        if not self._izin(f"Buat proyek video '{topik[:80]}' (frame, naskah, MP4)"):
            return "Dibatalkan (izin pembuatan video ditolak)."

        nama = self.slug(topik)
        folder = self.akar / nama
        folder.mkdir(parents=True, exist_ok=True)
        naskah = self._naskah(topik, jumlah_frame)
        (folder / "naskah.json").write_text(
            json.dumps(
                {"topik": topik, "dibuat": str(waktu.hari_ini()), "frame": naskah},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (folder / "STORYBOARD.md").write_text(
            "# Storyboard: "
            + topik
            + "\n\n"
            + "\n".join(
                f"## {i}. {f['judul']}\n\n- Narasi: {f['narasi']}\n- Visual: {', '.join(f['poin'])}\n"
                for i, f in enumerate(naskah, 1)
            ),
            encoding="utf-8",
        )

        svg_files: list[Path] = []
        for i, frame in enumerate(naskah, 1):
            target = folder / f"frame_{i:02d}.svg"
            target.write_text(
                self._frame_svg(frame["judul"], frame["poin"], i, len(naskah)),
                encoding="utf-8",
            )
            svg_files.append(target)

        pesan = [
            f"🎬 Proyek video dibuat: `{self._tampil(folder)}`",
            f"   {len(svg_files)} frame SVG + naskah.json + STORYBOARD.md",
        ]
        if not render:
            return "\n".join(pesan + ["   Render MP4 dilewati (mode uji)."])

        mp4 = self._render(folder, svg_files, naskah, durasi)
        if mp4:
            pesan.append(f"   MP4: `{self._tampil(mp4)}`")
        else:
            pesan.append("   ⚠️ MP4 gagal dibuat; frame & naskah tetap tersedia.")
        return "\n".join(pesan)

    def _tampil(self, path: Path) -> str:
        try:
            return str(Path(path).resolve().relative_to(self.workspace))
        except ValueError:
            return str(path)

    # ------------------------------------------------------------------
    def _render(
        self,
        folder: Path,
        svg_files: list[Path],
        naskah: list[dict[str, str]],
        durasi: float,
    ) -> Path | None:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            return None
        rsvg = shutil.which("rsvg-convert")
        if not rsvg:
            return None

        gambar: list[Path] = []
        for svg in svg_files:
            png = svg.with_suffix(".png")
            try:
                subprocess.run(
                    [rsvg, "-w", "1280", "-h", "720", "-o", str(png), str(svg)],
                    check=True,
                    capture_output=True,
                    timeout=60,
                )
                gambar.append(png)
            except (OSError, subprocess.SubprocessError):
                continue
        if not gambar:
            return None

        daftar = folder / "frames.txt"
        daftar.write_text(
            "".join(f"file '{p.name}'\nduration {durasi}\n" for p in gambar)
            + f"file '{gambar[-1].name}'\n",
            encoding="utf-8",
        )
        mentah = folder / "tanpa_suara.mp4"
        batas = self.konfigurasi.get("timeout_perintah", 0) or None
        try:
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    daftar.name,
                    "-vf",
                    "fps=30",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:v",
                    "libx264",
                    "-movflags",
                    "+faststart",
                    mentah.name,
                ],
                cwd=folder,
                check=True,
                capture_output=True,
                timeout=batas,
            )
        except (OSError, subprocess.SubprocessError):
            return None

        suara = shutil.which("espeak-ng") or shutil.which("espeak")
        akhir = folder / "video.mp4"
        if suara:
            wavs: list[Path] = []
            for i, frame in enumerate(naskah, 1):
                wav = folder / f"suara_{i:02d}.wav"
                try:
                    subprocess.run(
                        [
                            suara,
                            "-v",
                            "id+f3",
                            "-s",
                            str(self.konfigurasi.get("suara_rate", 175)),
                            "-w",
                            str(wav),
                            frame["narasi"][:400],
                        ],
                        check=True,
                        capture_output=True,
                        timeout=60,
                    )
                    wavs.append(wav)
                except (OSError, subprocess.SubprocessError):
                    continue
            if wavs:
                daftar_suara = folder / "audio.txt"
                daftar_suara.write_text(
                    "".join(f"file '{p.name}'\n" for p in wavs), encoding="utf-8"
                )
                gabungan = folder / "narasi.wav"
                try:
                    subprocess.run(
                        [
                            ffmpeg,
                            "-y",
                            "-f",
                            "concat",
                            "-safe",
                            "0",
                            "-i",
                            daftar_suara.name,
                            "-c",
                            "copy",
                            gabungan.name,
                        ],
                        cwd=folder,
                        check=True,
                        capture_output=True,
                        timeout=batas,
                    )
                    subprocess.run(
                        [
                            ffmpeg,
                            "-y",
                            "-i",
                            mentah.name,
                            "-i",
                            gabungan.name,
                            "-c:v",
                            "copy",
                            "-c:a",
                            "aac",
                            "-shortest",
                            akhir.name,
                        ],
                        cwd=folder,
                        check=True,
                        capture_output=True,
                        timeout=batas,
                    )
                    return akhir
                except (OSError, subprocess.SubprocessError):
                    pass
        try:
            mentah.replace(akhir)
            return akhir
        except OSError:
            return mentah if mentah.exists() else None
