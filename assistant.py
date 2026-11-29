#!/usr/bin/env python3
"""Monday — asisten pribadi lokal/online dengan perintah suara.

Penggunaan:
    python3 assistant.py                    # mode chat interaktif
    python3 assistant.py --voice            # perintah suara + jawaban suara perempuan
    python3 assistant.py --tts "halo"       # jawab dengan suara
    python3 assistant.py "hitung 2+2"       # sekali jalan
    python3 assistant.py --demo             # contoh pekerjaan nyata
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import storage
from core.ai_sistem import ManajerAISistem
from core.brain import Layanan, Otak
from core.builder import Pembangun
from core.ekosistem import Ekosistem
from core.hakakses import HakAkses
from core.identitas import Identitas
from core.izin import ManajerIzin
from core.kemampuan import Kemampuan
from core.latar import PekerjaLatar
from core.online import SumberOnline
from core.penyamaran import Penyamaran
from core.perangkat import ManajerPerangkat
from core.perintah import PerintahSlash
from core.ruangkerja import RuangKerja
from core.serbaguna import Serbaguna
from core.settings import Pengaturan
from core.suara import Suara
from core.tasks import ManajerTugas
from core.tools import AlatKerja

KELUAR = {"keluar", "exit", "quit", ":q", "bye", "stop", "selesai"}

# Wordmark teks untuk terminal; versi grafis ada di branding/monday-wordmark.svg.
WORDMARK_CLI = """╭──────────────────────────────────╮
│  ◼  monday   ·   asisten pribadi │
╰──────────────────────────────────╯"""


def konfirmasi(teks: str, setuju_semua: bool = False) -> bool:
    if setuju_semua:
        print(teks + "y (auto)")
        return True
    try:
        return input(teks).strip().lower() in {"y", "ya", "yes", "iya"}
    except (EOFError, KeyboardInterrupt):
        return False


def bantu_bangun(
    setuju_semua: bool,
    paksa_online: bool | None = None,
    mic: bool | None = None,
    tts: bool | None = None,
    rate: int | None = None,
    voice: str | None = None,
) -> Otak:
    data = storage.muat_data()
    konfigurasi = storage.muat_konfigurasi()
    manajer = ManajerTugas(data, storage.simpan_data, data_dir=storage.TUGAS_DIR)

    def setuju(pertanyaan):
        return konfirmasi(pertanyaan, setuju_semua)

    pengaturan = Pengaturan(konfigurasi)
    alat = AlatKerja(
        storage.WORKSPACE, konfigurasi, konfirmasi=setuju, env=pengaturan.env_dict()
    )
    online = SumberOnline.dari_konfigurasi(konfigurasi)
    if paksa_online is not None:
        online.aktif = paksa_online
    suara = Suara(konfigurasi, aktif_mic=mic, aktif_tts=tts, rate=rate, voice=voice)
    izin = ManajerIzin()
    izin.interaktif = lambda pertanyaan: konfirmasi(pertanyaan, setuju_semua)
    perangkat = ManajerPerangkat()
    ai = ManajerAISistem(
        konfigurasi,
        online=online,
        workspace=storage.WORKSPACE,
        izin=izin,
        auto=setuju_semua,
    )
    kemampuan = Kemampuan(
        storage.WORKSPACE,
        setuju,
        izin=izin,
        pengaturan=pengaturan,
        alat=alat,
        suara=suara,
        perangkat=perangkat,
        online=online,
    )
    pembangun = Pembangun(alat, konfigurasi)
    serbaguna = Serbaguna(
        storage.WORKSPACE,
        setuju,
        izin=izin,
        pembangun=pembangun,
        pengaturan=pengaturan,
    )
    serbaguna.kemampuan = kemampuan
    layanan = Layanan(
        tugas=manajer,
        alat=alat,
        konfigurasi=konfigurasi,
        workspace=storage.WORKSPACE,
        konfirmasi=setuju,
        online=online,
        pengaturan=pengaturan,
        suara=suara,
        pembangun=pembangun,
        izin=izin,
        perangkat=perangkat,
        ai=ai,
        ekosistem=Ekosistem(
            storage.WORKSPACE, setuju, izin=izin, pengaturan=pengaturan, alat=alat
        ),
        kemampuan=kemampuan,
        penyamaran=Penyamaran(
            storage.WORKSPACE,
            setuju,
            izin=izin,
            pengaturan=pengaturan,
            tugas=manajer,
        ),
        identitas=Identitas(
            storage.WORKSPACE,
            setuju,
            izin=izin,
            online=online,
            kemampuan=kemampuan,
            perangkat=perangkat,
        ),
        ruangkerja=RuangKerja(
            storage.WORKSPACE, setuju, izin=izin, pengaturan=pengaturan
        ),
        hakakses=HakAkses(storage.WORKSPACE, setuju, izin=izin),
        serbaguna=serbaguna,
        perintah=PerintahSlash(
            serbaguna, manajer, alat=alat, konfirmasi=setuju, kemampuan=kemampuan
        ),
    )
    otak = Otak(layanan)
    latar = PekerjaLatar(
        konfigurasi,
        manajer,
        online=online,
        izin=None,
        suara=suara,
        proses=otak.tanggapi,
    )
    layanan.latar = latar
    latar.start()
    return otak


def jalankan_demo(otak: Otak) -> None:
    contoh = Path(__file__).resolve().parent / "contoh" / "catatan_contoh.md"
    perintah = [
        "halo",
        "tambah tugas coba monday besok jam 9 penting",
        "jadwalkan cek hasil senin jam 10",
        "catat Demo | Catatan ini dibuat otomatis saat demo.",
        "hitung 25 * 4 + 10",
        'buat file contoh/halo.txt dengan isi "Halo dari Monday!"',
        "buatkan checklist setup proyek",
        "buat script python pengingat harian",
        f"ringkas {contoh}",
        "laporan",
        "daftar file",
    ]
    for item in perintah:
        print(f"\n➜ {item}")
        print(otak.tanggapi(item))


def repl(otak: Otak) -> None:
    suara = otak.l.suara
    nama = otak.l.konfigurasi.get("nama_assisten", "Monday")
    print(
        f"🤖 {nama} — asisten pribadi siap. Ketik `bantuan` untuk daftar perintah, `keluar` untuk selesai."
    )
    print(f"   Mode: {otak.l.online.status_ringkas() if otak.l.online else 'lokal'}")
    if suara:
        print("   " + suara.status().splitlines()[0])
    print(
        f"   Data: {storage.lokasi_data()} | Workspace: {storage.lokasi_workspace()}\n"
    )

    while True:
        if suara and suara.aktif_mic:
            try:
                teks = suara.dengar()
            except Exception as e:
                print(f"⚠️ Gagal mendengar ({type(e).__name__}: {e}). Coba lagi.")
                continue
            if not teks:
                continue
            print(f"🎤 Kamu: {teks}")
        else:
            try:
                teks = input(f"{nama}> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nSampai jumpa! 👋")
                break
        if suara:
            teks = suara.bersihkan_wake(teks)
        if not teks:
            continue
        if teks.lower() in KELUAR:
            print("Sampai jumpa! 👋")
            break
        hasil = otak.tanggapi(teks)
        print(hasil)
        if suara and suara.aktif_tts:
            suara.bicara(hasil)


def main() -> int:
    # Antarmuka web dipakai HP (WebView/APK) maupun laptop (browser).
    if "--server" in sys.argv:
        sys.argv.remove("--server")
        from antarmuka.server import main as server_main

        return server_main()

    parser = argparse.ArgumentParser(
        description="Monday — asisten pribadi dengan perintah suara"
    )
    parser.add_argument(
        "perintah",
        nargs="*",
        help='perintah sekali jalan, misalnya: "tambah tugas besok"',
    )
    parser.add_argument(
        "-y", "--yes", action="store_true", help="setujui semua konfirmasi otomatis"
    )
    parser.add_argument(
        "--demo", action="store_true", help="jalankan contoh alur kerja"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--online",
        dest="paksa_online",
        action="store_true",
        default=None,
        help="paksa mode online untuk sesi ini",
    )
    mode.add_argument(
        "--offline",
        dest="paksa_online",
        action="store_false",
        default=None,
        help="paksa mode lokal untuk sesi ini",
    )
    suara_group = parser.add_argument_group("suara")
    suara_group.add_argument(
        "--voice", action="store_true", help="aktifkan mic + jawaban suara perempuan"
    )
    suara_group.add_argument(
        "--mic", action="store_true", help="aktifkan perintah suara saja"
    )
    suara_group.add_argument(
        "--tts", action="store_true", help="jawab dengan suara saja"
    )
    suara_group.add_argument(
        "--rate", type=int, default=None, help="tempo bicara, kata/menit (default 175)"
    )
    suara_group.add_argument(
        "--voice-name", default=None, help="varian suara, mis. female"
    )
    parser.add_argument(
        "--status", action="store_true", help="tampilkan status mode & suara"
    )
    args = parser.parse_args()

    mic = True if args.voice or args.mic else (False if args.tts else None)
    tts = True if args.voice or args.tts else (False if args.mic else None)
    otak = bantu_bangun(
        args.yes, args.paksa_online, mic, tts, args.rate, args.voice_name
    )

    if args.status:
        print(
            otak.l.online.status() if otak.l.online else "Mode online tidak tersedia."
        )
        print(otak.l.suara.status())
        batas = otak.l.konfigurasi.get("timeout_perintah", 0)
        print(
            f"⚙️ Batas waktu perintah: {'tanpa batas' if not batas else str(batas) + ' detik'}"
        )
        if otak.l.latar:
            print("   " + otak.l.latar.ringkas().replace("\n", "\n   "))
        if otak.l.perangkat:
            print("   " + otak.l.perangkat.ringkas().replace("\n", "\n   "))
        if otak.l.izin:
            print(
                f"   🔐 Izin: {'aktif' if otak.l.izin.state['aktif'] else 'mati'} · "
                f"mode ketat: {'ya' if otak.l.izin.state['ketat'] else 'tidak'}"
            )
        if otak.l.ai:
            aktif = otak.l.konfigurasi.get("sistem_ai_aktif", "") or "-"
            print(f"   🧠 Sistem AI: {aktif} (ketik `sistem ai` untuk daftar)")
    elif args.demo:
        jalankan_demo(otak)
    elif args.perintah:
        hasil = otak.tanggapi(" ".join(args.perintah))
        print(hasil)
        if args.tts and otak.l.suara:
            otak.l.suara.bicara(hasil)
    else:
        print(WORDMARK_CLI)
        repl(otak)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
