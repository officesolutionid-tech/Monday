"""Perintah slash lengkap untuk AI Asisten Serbaguna.

Semua perintah di Bagian 2 dipetakan ke aksi nyata Monday. Perintah yang
menyangkut telepon, chat, lokasi, atau publikasi **tidak** dijalankan otomatis:
modul ini menyiapkan draf, bukti, dan meminta kata kunci konfirmasi.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from . import waktu

KATA_KUNCI = {
    "hapus": "YA HAPUS",
    "kirim": "YA KIRIM",
    "kunci": "YA KUNCI",
    "jalankan": "YA JALANKAN",
    "bagikan": "YA BAGIKAN",
    "timpa": "TIMPA",
    "simpan": "V2",
    "buka_blokir": "YA BUKA BLOKIR",
}

ALIAS: dict[str, tuple[str, ...]] = {
    "mulai": ("MULAI",),
    "mode_latar": ("MODE LATAR BELAKANG", "MODE LATAR"),
    "mode_video": ("MODE VIDEO CALL", "MODE VIDEO"),
    "mode_chat": ("MODE CHAT SAJA", "MODE CHAT"),
    "mode_suara": ("MODE SUARA",),
    "stop": ("STOP",),
    "jawab_ya_topik": ("JAWAB YA TOPIK",),
    "jawab_tidak_topik": ("JAWAB TIDAK TOPIK",),
    "agenda_ya": ("AGENDA YA",),
    "agenda_tidak": ("AGENDA TIDAK",),
    "agenda_hari_ini": ("AGENDA HARI INI",),
    "agenda_besok": ("AGENDA BESOK",),
    "agenda_tambah": ("TAMBAH AGENDA",),
    "agenda_ubah": ("UBAH AGENDA",),
    "agenda_hapus": ("HAPUS AGENDA",),
    "agenda_cek": ("CEK AGENDA",),
    "telepon_penting": ("TELEPON PENTING",),
    "telepon_telegram": ("TELEPON TELEGRAM",),
    "chat_agenda": ("CHAT AGENDA",),
    "ingatkan": ("INGATKAN SAYA",),
    "baca_file": ("BACA FILE",),
    "ekstrak_data": ("EKSTRAK DATA",),
    "buat_dokumen": ("BUAT DOKUMEN",),
    "perbaiki_file": ("PERBAIKI FILE",),
    "compare": ("COMPARE",),
    "compile": ("COMPILE",),
    "tes_file": ("TES FILE",),
    "buat_laporan": ("BUAT LAPORAN",),
    "konfirmasi_laporan": ("KONFIRMASI LAPORAN",),
    "kirim_laporan": ("KIRIM LAPORAN",),
    "bangun_aplikasi": ("BANGUN APLIKASI",),
    "buat_website": ("BUAT WEBSITE",),
    "buat_desain": ("BUAT DESAIN",),
    "ubah_bentuk": ("UBAH BENTUK",),
    "pelajari": ("PELAJARI",),
    "jalankan_tugas": ("JALANKAN TUGAS",),
    "kirim_bukti": ("KIRIM BUKTI",),
    "kirim_link": ("KIRIM LINK",),
    "cek_bukti": ("CEK BUKTI",),
    "simpan": ("SIMPAN",),
    "kunci_file": ("KUNCI FILE",),
    "buka_kunci": ("BUKA KUNCI",),
    "hapus_file": ("HAPUS FILE",),
    "update_lokasi": ("UPDATE LOKASI",),
    "bagikan_lokasi": ("BAGIKAN LOKASI",),
    "kirim_file": ("KIRIM FILE",),
    "baru": ("BARU",),
    "lanjut": ("LANJUT",),
    "ringkas": ("RINGKAS",),
    "rekomendasi": ("REKOMENDASI",),
    "scan_virus": ("SCAN VIRUS",),
    "blokir_iklan": ("BLOKIR IKLAN",),
    "cek_keamanan": ("CEK KEAMANAN",),
    "karantina": ("KARANTINA",),
    "buka_blokir": ("BUKA BLOKIR",),
    "laporan_keamanan": ("LAPORAN KEAMANAN",),
    "bantuan_perintah": ("BANTUAN PERINTAH", "BANTUAN SLASH"),
}

DIAWALI = {
    "jawab_ya_topik",
    "jawab_tidak_topik",
    "agenda_ya",
    "agenda_tidak",
    "baru",
    "lanjut",
    "bantuan_perintah",
}


def _kata(teks: Any) -> str:
    return " ".join(str(teks or "").split())


def _slug(teks: str) -> str:
    bersih = re.sub(r"[^a-z0-9]+", "-", str(teks or "").lower()).strip("-")
    return (bersih or "hasil")[:40]


class PerintahSlash:
    """Penerjemah perintah `/...` menjadi aksi Monday yang nyata."""

    def __init__(
        self,
        serbaguna: Any,
        tugas: Any,
        *,
        alat: Any = None,
        konfirmasi: Any = None,
        kemampuan: Any = None,
    ) -> None:
        self.sb = serbaguna
        self.tugas = tugas
        self.alat = alat
        self.konfirmasi = konfirmasi
        self.kemampuan = kemampuan
        if self.sb is not None:
            self.sb.state.setdefault("perintah", {}).setdefault("menunggu", None)

    # ------------------------------------------------------------------
    # Entrypoint
    # ------------------------------------------------------------------
    def tanggapi(self, teks: str) -> str:
        kanon, argumen = self._urai(teks)
        if not kanon:
            return (
                "Perintah tidak dikenal. Ketik `/BANTUAN PERINTAH` untuk daftar "
                "semua perintah."
            )
        if kanon in DIAWALI:
            return self._jalankan(kanon, argumen)
        tanya = self.sb.tanya_harian() if self.sb is not None else ""
        if tanya:
            return tanya
        return self._jalankan(kanon, argumen)

    def konfirmasi_kata(self, teks: str) -> str | None:
        """Tangani jawaban YA HAPUS / YA KIRIM / dll. None = bukan konfirmasi."""
        if self.sb is None:
            return None
        menunggu = self.sb.state.get("perintah", {}).get("menunggu")
        if not menunggu:
            return None
        jawab = _kata(teks).upper()
        if jawab in {"TIDAK", "TIDAK JALAN", "BATAL"}:
            self.sb.state["perintah"]["menunggu"] = None
            self.sb._simpan()
            return "Baik, dibatalkan. File dan data tidak diubah."
        if jawab != str(menunggu.get("kata", "")).upper():
            return (
                f"Konfirmasi belum cocok. Ketik {menunggu['kata']} untuk lanjut, "
                "Tidak untuk batal."
            )
        menunggu["hitung"] = int(menunggu.get("hitung", 0)) + 1
        butuh = 2 if menunggu.get("aksi") == "hapus_file" else 1
        if menunggu["hitung"] < butuh:
            self.sb._simpan()
            return (
                "Konfirmasi 1 dari 2 diterima. Ketik YA HAPUS sekali lagi "
                "untuk menghapus file."
            )
        self.sb.state["perintah"]["menunggu"] = None
        self.sb._simpan()
        return self._selesaikan(menunggu)

    @staticmethod
    def _urai(teks: str) -> tuple[str, str]:
        bersih = str(teks or "").strip()
        if not bersih.startswith("/"):
            return "", ""
        bagian = re.split(r"\s+-\s+|\n", bersih, maxsplit=1)
        kepala = _kata(bagian[0][1:]).upper()
        argumen = _kata(bagian[1]) if len(bagian) > 1 else ""
        urutan = sorted(
            ((alias, kanon) for kanon, aliases in ALIAS.items() for alias in aliases),
            key=lambda pasangan: len(pasangan[0]),
            reverse=True,
        )
        for alias, kanon in urutan:
            if kepala == alias:
                return kanon, argumen
            if kepala.startswith(alias + " "):
                sisa = kepala[len(alias) :].strip()
                return kanon, (sisa + " " + argumen).strip()
        return "", ""

    def _minta(
        self, aksi: str, kata: str, detail: str, data: dict[str, Any] | None = None
    ) -> str:
        self.sb.state["perintah"]["menunggu"] = {
            "aksi": aksi,
            "kata": kata,
            "detail": detail,
            "hitung": 0,
            "data": data or {},
        }
        self.sb._simpan()
        return (
            f"{detail}\nDampak: perubahan ini tidak bisa dibatalkan setelah dijalankan.\n"
            f"Lanjut? Jawab Ya untuk lanjut, Tidak untuk batal. "
            f"Ketik {kata} untuk mengonfirmasi."
        )

    def _selesaikan(self, menunggu: dict[str, Any]) -> str:
        aksi = str(menunggu.get("aksi", ""))
        data = menunggu.get("data") or {}
        if aksi == "hapus_agenda":
            return self._selesaikan_agenda(str(data.get("nama", "")))
        if aksi == "hapus_file":
            if self.alat is None:
                return "Penghapusan tidak tersedia pada sesi ini."
            try:
                path = self.alat.hapus(str(data.get("nama", "")))
            except Exception as galat:
                return f"⚠️ Gagal menghapus: {galat}"
            return f"✅ File dihapus setelah konfirmasi 2×: `{path}`."
        if aksi in {"kunci", "buka_kunci"}:
            pesan = (
                self.sb.kunci(data.get("nama", ""))
                if aksi == "kunci"
                else self.sb.buka_kunci(data.get("nama", ""))
            )
            return pesan
        if aksi == "jalankan":
            return self.sb.jalankan(str(data.get("perintah", "")))
        if aksi in {"kirim", "bagikan"}:
            tujuan = str(data.get("tujuan", "pengguna"))
            isi = str(data.get("isi", ""))
            draf = self.sb.kirim(tujuan, isi)
            self.sb.simpan_bukti(
                "draf-" + aksi,
                f"Draf {aksi} untuk {tujuan} disiapkan, belum dikirim otomatis.",
                str(self.sb.akar / "draf"),
            )
            return (
                draf
                + "\nCatatan: tidak ada konektor WhatsApp/Telegram aktif, jadi pesan "
                "belum dikirim. Periksa draf lalu kirim manual atau berikan konektor."
            )
        if aksi == "timpa":
            return self.sb.buat(
                str(data.get("jenis", "teks")),
                str(data.get("nama", "")),
                str(data.get("isi", "")),
            )
        if aksi == "buka_blokir":
            if self.kemampuan is None:
                return "Modul keamanan tidak tersedia pada sesi ini."
            return str(self.kemampuan.adsblock_buka_blokir(str(data.get("situs", ""))))
        return "Aksi selesai, tetapi pelaksananya tidak dikenal."

    # ------------------------------------------------------------------
    # Dispatcher
    # ------------------------------------------------------------------
    def _jalankan(self, kanon: str, argumen: str) -> str:
        if kanon == "bantuan_perintah":
            return self._bantuan()
        if kanon == "mulai":
            return (
                "✅ Asisten Serbaguna aktif dengan semua aturan. "
                "Saya bicara pelan dan jelas, satu pertanyaan dulu, dan tidak "
                "mengubah apa pun tanpa izin. Ketik `/BANTUAN PERINTAH` untuk daftar."
            )
        if kanon.startswith("mode_") or kanon == "stop":
            return self._mode(kanon)
        if kanon in {
            "jawab_ya_topik",
            "jawab_tidak_topik",
            "agenda_ya",
            "agenda_tidak",
        }:
            return self._jawab_harian(kanon, argumen)
        if kanon.startswith("agenda_"):
            return self._agenda(kanon, argumen)
        if kanon in {"telepon_penting", "telepon_telegram", "chat_agenda", "ingatkan"}:
            return self._komunikasi(kanon, argumen)
        if kanon in {
            "baca_file",
            "ekstrak_data",
            "buat_dokumen",
            "perbaiki_file",
            "compare",
            "compile",
            "tes_file",
        }:
            return self._berkas(kanon, argumen)
        if kanon in {"buat_laporan", "konfirmasi_laporan", "kirim_laporan"}:
            return self._laporan(kanon, argumen)
        if kanon in {"bangun_aplikasi", "buat_website", "buat_desain", "ubah_bentuk"}:
            return self._bangun(kanon, argumen)
        if kanon in {
            "pelajari",
            "jalankan_tugas",
            "kirim_bukti",
            "kirim_link",
            "cek_bukti",
        }:
            return self._tugas(kanon, argumen)
        if kanon in {"simpan", "kunci_file", "buka_kunci", "hapus_file"}:
            return self._simpan_kunci(kanon, argumen)
        if kanon in {"update_lokasi", "bagikan_lokasi", "kirim_file"}:
            return self._lokasi_kirim(kanon, argumen)
        if kanon in {
            "scan_virus",
            "blokir_iklan",
            "cek_keamanan",
            "karantina",
            "buka_blokir",
            "laporan_keamanan",
        }:
            return self._keamanan(kanon, argumen)
        if kanon in {"baru", "lanjut"}:
            return self.sb.percakapan("baru" if kanon == "baru" else "lanjut")
        if kanon == "ringkas":
            return self._ringkas()
        if kanon == "rekomendasi":
            return self._rekomendasi()
        return "Perintah ini belum tersedia."

    def _keamanan(self, kanon: str, argumen: str) -> str:
        km = self.kemampuan
        if km is None:
            return "Modul keamanan tidak tersedia pada sesi ini."
        if kanon == "scan_virus":
            return str(km.antivirus_pindai(argumen))
        if kanon == "blokir_iklan":
            return str(km.adsblock_atur(aktif=True))
        if kanon == "cek_keamanan":
            return str(km.keamanan_status())
        if kanon == "karantina":
            return str(km.antivirus_karantina(argumen))
        if kanon == "buka_blokir":
            if not argumen:
                return "Sebut situsnya. Contoh: /BUKA BLOKIR - contoh.test"
            return self._minta(
                "buka_blokir",
                KATA_KUNCI["buka_blokir"],
                f"Situs '{argumen}' akan dikecualikan dari adsblock setelah konfirmasi.",
                {"situs": argumen},
            )
        if not hasattr(km, "laporan_keamanan_pdf"):
            return "Laporan keamanan PDF tidak tersedia."
        return str(km.laporan_keamanan_pdf(self.sb))

    def _bantuan(self) -> str:
        return "\n".join(
            ["📋 Daftar perintah slash (semua sudah tersedia):"]
            + ["  /" + daftar[0] for daftar in ALIAS.values()]
            + [
                "",
                "Kata kunci konfirmasi: YA HAPUS, YA KIRIM, YA KUNCI, "
                "YA JALANKAN, YA BAGIKAN, YA BUKA BLOKIR, V2, TIMPA.",
            ]
        )

    def _mode(self, kanon: str) -> str:
        if self.sb is None:
            return "Mode tidak tersedia pada sesi ini."
        peta = {
            "mode_latar": "latar_belakang",
            "mode_video": "video_call",
            "mode_chat": "chat",
            "mode_suara": "suara",
            "stop": "latar_belakang",
        }
        mode = peta[kanon]
        self.sb.state["perintah"]["mode"] = mode
        self.sb._simpan()
        catatan = {
            "latar_belakang": "Pengingat tetap berjalan offline; bukan autostart/stealth.",
            "video_call": "Avatar dan teks tampil di layar; tidak ada wajah sintetis otomatis.",
            "chat": "Hanya chat; tidak ada telepon otomatis.",
            "suara": "Suara memakai id-ID, rate 1.1, pitch 1.05.",
        }[mode]
        return f"Mode aktif: {mode.replace('_', ' ')}. {catatan}"

    def _jawab_harian(self, kanon: str, argumen: str) -> str:
        if kanon == "jawab_ya_topik":
            return self.sb.jawab_harian("ya", argumen)
        if kanon == "jawab_tidak_topik":
            return self.sb.jawab_harian("tidak")
        if kanon == "agenda_tidak":
            self.sb.state["perintah"]["harian"]["status"] = "selesai"
            self.sb._simpan()
            return "Baik, saya akan ingatkan lagi besok ya."
        if not argumen:
            return "Sebut agenda yang perlu dicatat, dipisah koma. Contoh: /AGENDA YA - rapat 09.00, beli obat"
        items = [x.strip() for x in re.split(r"[,;]", argumen) if x.strip()]
        dibuat = []
        for item in items:
            jam = waktu.parse_jam(item) or ""
            kegiatan = re.sub(r"\bjam\s+\d{1,2}[.:]\d{2}\b", "", item, flags=re.I)
            kegiatan = _kata(kegiatan) or item
            dibuat.append(self.tugas.tambah_agenda(kegiatan, waktu.hari_ini(), jam))
        self.sb.state["perintah"]["harian"]["status"] = "selesai"
        self.sb._simpan()
        return (
            f"Baik, {len(dibuat)} agenda dicatat: "
            + ", ".join(f"{a['kegiatan']} ({a['jam'] or 'tanpa jam'})" for a in dibuat)
            + "."
        )

    def _agenda(self, kanon: str, argumen: str) -> str:
        if kanon in {"agenda_hari_ini", "agenda_cek"}:
            hari = str(waktu.hari_ini())
            items = self.tugas.daftar_agenda(hari)
            if not items:
                return f"Belum ada agenda hari ini ({hari})."
            return "📅 Agenda hari ini:\n" + "\n".join(
                f"  {i}. {a['kegiatan']} — {a['jam'] or 'tanpa jam'}"
                for i, a in enumerate(items, 1)
            )
        if kanon == "agenda_besok":
            besok = str(waktu.hari_ini() + timedelta(days=1))
            items = self.tugas.daftar_agenda(besok)
            return (
                "Agenda besok masih kosong."
                if not items
                else "📅 Agenda besok:\n"
                + "\n".join(
                    f"  {i}. {a['kegiatan']} — {a['jam'] or 'tanpa jam'}"
                    for i, a in enumerate(items, 1)
                )
            )
        if kanon == "agenda_tambah":
            jam = waktu.parse_jam(argumen) or ""
            kegiatan = re.sub(r"\bjam\s+\d{1,2}[.:]\d{2}\b", "", argumen, flags=re.I)
            kegiatan = _kata(kegiatan)
            if not kegiatan:
                return "Sebut isi agenda. Contoh: /TAMBAH AGENDA - rapat jam 09.30"
            item = self.tugas.tambah_agenda(kegiatan, waktu.hari_ini(), jam)
            return f"✅ Agenda ditambah: {item['kegiatan']} ({item['jam'] or 'tanpa jam'})."
        if kanon == "agenda_ubah":
            pola = re.match(
                r"(.+?)\s+jadi\s+(?:jam\s+)?(\d{1,2}[.:]\d{2})(?:\s+(.+))?$",
                argumen,
                re.I,
            )
            if not pola:
                return "Contoh: /UBAH AGENDA - rapat jadi jam 10.30"
            item = next(
                (
                    a
                    for a in self.tugas.daftar_agenda()
                    if pola.group(1).strip().lower() in a["kegiatan"].lower()
                ),
                None,
            )
            if item is None:
                return "Agenda itu tidak ditemukan."
            ubah: dict[str, Any] = {"jam": pola.group(2)}
            if pola.group(3):
                ubah["kegiatan"] = _kata(pola.group(3))
            hasil = self.tugas.edit_agenda(str(item["id"]), **ubah)
            return f"✅ Agenda diubah: {hasil['kegiatan']} jam {hasil['jam']}."
        if kanon == "agenda_hapus":
            if not argumen:
                return "Sebut agenda yang dihapus. Contoh: /HAPUS AGENDA - rapat"
            return self._minta(
                "hapus_agenda",
                KATA_KUNCI["hapus"],
                f"Agenda yang akan dihapus: {argumen}.",
                {"nama": argumen},
            )
        return "Perintah agenda tidak dikenal."

    def _selesaikan_agenda(self, nama: str) -> str:
        item = next(
            (
                a
                for a in self.tugas.daftar_agenda()
                if nama.lower() in a["kegiatan"].lower()
            ),
            None,
        )
        if item is None:
            return f"Agenda '{nama}' tidak ditemukan."
        self.tugas.hapus_agenda(str(item["id"]))
        return f"✅ Agenda dihapus: {item['kegiatan']}."

    def _komunikasi(self, kanon: str, argumen: str) -> str:
        slug = _slug(kanon + "-" + argumen)
        target = self.sb.akar / "draf" / f"{slug}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        if kanon == "telepon_penting":
            isi = (
                "# Draf panggilan penting\n\n"
                "Halo, selamat pagi, maaf mengganggu sebentar ya, boleh 1 menit?\n\n"
                f"Isi penting: {argumen or '(sebutkan isinya)'}\n\n"
                "Tanya satu per satu, dengarkan, lalu catat jawabannya.\n"
                "Tutup: Jadi hari ini ada agenda seperti itu, benar?\n\n"
                "Jika ditolak/tidak diangkat 2× atau sibuk: stop telepon, "
                "kirim chat dalam 1 menit: Maaf mengganggu, saya kirim lewat chat saja ya."
            )
            judul = "Draf telepon WhatsApp disiapkan"
        elif kanon == "telepon_telegram":
            isi = "# Draf panggilan Telegram\n\n" + (
                argumen or "Halo, maaf mengganggu, boleh 1 menit?"
            )
            judul = "Draf telepon Telegram disiapkan"
        elif kanon == "chat_agenda":
            isi = (
                "# Draf chat agenda\n\n"
                "Halo, selamat pagi. Boleh saya tahu agenda hari ini? "
                "Saya akan buat daftarnya untuk Anda.\n\n" + (argumen or "")
            )
            judul = "Draf chat agenda disiapkan"
        else:
            jam = waktu.parse_jam(argumen) or "09.00"
            isi = f"# Pengingat jam {jam}\n\n" + re.sub(
                r"jam\s+\d{1,2}[.:]\d{2}", "", argumen, flags=re.I
            )
            judul = f"Pengingat jam {jam} dicatat"
        target.write_text(isi, encoding="utf-8")
        self.sb.simpan_bukti(kanon, judul + " " + argumen, str(target))
        if kanon in {"chat_agenda", "ingatkan"}:
            return f"✅ {judul}. Bukti: `{target}`. Tidak ada pengiriman otomatis."
        return (
            f"✅ {judul}. Naskah: `{target}`.\n"
            "Belum ada konektor telepon aktif, jadi saya tidak menelepon otomatis. "
            "Ketik `/KIRIM FILE - telepon` bila ingin menyiapkan pesan."
        )

    def _berkas(self, kanon: str, argumen: str) -> str:
        if kanon == "baca_file":
            if not argumen:
                return "Sebut nama file. Contoh: /BACA FILE - catatan.md"
            return self.sb.baca(argumen)
        if kanon == "ekstrak_data":
            potong = argumen.split(maxsplit=1)
            if not potong:
                return "Contoh: /EKSTRAK DATA - laporan.pdf nama,tanggal"
            return self.sb.ekstrak(potong[0], potong[1] if len(potong) > 1 else "")
        if kanon == "buat_dokumen":
            potong = argumen.split(maxsplit=2)
            if len(potong) < 2:
                return "Contoh: /BUAT DOKUMEN - docx surat.md Isi surat"
            return self.sb.buat(
                potong[0], potong[1], potong[2] if len(potong) > 2 else ""
            )
        if kanon == "perbaiki_file":
            potong = argumen.split(maxsplit=1)
            if not potong:
                return "Sebut file yang diperbaiki."
            return self.sb.perbaiki(potong[0], potong[1] if len(potong) > 1 else "")
        if kanon == "compare" or kanon == "compile" or kanon == "tes_file":
            potong = argumen.split()
            if kanon == "compare":
                if len(potong) < 2:
                    return "Contoh: /COMPARE - file-a.md file-b.md"
                return self.sb.bandingkan(potong[0], potong[1])
            if not potong:
                return "Sebut nama file."
            if kanon == "compile":
                return self.sb.compile(potong[0], final="final" in potong[1:])
            return self.sb.uji(potong[0])
        return "Perintah berkas tidak dikenal."

    def _laporan(self, kanon: str, argumen: str) -> str:
        if kanon == "buat_laporan":
            if not argumen:
                return (
                    "Laporan apa yang harus dibuat? Sebut jenis, isi, dan tanggalnya."
                )
            self.sb.state["perintah"]["laporan"] = {
                "jenis": argumen,
                "isi": argumen,
                "tanggal": str(waktu.hari_ini()),
            }
            self.sb._simpan()
            return (
                "Baik. Saya catat: " + argumen + ". "
                "Ketik `/KONFIRMASI LAPORAN - jenis, isi, tanggal` untuk membuat PDF-nya."
            )
        if kanon == "konfirmasi_laporan":
            isi = argumen or str(
                (self.sb.state["perintah"].get("laporan") or {}).get("isi", "")
            )
            if not isi:
                return (
                    "Laporan apa yang harus dibuat? Sebut jenis, isi, dan tanggalnya."
                )
            tanggal = str(waktu.hari_ini())
            pola = re.search(r"\d{4}-\d{2}-\d{2}", isi)
            if pola:
                tanggal = pola.group(0)
            nama = f"laporan-{_slug(isi)}.pdf"
            hasil = self.sb.buat("dokumen", nama, isi)
            self.sb.state["perintah"]["laporan"] = None
            self.sb._simpan()
            self.sb.simpan_bukti(
                "laporan-pdf", isi, str(self.sb.workspace / nama), "Laporan"
            )
            return (
                hasil
                + f"\nRingkasan 1 kalimat: Laporan PDF '{nama}' tanggal {tanggal} siap dibaca."
            )
        if not argumen:
            return "Sebut laporan yang akan dikirim."
        return self._minta(
            "kirim",
            KATA_KUNCI["kirim"],
            f"Laporan akan dikirim ke pengguna: {argumen}.",
            {"tujuan": "WhatsApp pengguna", "isi": argumen},
        )

    def _bangun(self, kanon: str, argumen: str) -> str:
        if not argumen:
            return "Sebut tujuan atau topiknya."
        if kanon == "ubah_bentuk":
            pola = re.match(
                r"(.+?)\s+(?:menjadi|jadi|ke)\s+(\S+)\s+(.+)$", argumen, re.I | re.S
            )
            if not pola:
                return self.sb.ekspresikan("teks", "tabel", argumen)
            return self.sb.ekspresikan(
                pola.group(1).strip(), pola.group(2).strip(), pola.group(3).strip()
            )
        if kanon == "buat_desain":
            return self.sb.buat("gambar", _slug(argumen) + ".svg", argumen)
        jenis = {
            "bangun_aplikasi": "aplikasi",
            "buat_website": "website",
        }[kanon]
        return self.sb.bangun(jenis, argumen)

    def _tugas(self, kanon: str, argumen: str) -> str:
        if kanon == "pelajari":
            if not argumen:
                return "Berikan contoh tugas agar saya bisa mempelajari polanya."
            item = self.sb.catat_pembelajaran(argumen)
            return (
                f"✅ Pola dipelajari: {item['pola']}. Tugas serupa berikutnya "
                "akan saya kerjakan lebih rapi."
            )
        if kanon == "cek_bukti":
            bukti = self.sb.daftar_bukti(argumen)
            if not bukti:
                return "Belum ada bukti untuk tugas itu."
            return "📎 Bukti:\n" + "\n".join(
                f"  - {b['nama']}: {b['ringkasan']} ({'draf/disimpan' if b['terkirim'] else 'tersimpan'}) — {b['lokasi']}"
                for b in bukti[-10:]
            )
        if kanon == "kirim_bukti":
            bukti = self.sb.daftar_bukti(argumen)
            if not bukti:
                return "Belum ada bukti. Jalankan tugas dulu."
            terakhir = bukti[-1]
            return self._minta(
                "kirim",
                KATA_KUNCI["kirim"],
                f"Bukti '{terakhir['nama']}' akan disiapkan untuk dikirim: {terakhir['ringkasan']}",
                {"tujuan": "WhatsApp pengguna", "isi": terakhir["ringkasan"]},
            )
        if kanon == "kirim_link":
            nama = _slug(argumen or "hasil")
            target = self.sb.akar / "hasil" / f"{nama}.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            isi = (
                f"# {nama}\n\nLink penyimpanan lokal: {target.parent}\n\n"
                "Isi folder: hasil tugas dan bukti terkait.\n"
            )
            target.write_text(isi, encoding="utf-8")
            self.sb.simpan_bukti(
                nama, "Link penyimpanan hasil besar", str(target.parent)
            )
            return (
                f"✅ Link penyimpanan: `{target.parent}`. Ini link lokal, bukan URL publik. "
                "Jumlah/ukuran file bisa dilihat di folder itu."
            )
        if not argumen:
            return "Jalankan tugas apa? Contoh: /JALANKAN TUGAS - buat ringkasan rapat"
        pola = re.match(r"perintah\s*:\s*(.+)$", argumen, re.I)
        if pola:
            return self._minta(
                "jalankan",
                KATA_KUNCI["jalankan"],
                f"Perintah akan dijalankan di workspace: {pola.group(1)}",
                {"perintah": pola.group(1).strip()},
            )
        langkah = [
            _kata(x) for x in re.split(r"[;\n]|(?:\d+[.)]\s+)", argumen) if _kata(x)
        ]
        nama = _slug(argumen)
        target = self.sb.akar / "hasil" / f"tugas-{nama}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        isi = (
            f"# Tugas: {argumen}\n\n"
            + "\n".join(
                f"{i}. {lang}" for i, lang in enumerate(langkah or [argumen], 1)
            )
            + "\n\nStatus: langkah dicatat. Bukti berikutnya dibuat setelah aksi dijalankan.\n"
        )
        target.write_text(isi, encoding="utf-8")
        self.sb.simpan_bukti("tugas-" + nama, argumen, str(target))
        return (
            f"Belum selesai, masih proses pencatatan langkah. Rencana: `{target}`. "
            f"Sudah ada {len(langkah or [argumen])} langkah kecil."
        )

    def _simpan_kunci(self, kanon: str, argumen: str) -> str:
        if kanon == "simpan":
            potong = argumen.split(maxsplit=2)
            if len(potong) < 3:
                return "Contoh: /SIMPAN - Laporan hasil.md Ringkas isi"
            return self.sb.simpan(potong[0], potong[1], potong[2], potong[2])
        if not argumen:
            return "Sebut nama file."
        if kanon == "kunci_file":
            return self._minta(
                "kunci",
                KATA_KUNCI["kunci"],
                f"File akan dikunci: {argumen}.",
                {"nama": argumen},
            )
        if kanon == "buka_kunci":
            return self._minta(
                "buka_kunci",
                KATA_KUNCI["kunci"],
                f"Kunci file akan dibuka: {argumen}.",
                {"nama": argumen},
            )
        return self._minta(
            "hapus_file",
            KATA_KUNCI["hapus"],
            f"File akan dihapus permanen: {argumen}.",
            {"nama": argumen},
        )

    def _lokasi_kirim(self, kanon: str, argumen: str) -> str:
        if kanon == "update_lokasi":
            if not argumen:
                return (
                    "Lokasi otomatis belum tersedia di perangkat ini. "
                    "Ketik lokasi Anda, misalnya: /UPDATE LOKASI - Jakarta, dekat kantor"
                )
            self.sb.state["perintah"]["lokasi"] = argumen
            self.sb._simpan()
            return f"✅ Lokasi terbaru (dari Anda): {argumen}. Tidak dibagikan ke siapa pun."
        if kanon == "bagikan_lokasi":
            lokasi = str(self.sb.state["perintah"].get("lokasi", ""))
            if not lokasi:
                return "Belum ada lokasi. Ketik /UPDATE LOKASI dulu."
            return self._minta(
                "bagikan",
                KATA_KUNCI["bagikan"],
                f"Lokasi '{lokasi}' akan dibagikan ke {argumen or 'pihak yang disebut'}.",
                {"tujuan": argumen or "pihak yang disebut", "isi": "Lokasi: " + lokasi},
            )
        potong = argumen.split(maxsplit=1)
        if len(potong) < 2:
            return "Contoh: /KIRIM FILE - rekan hasil.pdf"
        return self._minta(
            "kirim",
            KATA_KUNCI["kirim"],
            f"File '{potong[1]}' akan dikirim ke {potong[0]}.",
            {"tujuan": potong[0], "isi": f"File: {potong[1]}"},
        )

    def _ringkas(self) -> str:
        riwayat = self.tugas.riwayat(10)
        if not riwayat:
            return "Belum ada percakapan hari ini untuk diringkas."
        poin = list(
            dict.fromkeys(_kata(item.get("teks", ""))[:100] for item in riwayat)
        )[:5]
        return "📝 Ringkasan percakapan:\n" + "\n".join(
            f"  {i}. {p}" for i, p in enumerate(poin, 1)
        )

    def _rekomendasi(self) -> str:
        entri = len(self.sb.state.get("pustaka", []))
        agenda = len(self.tugas.daftar_agenda())
        return (
            "💡 3 rekomendasi langkah berikutnya:\n"
            f"  1. Cek {agenda} agenda hari ini dan tandai yang selesai.\n"
            f"  2. Sudah ada {entri} hasil di pustaka; simpan yang belum terklasifikasi.\n"
            "  3. Uji file terakhir dengan /TES FILE sebelum dibagikan."
        )


__all__ = ["PerintahSlash", "KATA_KUNCI"]
