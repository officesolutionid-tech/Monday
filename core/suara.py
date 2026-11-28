"""Perintah suara + suara perempuan dengan tempo bicara manusia normal.

Backend yang dipakai otomatis (urutan prioritas):
  STT: termux-speech-to-text -> speech_recognition (Google, butuh internet) -> whisper CLI
  TTS: termux-tts-speak (variant female) -> espeak-ng (+f3) -> say (Samantha) -> spd-say
"""

from __future__ import annotations

import re
import shutil
import subprocess
from typing import Any


class Suara:
    def __init__(
        self,
        konfigurasi: dict[str, Any],
        aktif_mic: bool | None = None,
        aktif_tts: bool | None = None,
        rate: int | None = None,
        voice: str | None = None,
    ):
        self.konfigurasi = konfigurasi
        self.aktif_mic = (
            bool(konfigurasi.get("suara_aktif", False))
            if aktif_mic is None
            else aktif_mic
        )
        self.aktif_tts = (
            bool(konfigurasi.get("suara_aktif", False))
            if aktif_tts is None
            else aktif_tts
        )
        self.rate = int(rate or konfigurasi.get("suara_rate", 175))
        self.voice = (voice or konfigurasi.get("suara_voice") or "female").strip()
        self.bahasa = str(konfigurasi.get("suara_bahasa", "id-ID"))
        self.batas_dengar = int(konfigurasi.get("suara_timeout_dengar", 30))
        self._backend_tts: str = ""

    # ------------------------------------------------------------------
    @staticmethod
    def bersihkan_wake(teks: str) -> str:
        """Buang kata panggilan 'monday' di awal kalimat."""
        asli = (teks or "").strip()
        hasil = re.sub(
            r"^\s*(?:hai|halo|hei)\s+monday\s*[,\s:;\-]*",
            "",
            asli,
            flags=re.I,
        )
        hasil = re.sub(r"^\s*monday\s*[,\s:;\-]*", "", hasil, flags=re.I).strip()
        return hasil or asli

    @staticmethod
    def bersihkan(teks: str) -> str:
        """Bersihkan markdown/emoji supaya enak didengar."""
        hasil = re.sub(r"```.*?```", " ", teks or "", flags=re.S)
        hasil = re.sub(r"`([^`]*)`", r"\1", hasil)
        hasil = re.sub(r"https?://\S+", " ", hasil)
        hasil = re.sub(r"[*_#>\|\-=]+", " ", hasil)
        hasil = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", hasil)
        hasil = re.sub(r"\s+", " ", hasil).strip()
        return hasil[:700]

    def laju_termux(self) -> float:
        """Termux memakai pengali (1.0 = normal); 175 wpm ≈ 1.0."""
        return round(max(0.5, min(2.0, self.rate / 175)), 2)

    def backend_stt(self) -> str:
        if shutil.which("termux-speech-to-text"):
            return "termux"
        try:
            import speech_recognition  # noqa: F401

            return "speech_recognition"
        except ImportError:
            pass
        if shutil.which("whisper"):
            return "whisper"
        return ""

    def backend_tts(self) -> str:
        """Pilih backend TTS yang benar-benar merespons.

        Di shell non-interaktif, `termux-tts-speak` bisa menggantung karena
        layanan TTS Android tidak terjangkau. Kita coba sebentar, lalu jatuh
        ke espeak-ng bila perlu.
        """
        if self._backend_tts:
            return self._backend_tts
        if shutil.which("termux-tts-speak"):
            try:
                subprocess.run(
                    ["termux-tts-speak", "-r", "1.0", "monday"],
                    capture_output=True,
                    text=True,
                    timeout=4,
                )
                self._backend_tts = "termux"
                return self._backend_tts
            except (OSError, subprocess.SubprocessError):
                pass
        for nama, perintah in (
            ("espeak-ng", "espeak-ng"),
            ("espeak", "espeak"),
            ("say", "say"),
            ("spd-say", "spd-say"),
        ):
            if shutil.which(perintah):
                self._backend_tts = nama
                return nama
        return ""

    # ------------------------------------------------------------------
    def dengar(self) -> str:
        """Dengarkan satu ucapan dan kembalikan teksnya."""
        backend = self.backend_stt()
        if backend == "termux":
            proses = subprocess.run(
                ["termux-speech-to-text"],
                capture_output=True,
                text=True,
                timeout=self.batas_dengar,
            )
            baris = [b.strip() for b in (proses.stdout or "").splitlines() if b.strip()]
            return baris[-1] if baris else ""
        if backend == "speech_recognition":
            import speech_recognition as sr

            pengenal = sr.Recognizer()
            with sr.Microphone() as sumber:
                pengenal.adjust_for_ambient_noise(sumber, duration=0.4)
                audio = pengenal.listen(sumber, timeout=self.batas_dengar)
            return pengenal.recognize_google(audio, language=self.bahasa)
        if backend == "whisper":
            if not shutil.which("arecord"):
                raise RuntimeError("Whisper butuh 'arecord' untuk merekam.")
            subprocess.run(
                ["arecord", "-d", "5", "-f", "cd", "/tmp/monday_voice.wav"],
                check=True,
                capture_output=True,
                timeout=self.batas_dengar + 10,
            )
            proses = subprocess.run(
                [
                    "whisper",
                    "/tmp/monday_voice.wav",
                    "--model",
                    "tiny",
                    "--language",
                    "id",
                    "--output_format",
                    "txt",
                ],
                capture_output=True,
                text=True,
                timeout=self.batas_dengar + 60,
            )
            return (proses.stdout or "").strip()
        raise RuntimeError(
            "Tidak ada backend STT. Pasang termux-speech-to-text, "
            "atau: pip install SpeechRecognition pyaudio"
        )

    def bicara(self, teks: str) -> bool:
        """Ucapkan jawaban dengan suara perempuan, tempo ~175 kata/menit."""
        bersih = self.bersihkan(teks)
        if not bersih:
            return False
        backend = self.backend_tts()
        try:
            if backend == "termux":
                laju = str(self.laju_termux())
                perintah = ["termux-tts-speak", "-r", laju]
                if self.voice:
                    perintah += ["-v", self.voice]
                perintah += [bersih]
                try:
                    hasil = subprocess.run(
                        perintah, capture_output=True, text=True, timeout=30
                    )
                    if hasil.returncode != 0:
                        hasil = subprocess.run(
                            ["termux-tts-speak", "-r", laju, bersih],
                            capture_output=True,
                            text=True,
                            timeout=30,
                        )
                    if hasil.returncode == 0:
                        return True
                except (OSError, subprocess.SubprocessError):
                    pass
                backend = next(
                    (
                        n
                        for n in ("espeak-ng", "espeak", "say", "spd-say")
                        if shutil.which(n)
                    ),
                    "",
                )
            if backend in {"espeak-ng", "espeak"}:
                suara = "id+f3" if self.bahasa.lower().startswith("id") else "en+f3"
                if self.voice and re.search(r"\d", self.voice):
                    suara = self.voice
                subprocess.run(
                    [backend, "-v", suara, "-s", str(self.rate), bersih],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                return True
            if backend == "say":
                subprocess.run(
                    ["say", "-v", "Samantha", "-r", str(self.rate), bersih],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                return True
            if backend == "spd-say":
                subprocess.run(
                    ["spd-say", "-w", bersih],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                return True
        except (OSError, subprocess.SubprocessError):
            return False
        return False

    def status(self) -> str:
        return (
            f"🎙️ Suara: mic {'AKTIF' if self.aktif_mic else 'mati'}, "
            f"bicara {'AKTIF' if self.aktif_tts else 'mati'}\n"
            f"   Tempo: {self.rate} kata/menit (pengali Termux {self.laju_termux()}, suara '{self.voice}')\n"
            f"   STT: {self.backend_stt() or 'tidak tersedia'} | TTS: {self.backend_tts() or 'tidak tersedia'}\n"
            "   Aktifkan: `--voice` atau `atur suara_aktif true`; panggil dengan 'Monday, ...'"
        )
