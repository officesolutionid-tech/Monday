"""Pembuat script, prompt, pengaturan, sistem, teknologi, dan aplikasi.

Semua konten dibuat secara lokal (tanpa API key). File baru ditulis ke workspace
hanya setelah konfirmasi.
"""

from __future__ import annotations

import html
import json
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

# Aplikasi hasil generator: proyek CRUD lengkap berbasis standard library.
# Placeholder __JUDUL__ diganti memakai json.dumps / html.escape agar aman.
APP_TEMPLATE = '''#!/usr/bin/env python3
"""__JUDUL__ — aplikasi catatan oleh Monday (tanpa dependensi)."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

AKAR = Path(__file__).resolve().parent
DATA_FILE = AKAR / "data" / "catatan.json"
KONFIG_FILE = AKAR / "config.json"
KUNCI = threading.Lock()
BATAS = 1024 * 1024
JUDUL = __JUDUL__


def konfigurasi() -> tuple[str, int]:
    """Baca host/port dari config.json dengan nilai wajar."""
    try:
        data = json.loads(KONFIG_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    host = str(data.get("host", "127.0.0.1"))
    try:
        port = int(data.get("port", 8000))
    except (TypeError, ValueError):
        port = 8000
    return host, port if 1 <= port <= 65535 else 8000


def muat() -> list[dict[str, str]]:
    try:
        isi = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(isi, list):
        return []
    return [item for item in isi if isinstance(item, dict)]


def simpan(data: list[dict[str, str]]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, sementara = tempfile.mkstemp(
        dir=DATA_FILE.parent, prefix=".catatan-", suffix=".json"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as berkas:
            json.dump(data, berkas, ensure_ascii=False, indent=2)
            berkas.write("\\n")
        os.replace(sementara, DATA_FILE)
    finally:
        if os.path.exists(sementara):
            os.unlink(sementara)


def id_berikutnya(data: list[dict[str, str]]) -> str:
    angka = [
        int(item["id"])
        for item in data
        if str(item.get("id", "")).isdigit()
    ]
    return str(max(angka, default=0) + 1)


class Penangan(BaseHTTPRequestHandler):
    server_version = "MondayNotes/1.0"

    def _kirim(self, status: int, isi: bytes, jenis: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", jenis)
        self.send_header("Content-Length", str(len(isi)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(isi)

    def _json(self, status: int, data: object) -> None:
        isi = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._kirim(status, isi, "application/json; charset=utf-8")

    def _badan(self) -> dict[str, object]:
        try:
            panjang = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            panjang = 0
        if panjang <= 0 or panjang > BATAS:
            return {}
        try:
            data = json.loads(self.rfile.read(panjang))
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def do_GET(self) -> None:
        jalur = urlparse(self.path).path
        if jalur == "/":
            isi = (AKAR / "static" / "index.html").read_bytes()
            self._kirim(200, isi, "text/html; charset=utf-8")
        elif jalur in ("/app.js", "/style.css"):
            nama = jalur.lstrip("/")
            isi = (AKAR / "static" / nama).read_bytes()
            jenis = (
                "text/javascript; charset=utf-8"
                if nama.endswith(".js")
                else "text/css; charset=utf-8"
            )
            self._kirim(200, isi, jenis)
        elif jalur == "/api/catatan":
            with KUNCI:
                self._json(200, muat())
        else:
            self._json(404, {"error": "Tidak ditemukan"})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/catatan":
            self._json(404, {"error": "Tidak ditemukan"})
            return
        badan = self._badan()
        judul = str(badan.get("judul", "")).strip()[:200]
        isi = str(badan.get("isi", "")).strip()[:5000]
        if not judul:
            self._json(400, {"error": "Judul wajib diisi"})
            return
        with KUNCI:
            data = muat()
            item = {
                "id": id_berikutnya(data),
                "judul": judul,
                "isi": isi,
            }
            data.append(item)
            simpan(data)
        self._json(201, item)

    def do_DELETE(self) -> None:
        jalur = urlparse(self.path).path
        if not jalur.startswith("/api/catatan/"):
            self._json(404, {"error": "Tidak ditemukan"})
            return
        target = unquote(jalur.split("/", 3)[-1])
        with KUNCI:
            data = muat()
            sisa = [item for item in data if str(item.get("id")) != target]
            if len(sisa) == len(data):
                self._json(404, {"error": "Catatan tidak ditemukan"})
                return
            simpan(sisa)
        self._kirim(204, b"", "text/plain; charset=utf-8")

    def log_message(self, format: str, *args: object) -> None:
        pass


def main() -> None:
    host, port = konfigurasi()
    with ThreadingHTTPServer((host, port), Penangan) as server:
        print("✅ " + JUDUL + ": http://" + host + ":" + str(port))
        server.serve_forever()


if __name__ == "__main__":
    main()
'''

INDEX_TEMPLATE = """<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__JUDUL__</title>
<link rel="stylesheet" href="/style.css">
</head>
<body>
<main>
  <div class="merek" aria-label="Logo Monday">
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 140" role="img">
      <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#7c8cff"/><stop offset="1" stop-color="#b06bff"/>
      </linearGradient></defs>
      <rect x="1" y="1" width="518" height="138" rx="32" fill="#0b1020" stroke="#2a3558" stroke-width="2"/>
      <rect x="12" y="18" width="104" height="104" rx="26" fill="url(#g)"/>
      <text x="64" y="105" text-anchor="middle" font-family="sans-serif" font-size="86" font-weight="700" fill="#fff">m</text>
      <path d="M96 37a17 17 0 1 0 8 30A18 18 0 0 1 96 37z" fill="#fff"/>
      <text x="140" y="99" font-family="sans-serif" font-size="78" font-weight="700" fill="url(#g)">monday</text>
    </svg>
  </div>
  <h1>__JUDUL__</h1>
  <p class="sub">Catatan lokal — dibuat oleh Monday.</p>
  <form id="form">
    <input id="judul" maxlength="200" placeholder="Judul catatan" required>
    <textarea id="isi" maxlength="5000" placeholder="Isi catatan"></textarea>
    <button type="submit">Simpan</button>
  </form>
  <p id="pesan" role="status"></p>
  <ul id="daftar"></ul>
</main>
<script src="/app.js"></script>
</body>
</html>
"""

APP_JS = """const daftar = document.getElementById('daftar');
const pesan = document.getElementById('pesan');
const form = document.getElementById('form');

function tampilkanPesan(teks) { pesan.textContent = teks || ''; }

function buatItem(item) {
  const li = document.createElement('li');
  const judul = document.createElement('strong');
  judul.textContent = item.judul;
  const isi = document.createElement('p');
  isi.textContent = item.isi || '(tanpa isi)';
  const hapus = document.createElement('button');
  hapus.className = 'hapus';
  hapus.textContent = 'Hapus';
  hapus.onclick = async () => {
    const respons = await fetch('/api/catatan/' + encodeURIComponent(item.id), { method: 'DELETE' });
    if (!respons.ok) { tampilkanPesan('Gagal menghapus catatan.'); return; }
    await muat();
  };
  li.append(judul, isi, hapus);
  return li;
}

async function muat() {
  try {
    const respons = await fetch('/api/catatan');
    const data = await respons.json();
    daftar.replaceChildren(...data.map(buatItem));
    tampilkanPesan(data.length ? '' : 'Belum ada catatan.');
  } catch (e) {
    tampilkanPesan('Tidak bisa memuat catatan.');
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const judul = document.getElementById('judul');
  const isi = document.getElementById('isi');
  try {
    const respons = await fetch('/api/catatan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ judul: judul.value, isi: isi.value })
    });
    if (!respons.ok) { tampilkanPesan('Judul wajib diisi.'); return; }
    judul.value = '';
    isi.value = '';
    await muat();
  } catch (e) {
    tampilkanPesan('Tidak bisa menyimpan catatan.');
  }
});

muat();
"""

APP_CSS = """:root { color-scheme: light dark; font-family: system-ui, sans-serif; }
body { margin: 0; padding: 2rem 1rem; background: #0f172a; color: #e2e8f0; }
main { max-width: 42rem; margin: auto; }
.merek svg { width: 132px; height: auto; display: block; margin-bottom: 1rem; }
h1 { margin-bottom: .25rem; }
.sub { color: #94a3b8; margin-top: 0; }
form { display: grid; gap: .6rem; margin: 1.5rem 0; }
input, textarea { width: 100%; box-sizing: border-box; padding: .6rem; border-radius: .5rem; border: 1px solid #475569; background: #1e293b; color: inherit; font: inherit; }
textarea { min-height: 6rem; resize: vertical; }
button { padding: .55rem 1rem; border: 0; border-radius: .5rem; background: #38bdf8; color: #0f172a; font-weight: 600; cursor: pointer; }
button.hapus { background: #f87171; color: #1c1917; padding: .3rem .7rem; }
ul { list-style: none; padding: 0; display: grid; gap: .75rem; }
li { padding: .8rem 1rem; border-radius: .7rem; background: #1e293b; border: 1px solid #334155; }
li p { margin: .35rem 0 .7rem; white-space: pre-wrap; }
#pesan { color: #fbbf24; }
"""

APP_TEST_TEMPLATE = '''"""Tes otomatis untuk aplikasi yang dibuat Monday."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


class UjiAplikasi(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        app.DATA_FILE = Path(self.tmp.name) / "catatan.json"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Penangan)
        self.utas = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.utas.start()
        self.asal = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.utas.join(timeout=2)
        self.tmp.cleanup()

    def _permintaan(self, jalur: str, data=None, metode: str = "GET"):
        badan = json.dumps(data).encode("utf-8") if data is not None else None
        header = {"Content-Type": "application/json"} if badan else {}
        permintaan = Request(
            self.asal + jalur, data=badan, method=metode, headers=header
        )
        with urlopen(permintaan, timeout=5) as respons:
            isi = respons.read()
            return respons.status, json.loads(isi) if isi else None

    def test_halaman_utama(self) -> None:
        with urlopen(self.asal + "/", timeout=5) as respons:
            self.assertEqual(respons.status, 200)
            self.assertIn(b"<h1>", respons.read())

    def test_crud_catatan(self) -> None:
        status, item = self._permintaan(
            "/api/catatan", {"judul": "Uji", "isi": "halo"}, "POST"
        )
        self.assertEqual(status, 201)
        self.assertEqual(item["judul"], "Uji")

        status, senarai = self._permintaan("/api/catatan")
        self.assertEqual(status, 200)
        self.assertTrue(any(x["id"] == item["id"] for x in senarai))

        status, _ = self._permintaan(
            "/api/catatan/" + item["id"], metode="DELETE"
        )
        self.assertEqual(status, 204)

        status, senarai = self._permintaan("/api/catatan")
        self.assertFalse(any(x["id"] == item["id"] for x in senarai))


if __name__ == "__main__":
    unittest.main()
'''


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
        judul = topik.strip() or "Catatan"
        dasar = f"aplikasi/{Pembangun.slug(judul)}"
        app_py = APP_TEMPLATE.replace(
            "__JUDUL__", json.dumps(judul, ensure_ascii=False)
        )
        indeks = INDEX_TEMPLATE.replace("__JUDUL__", html.escape(judul))
        return {
            f"{dasar}/app.py": app_py,
            f"{dasar}/static/index.html": indeks,
            f"{dasar}/static/app.js": APP_JS,
            f"{dasar}/static/style.css": APP_CSS,
            f"{dasar}/data/catatan.json": "[]\n",
            f"{dasar}/config.json": '{\n  "host": "127.0.0.1",\n  "port": 8000\n}\n',
            f"{dasar}/requirements.txt": "# Tidak ada dependensi eksternal\n",
            f"{dasar}/.gitignore": "__pycache__/\n*.pyc\n",
            f"{dasar}/README.md": (
                f"# {judul}\n\n"
                "Aplikasi web catatan (CRUD) lengkap, dibuat oleh Monday "
                "dengan Python standard library — tanpa API key dan tanpa dependensi.\n\n"
                "## Jalankan\n\n"
                f"```bash\ncd {dasar}\npython3 app.py\n```\n\n"
                "Lalu buka http://127.0.0.1:8000 — ubah `host`/`port` di "
                "`config.json` bila perlu.\n\n"
                "## API\n\n"
                "| Metode | Path | Fungsi |\n|---|---|---|\n"
                "| GET | `/` | Antarmuka web |\n"
                "| GET | `/api/catatan` | Daftar catatan |\n"
                "| POST | `/api/catatan` | Tambah catatan (`judul`, `isi`) |\n"
                "| DELETE | `/api/catatan/<id>` | Hapus catatan |\n\n"
                "Contoh:\n\n"
                "```bash\n"
                "curl -X POST http://127.0.0.1:8000/api/catatan \\\n"
                '  -H "Content-Type: application/json" \\\n'
                '  -d \'{"judul":"Beli susu","isi":"Senin pagi"}\'\n'
                "curl http://127.0.0.1:8000/api/catatan\n"
                "```\n\n"
                "Data tersimpan di `data/catatan.json` secara atomik.\n\n"
                "## Tes\n\n"
                "```bash\n"
                f"python3 -m unittest discover -s {dasar}/tests -v\n"
                "```\n"
            ),
            f"{dasar}/tests/test_app.py": APP_TEST_TEMPLATE,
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
        *,
        pratinjau: bool = False,
        timpa: bool = False,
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

        daftar_rencana = "\n".join(f"  - {path}" for path in berkas)
        if pratinjau:
            return (
                "🔍 Pratinjau — tidak ada file yang ditulis.\n"
                f"{len(berkas)} file untuk {jenis} '{topik}':\n{daftar_rencana}"
            )

        bentrokan = [path for path in berkas if (self.alat.workspace / path).exists()]
        if self.konfigurasi.get("konfirmasi_bangun", True):
            setuju = konfirmasi or (lambda _: False)
            if not setuju(
                f"Buat {len(berkas)} file untuk {jenis} '{topik}' di workspace? [y/N] "
            ):
                return "Dibatalkan — tidak ada file yang dibuat."
            if bentrokan and not timpa:
                if not setuju(
                    f"Akan menimpa {len(bentrokan)} file yang sudah ada. Lanjut? [y/N] "
                ):
                    return "Dibatalkan — tidak ada file yang ditimpa."

        try:
            dibuat = [
                self.alat.tulis(path, isi, timpa=True) for path, isi in berkas.items()
            ]
        except OSError as e:
            return f"⚠️ Gagal membuat file: {e}"
        daftar = "\n".join(f"  - {self.alat.tampil(p)}" for p in dibuat)
        return f"🛠️ {jenis.capitalize()} **{topik}** dibuat ({len(dibuat)} file):\n{daftar}\n\nSilakan dibuka dan dikoreksi."
