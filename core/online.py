"""Mode online opsional: LLM OpenAI-compatible + pencarian web gratis.

Tidak ada API key yang dibutuhkan untuk pencarian web (DuckDuckGo/Wikipedia).
Untuk jawaban generatif, atur salah satu env var API key atau lewat variabel
AI_ASSISTEN_API_KEY + AI_ASSISTEN_BASE_URL + AI_ASSISTEN_MODEL.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

PENYEDIA = {
    "AI_ASSISTEN_API_KEY": ("https://api.openai.com/v1", "gpt-4o-mini", "OpenAI"),
    "GROQ_API_KEY": ("https://api.groq.com/openai/v1", "llama-3.1-8b-instant", "Groq"),
    "OPENAI_API_KEY": ("https://api.openai.com/v1", "gpt-4o-mini", "OpenAI"),
    "OPENROUTER_API_KEY": (
        "https://openrouter.ai/api/v1",
        "meta-llama/llama-3.3-70b-instruct:free",
        "OpenRouter",
    ),
    "GEMINI_API_KEY": (
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "gemini-2.0-flash",
        "Gemini",
    ),
    "MISTRAL_API_KEY": ("https://api.mistral.ai/v1", "mistral-large-latest", "Mistral"),
    "PERPLEXITY_API_KEY": ("https://api.perplexity.ai", "sonar-pro", "Perplexity AI"),
    "ANTHROPIC_API_KEY": (
        "https://api.anthropic.com/v1",
        "claude-3-5-sonnet-latest",
        "Claude Pro",
    ),
    "DEEPSEEK_API_KEY": ("https://api.deepseek.com/v1", "deepseek-chat", "DeepSeek"),
    "XAI_API_KEY": ("https://api.x.ai/v1", "grok-3", "Grok"),
    "META_API_KEY": (
        "https://api.llama.com/v1",
        "llama-3.3-70b-instruct",
        "Meta Llama",
    ),
    "MOONSHOT_API_KEY": ("https://api.moonshot.cn/v1", "kimi-k3", "Kimi K3"),
    "DASHSCOPE_API_KEY": (
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "qwen3-235b-a22b",
        "Qwen3",
    ),
}

UA = {"User-Agent": "AIAssistenLokal/1.0 (Python urllib)"}

# Nama pendek yang diterima AI_ASSISTEN_PROVIDER.
ALIAS_PENYEDIA = {
    "claude": "ANTHROPIC_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "grok": "XAI_API_KEY",
    "xai": "XAI_API_KEY",
    "meta": "META_API_KEY",
    "llama": "META_API_KEY",
    "kimi": "MOONSHOT_API_KEY",
    "moonshot": "MOONSHOT_API_KEY",
    "qwen": "DASHSCOPE_API_KEY",
    "qwen3": "DASHSCOPE_API_KEY",
    "dashscope": "DASHSCOPE_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "perplexity": "PERPLEXITY_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "openai": "OPENAI_API_KEY",
}


def _dapat_json(url: str, timeout: int = 12) -> dict[str, Any]:
    permintaan = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(permintaan, timeout=timeout) as respons:
        return json.loads(respons.read().decode("utf-8", errors="replace"))


@dataclass
class SumberOnline:
    aktif: bool = False
    api_key: str = ""
    base_url: str = ""
    model: str = ""
    penyedia: str = "Tanpa API key"
    timeout: int = 12
    riwayat: list[dict[str, str]] = field(default_factory=list)

    # ------------------------------------------------------------------
    @classmethod
    def dari_konfigurasi(cls, konfigurasi: dict[str, Any]) -> "SumberOnline":
        kunci = ""
        base_konfigurasi = str(konfigurasi.get("api_url") or "")
        model_konfigurasi = str(konfigurasi.get("api_model") or "")
        penyedia = "Tanpa API key"

        env_terpilih = ""
        for env, (_, _, _) in PENYEDIA.items():
            if os.getenv(env, "").strip():
                env_terpilih = env
                break

        paksa = os.getenv("AI_ASSISTEN_PROVIDER", "").strip().lower()
        terbatas = bool(paksa)
        if paksa:
            env_paksa = ALIAS_PENYEDIA.get(paksa, "")
            if not env_paksa:
                for env, (_, _, nama) in PENYEDIA.items():
                    if paksa in {
                        env.lower(),
                        env.lower().replace("_api_key", ""),
                        nama.lower(),
                    }:
                        env_paksa = env
                        break
            if not env_paksa:
                raise ValueError(
                    "AI_ASSISTEN_PROVIDER tidak dikenal: "
                    + paksa
                    + ". Pilih: "
                    + ", ".join(sorted(ALIAS_PENYEDIA))
                )
            # Provider yang dipaksa menentukan endpoint/model/key secara ketat.
            # Jangan biarkan API key provider lain ikut terbawa (bisa terkirim
            # ke endpoint yang salah). Tanpa key, LLM memang tidak tersedia.
            env_terpilih = env_paksa

        if env_terpilih:
            url_bawaan, model_bawaan, nama = PENYEDIA[env_terpilih]
            kunci = os.getenv(env_terpilih, "").strip()
            # Provider paksa mengunci endpoint/model ke nilai bawaan. Nilai
            # api_url/api_model dari konfigurasi tidak boleh mengarahkan key
            # provider ke host lain (config bisa diubah lewat chat).
            base = url_bawaan if terbatas else (base_konfigurasi or url_bawaan)
            model = model_bawaan if terbatas else (model_konfigurasi or model_bawaan)
            penyedia = nama if kunci else "Tanpa API key"
        else:
            base = base_konfigurasi or "https://api.openai.com/v1"
            model = model_konfigurasi or "gpt-4o-mini"

        generik = os.getenv("AI_ASSISTEN_API_KEY", "").strip()
        if generik and not terbatas:
            kunci = generik
            base = os.getenv("AI_ASSISTEN_BASE_URL", "").strip() or base
            model = os.getenv("AI_ASSISTEN_MODEL", "").strip() or model
            penyedia = "OpenAI-compatible"

        return cls(
            aktif=bool(konfigurasi.get("mode_online", False)),
            api_key=kunci,
            base_url=base.rstrip("/"),
            model=model,
            penyedia=penyedia,
            timeout=int(konfigurasi.get("timeout_online", 12)),
        )

    def simpan_ke_konfigurasi(self, konfigurasi: dict[str, Any]) -> None:
        from .storage import simpan_konfigurasi

        konfigurasi["mode_online"] = self.aktif
        if self.base_url:
            konfigurasi["api_url"] = self.base_url
        if self.model:
            konfigurasi["api_model"] = self.model
        simpan_konfigurasi(konfigurasi)

    # ------------------------------------------------------------------
    def punya_llm(self) -> bool:
        return bool(self.api_key)

    def status(self) -> str:
        keadaan = "AKTIF 🌐" if self.aktif else "MATI 🏠"
        llm = (
            f"LLM: {self.penyedia} ({self.model})"
            if self.punya_llm()
            else "LLM: belum ada API key (pencarian web tetap bisa)"
        )
        return (
            f"Mode online: {keadaan}\n"
            f"  {llm}\n"
            f"  Endpoint: {self.base_url}\n"
            "  Cara ganti: `mode online` / `mode lokal`"
        )

    # ------------------------------------------------------------------
    def tanya_llm(
        self,
        pertanyaan: str,
        riwayat: list[dict[str, str]] | None = None,
        *,
        kunci: str = "",
        base: str = "",
        model: str = "",
    ) -> str:
        """POST ke endpoint OpenAI-compatible. Lempar exception bila gagal.

        ``kunci``/``base``/``model`` dipakai sistem AI tertentu supaya key-nya
        tidak tercampur dengan provider global Monday.
        """
        api_key = str(kunci or self.api_key).strip()
        base_url = str(base or self.base_url).strip().rstrip("/")
        model_aktif = str(model or self.model).strip()
        if not api_key:
            raise RuntimeError("belum ada API key")

        sistem = (
            "Kamu adalah asisten pribadi yang ramah dan ringkas. "
            "Jawab dalam bahasa yang sama dengan pertanyaan, maksimal 180 kata. "
            "Jika tidak yakin, katakan terus terang."
        )
        pesan: list[dict[str, str]] = []
        for item in (riwayat or [])[-6:]:
            peran = "user" if item.get("peran") == "kamu" else "assistant"
            pesan.append({"role": peran, "content": str(item.get("teks", ""))[:500]})
        pesan.append({"role": "user", "content": pertanyaan})

        if "anthropic" in base_url.lower():
            # Anthropic memakai /v1/messages dengan header x-api-key (bukan Bearer).
            isi = json.dumps(
                {
                    "model": model_aktif,
                    "system": sistem,
                    "messages": pesan,
                    "temperature": 0.4,
                    "max_tokens": 800,
                }
            ).encode("utf-8")
            permintaan = urllib.request.Request(
                f"{base_url}/messages",
                data=isi,
                method="POST",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                    **UA,
                },
            )
            with urllib.request.urlopen(permintaan, timeout=self.timeout) as respons:
                data = json.loads(respons.read().decode("utf-8", errors="replace"))
            if not isinstance(data, dict):
                raise RuntimeError("respons LLM tidak dikenal")
            jawaban = "".join(
                str(blok.get("text", ""))
                for blok in data.get("content", [])
                if isinstance(blok, dict) and blok.get("type") == "text"
            ).strip()
        else:
            isi = json.dumps(
                {
                    "model": model_aktif,
                    "messages": [{"role": "system", "content": sistem}, *pesan],
                    "temperature": 0.4,
                    "max_tokens": 800,
                }
            ).encode("utf-8")
            permintaan = urllib.request.Request(
                f"{base_url}/chat/completions",
                data=isi,
                method="POST",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    **UA,
                },
            )
            with urllib.request.urlopen(permintaan, timeout=self.timeout) as respons:
                data = json.loads(respons.read().decode("utf-8", errors="replace"))
            pilihan = data.get("choices", []) if isinstance(data, dict) else []
            pesan_pertama = (
                pilihan[0] if pilihan and isinstance(pilihan[0], dict) else {}
            )
            isi_pesan = pesan_pertama.get("message", {})
            jawaban = str(
                isi_pesan.get("content", "") if isinstance(isi_pesan, dict) else ""
            ).strip()
        self.riwayat.append({"peran": "user", "teks": pertanyaan})
        self.riwayat.append({"peran": "assistant", "teks": jawaban})
        return jawaban

    # ------------------------------------------------------------------
    def tanya_perplexity(self, pertanyaan: str, model: str = "") -> dict[str, Any]:
        """Tool riset Perplexity: jawaban + daftar sumber/citations.

        Memakai ``PERPLEXITY_API_KEY``. Key generik sengaja tidak dipakai
        supaya kredensial provider lain tidak terkirim ke endpoint Perplexity.
        """
        kunci = os.getenv("PERPLEXITY_API_KEY", "").strip()
        if not kunci:
            raise RuntimeError("belum ada API key Perplexity")
        model_aktif = str(model or os.getenv("PERPLEXITY_MODEL", "sonar-pro")).strip()
        isi = json.dumps(
            {
                "model": model_aktif,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Kamu adalah asisten riset yang ringkas dan menyertakan sumber. "
                            "Jawab dalam bahasa yang sama dengan pertanyaan, maksimal 200 kata."
                        ),
                    },
                    {"role": "user", "content": pertanyaan},
                ],
                "temperature": 0.2,
                "max_tokens": 900,
            }
        ).encode("utf-8")
        permintaan = urllib.request.Request(
            "https://api.perplexity.ai/chat/completions",
            data=isi,
            method="POST",
            headers={
                "Authorization": f"Bearer {kunci}",
                "Content-Type": "application/json",
                **UA,
            },
        )
        with urllib.request.urlopen(permintaan, timeout=self.timeout) as respons:
            data = json.loads(respons.read().decode("utf-8", errors="replace"))
        pilihan = data.get("choices", []) if isinstance(data, dict) else []
        pertama = pilihan[0] if pilihan and isinstance(pilihan[0], dict) else {}
        pesan = pertama.get("message", {})
        jawaban = str(
            pesan.get("content", "") if isinstance(pesan, dict) else ""
        ).strip()
        sumber = [
            str(x).strip()
            for x in (data.get("citations", []) if isinstance(data, dict) else [])
            if str(x).strip()
        ][:10]
        return {"jawaban": jawaban, "sumber": sumber}

    # ------------------------------------------------------------------
    @staticmethod
    def artikel_wikipedia(topik: str, timeout: int = 12) -> tuple[str, str]:
        url = (
            "https://id.wikipedia.org/w/api.php?action=query&format=json&prop=extracts"
            "&exintro=1&explaintext=1&redirects=1&titles=" + urllib.parse.quote(topik)
        )
        data = _dapat_json(url, timeout)
        halaman = next(iter(data.get("query", {}).get("pages", {}).values()), {})
        return str(halaman.get("title", topik)), str(halaman.get("extract", "")).strip()

    def cari_web(self, query: str) -> str:
        """Ringkasan gratis dari DuckDuckGo, fallback ke Wikipedia."""
        if not query.strip():
            return ""
        url = (
            "https://api.duckduckgo.com/?q="
            + urllib.parse.quote(query)
            + "&format=json&no_html=1&skip_disambig=1"
        )
        try:
            data = _dapat_json(url, self.timeout)
        except Exception:
            data = {}

        ringkasan = str(data.get("AbstractText", "")).strip()
        judul = str(data.get("Heading", "")).strip() or query
        sumber = str(data.get("AbstractURL", "")).strip()

        if not ringkasan:
            topik = data.get("RelatedTopics") or []
            if topik and isinstance(topik[0], dict):
                ringkasan = str(topik[0].get("Text", "")).strip()
                sumber = str(topik[0].get("FirstURL", "")).strip()
        if not ringkasan:
            topik = (
                re.sub(
                    r"^\s*(?:apa itu|jelaskan|what is|who is|cari|tentang)\s+",
                    "",
                    query,
                    flags=re.I,
                ).strip()
                or query
            )
            try:
                judul, ringkasan = self.artikel_wikipedia(topik, self.timeout)
                sumber = "https://id.wikipedia.org/wiki/" + urllib.parse.quote(
                    judul.replace(" ", "_")
                )
            except Exception:
                return ""
        if not ringkasan:
            return ""

        potong = " ".join(ringkasan.split()[:110])
        return f"{potong}…\n   Sumber: {sumber or 'DuckDuckGo'}"

    def status_ringkas(self) -> str:
        return "online" if self.aktif else "lokal"
