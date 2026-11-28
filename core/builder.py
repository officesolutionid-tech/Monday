"""Pembuat script, prompt, pengaturan, sistem, teknologi, dan aplikasi.

Semua konten dibuat secara lokal (tanpa API key). File baru ditulis ke workspace
hanya setelah konfirmasi.
"""

from __future__ import annotations

import re
from typing import Any, Callable

from .tools import AlatKerja

BAHASA = {
    "python": ("py", "python"),
    "bash": ("sh", "bash"),
    "shell": ("sh", "bash"),
    "javascript": ("js", "javascript"),
    "js": ("js", "javascript"),
    "node": ("js", "javascript"),
    "go": ("go", "go"),
    "php": ("php", "php"),
}


class Pembangun:
    def __init__(self, alat: AlatKerja, konfigurasi: dict[str, Any]):
        self.alat = alat
        self.konfigurasi = konfigurasi

    @staticmethod
    def slug(teks: str) -> str:
        return re.sub(r"[^a-z0-9]+", "_", teks.lower()).strip("_")[:32] or "proyek"

    def _script(self, topik: str, bahasa: str) -> dict[str, str]:
        ekstensi, nama_bahasa = BAHASA.get(bahasa.lower(), BAHASA["python"])
        dasar = f"proyek/{self.slug(topik)}"
        if nama_bahasa == "python":
            isi = (
                "#!/usr/bin/env python3\n"
                f'"""{topik} — dibuat oleh Monday."""\n\n'
                "from __future__ import annotations\n\n"
                "import argparse\n\n\n"
                f'def jalankan(nama: str = "dunia") -> str:\n'
                f'    """Logika utama untuk {topik}."""\n'
                '    return f"Halo, {nama}!"\n\n\n'
                "def main() -> None:\n"
                '    parser = argparse.ArgumentParser(description="' + topik + '")\n'
                '    parser.add_argument("--nama", default="dunia")\n'
                "    args = parser.parse_args()\n"
                "    print(jalankan(args.nama))\n\n\n"
                'if __name__ == "__main__":\n'
                "    main()\n"
            )
        elif nama_bahasa == "bash":
            isi = (
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                f"# {topik} — dibuat oleh Monday\n\n"
                'nama="${1:-dunia}"\n'
                'echo "Halo, $nama!"\n'
            )
        elif nama_bahasa == "javascript":
            isi = (
                "#!/usr/bin/env node\n"
                f"// {topik} — dibuat oleh Monday\n\n"
                "function jalankan(nama = 'dunia') {\n"
                "  return `Halo, ${nama}!`;\n"
                "}\n\n"
                "console.log(jalankan(process.argv[2]));\n"
            )
        elif nama_bahasa == "go":
            isi = (
                "package main\n\n"
                'import "fmt"\n\n'
                f"// {topik} — dibuat oleh Monday\n"
                "func main() {\n"
                '    fmt.Println("Halo, dunia!")\n'
                "}\n"
            )
        else:
            isi = (
                "<?php\n"
                f"// {topik} — dibuat oleh Monday\n"
                'echo "Halo, dunia!\\n";\n'
            )
        return {
            f"{dasar}/main.{ekstensi}": isi,
            f"{dasar}/README.md": (
                f"# {topik}\n\nScript {nama_bahasa} yang dibuat oleh Monday.\n\n"
                f"## Jalankan\n\n```bash\npython3 {dasar}/main.py\n```\n"
                if ekstensi == "py"
                else f"# {topik}\n\nScript {nama_bahasa} yang dibuat oleh Monday.\n"
            ),
        }

    @staticmethod
    def _prompt(topik: str) -> dict[str, str]:
        return {
            f"prompts/prompt_{Pembangun.slug(topik)}.md": (
                f"# Prompt: {topik}\n\n"
                "## System\n\n"
                f"Kamu adalah asisten ahli untuk `{topik}`. Jawab singkat, jelas, dan bisa ditindaklanjuti.\n\n"
                "## User\n\n"
                f"Bantu saya menyelesaikan tugas berikut tentang {topik}:\n"
                "{{tugas}}\n\n"
                "## Variabel\n\n"
                "- `{{tugas}}`: deskripsi pekerjaan yang ingin dikerjakan\n"
                "- `{{konteks}}`: informasi tambahan (opsional)\n\n"
                "## Format jawaban\n\n"
                "1. Ringkasan (1 paragraf)\n"
                "2. Langkah konkret\n"
                "3. Hasil akhir / file yang dihasilkan\n"
            ),
        }

    @staticmethod
    def _pengaturan(topik: str) -> dict[str, str]:
        dasar = f"proyek/{Pembangun.slug(topik)}"
        return {
            f"{dasar}/config.json": (
                "{\n"
                f'  "nama": "{topik}",\n'
                '  "versi": "1.0.0",\n'
                '  "mode": "lokal",\n'
                '  "fitur": {\n'
                '    "log": true,\n'
                '    "backup": true\n'
                "  }\n"
                "}\n"
            ),
            f"{dasar}/.env.example": (
                f"# Konfigurasi {topik}\n"
                f"APP_NAME={Pembangun.slug(topik)}\n"
                "APP_MODE=local\n"
                "LOG_LEVEL=info\n"
            ),
            f"{dasar}/README.md": (
                f"# Pengaturan {topik}\n\n"
                "Salin `.env.example` menjadi `.env`, lalu ubah nilai sesuai kebutuhan.\n"
                "File `config.json` dipakai untuk pengaturan aplikasi.\n"
            ),
        }

    @staticmethod
    def _sistem(topik: str) -> dict[str, str]:
        dasar = f"sistem/{Pembangun.slug(topik)}"
        return {
            f"{dasar}/README.md": (
                f"# Sistem: {topik}\n\n"
                "## Tujuan\n\nTuliskan tujuan sistem di sini.\n\n"
                "## Komponen\n\n- Input\n- Pemroses\n- Penyimpanan\n- Output\n\n"
                "## Menjalankan\n\n```bash\npython3 sistem/"
                + Pembangun.slug(topik)
                + "/main.py\n```\n"
            ),
            f"{dasar}/ARSITEKTUR.md": (
                f"# Arsitektur {topik}\n\n"
                "```text\n"
                " [Input] -> [Validasi] -> [Proses] -> [Penyimpanan] -> [Output]\n"
                "```\n\n"
                "- Validasi: cek format & batas nilai\n"
                "- Proses: logika bisnis utama\n"
                "- Penyimpanan: JSON lokal\n"
            ),
            f"{dasar}/ALUR.md": (
                f"# Alur kerja {topik}\n\n"
                "1. Terima input\n2. Validasi\n3. Proses\n4. Simpan hasil\n5. Laporkan status\n"
            ),
            f"{dasar}/main.py": (
                "#!/usr/bin/env python3\n"
                f'"""{topik} — kerangka sistem oleh Monday."""\n\n'
                "import json\nfrom pathlib import Path\n\n\n"
                "def proses(data: dict) -> dict:\n"
                '    data["status"] = "ok"\n'
                "    return data\n\n\n"
                "def main() -> None:\n"
                '    keluaran = proses({"topik": "' + topik + '"})\n'
                '    Path("hasil.json").write_text(json.dumps(keluaran, indent=2))\n'
                '    print("Selesai: hasil.json")\n\n\n'
                'if __name__ == "__main__":\n'
                "    main()\n"
            ),
        }

    @staticmethod
    def _aplikasi(topik: str) -> dict[str, str]:
        dasar = f"aplikasi/{Pembangun.slug(topik)}"
        return {
            f"{dasar}/app.py": (
                "#!/usr/bin/env python3\n"
                f'"""{topik} — aplikasi web minimal oleh Monday (tanpa dependensi)."""\n\n'
                "from http.server import BaseHTTPRequestHandler, HTTPServer\n\n\n"
                "class Penangan(BaseHTTPRequestHandler):\n"
                "    def do_GET(self) -> None:\n"
                f'        isi = f"<h1>{topik}</h1><p>Aplikasi berjalan.</p>".encode()\n'
                "        self.send_response(200)\n"
                '        self.send_header("Content-Type", "text/html; charset=utf-8")\n'
                "        self.end_headers()\n"
                "        self.wfile.write(isi)\n\n\n"
                'if __name__ == "__main__":\n'
                '    HTTPServer(("127.0.0.1", 8000), Penangan).serve_forever()\n'
            ),
            f"{dasar}/README.md": (
                f"# {topik}\n\nAplikasi web minimal.\n\n"
                f"Jalankan: `python3 {dasar}/app.py`, lalu buka http://127.0.0.1:8000\n"
            ),
            f"{dasar}/requirements.txt": "# Tidak ada dependensi eksternal\n",
            f"{dasar}/config.json": '{\n  "host": "127.0.0.1",\n  "port": 8000\n}\n',
        }

    @staticmethod
    def _teknologi(topik: str) -> dict[str, str]:
        dasar = f"teknologi/{Pembangun.slug(topik)}"
        return {
            f"{dasar}/REKOMENDASI.md": (
                f"# Rekomendasi teknologi: {topik}\n\n"
                "## Pilihan utama\n\n- Python 3 (logika & otomasi)\n- JSON (penyimpanan sederhana)\n"
                "- CLI (antarmuka pertama), web opsional\n\n"
                "## Alasan\n\nMudah dipasang, tidak butuh API key, dan bisa dijalankan lokal.\n"
            ),
            f"{dasar}/PERBANDINGAN.md": (
                f"# Perbandingan teknologi untuk {topik}\n\n"
                "| Kebutuhan | Pilihan | Catatan |\n|---|---|---|\n"
                "| Otomasi | Python | Paling fleksibel |\n"
                "| Web ringan | http.server | Tanpa dependensi |\n"
                "| Data | JSON | Mudah dibaca |\n"
                "| UI | CLI | Cepat dibuat |\n"
            ),
        }

    def bangun(
        self,
        jenis: str,
        topik: str,
        bahasa: str = "python",
        konfirmasi: Callable[[str], bool] | None = None,
    ) -> str:
        jenis = jenis.lower()
        topik = topik.strip() or "proyek baru"
        if "aplikasi" in jenis or jenis in {"app", "application"}:
            berkas = self._aplikasi(topik)
        elif "sistem" in jenis or jenis in {"system", "sistem"}:
            berkas = self._sistem(topik)
        elif "teknologi" in jenis or jenis in {"tech", "technology"}:
            berkas = self._teknologi(topik)
        elif "prompt" in jenis:
            berkas = self._prompt(topik)
        elif "pengaturan" in jenis or jenis in {"config", "konfigurasi"}:
            berkas = self._pengaturan(topik)
        elif "script" in jenis or "kode" in jenis or "program" in jenis:
            berkas = self._script(topik, bahasa)
        else:
            berkas = {
                f"proyek/{self.slug(topik)}/README.md": (
                    f"# {topik}\n\nDibuat oleh Monday.\n\n## Langkah berikutnya\n\n1. Tambahkan file\n2. Uji coba\n3. Rapikan\n"
                )
            }

        if self.konfigurasi.get("konfirmasi_bangun", True):
            setuju = konfirmasi or (lambda _: False)
            if not setuju(
                f"Buat {len(berkas)} file untuk {jenis} '{topik}' di workspace? [y/N] "
            ):
                return "Dibatalkan — tidak ada file yang dibuat."
        try:
            dibuat = [
                self.alat.tulis(path, isi, timpa=True) for path, isi in berkas.items()
            ]
        except OSError as e:
            return f"⚠️ Gagal membuat file: {e}"
        daftar = "\n".join(f"  - {self.alat.tampil(p)}" for p in dibuat)
        return f"🛠️ {jenis.capitalize()} **{topik}** dibuat ({len(dibuat)} file):\n{daftar}\n\nSilakan dibuka dan dikoreksi."
