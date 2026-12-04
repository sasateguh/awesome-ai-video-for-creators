"""Modul senarai: senarai berpangkat yang dijana mesin (PELAN-senarai-niche §2.1–2.2, D30).

Config satu senarai (`config/senarai/<id>.toml`) + templat bersama (`config/templat/senarai.toml`) → fakta GitHub setiap
entri (bintang, tolakan terakhir, lesen, arkib, fork, penerangan) → pangkat ikut formula config → `README.md` (EN) +
`README.ms.md` (BM). Fail ditulis HANYA bila kandungannya berubah (tiada komit kosong dalam repo senarai).

Fail ini BERDIRI SENDIRI (stdlib, tiada import gilap): ia disalin ke repo senarai dan dijalankan oleh Actions di sana
(`python3 senarai.py bina --config senarai.toml --templat templat.toml --keluar .`). Tiada ayat pembaca di sini —
setiap perkataan awam datang daripada config/templat; mesej dalam fail ini untuk pengendali sahaja.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

# Import dwi-mod (PELAN N6 §1): dalam pakej gilap = relatif; sebagai salinan dalam repo senarai (`python3 -I senarai.py`,
# folder skrip TIADA dalam sys.path) = folder fail ini dimasukkan dahulu. Satu blok sahaja; jangan import gilap.
if __package__:
    from .senarai_asas import (API, BAHASA, SYARAT, KUNCI_ATAS, TOPIK_GITHUB, KUNCI_TEMPLAT, FAIL_SUMBANG, NAMA_REPO,
        SEMENTARA, RALAT_RANGKAIAN, AKHIR, FAIL_HASIL, KUNCI_ASET, LEBAR_PROMPT, LALUAN_HASIL, NISBAH, AmbilJson,
        MuatLaman, RalatSenarai, Entri)
    from .senarai_papar import pangkat, bintang, slug, jana, _kandungan, bahagian_prompt, balut, tulis
    from .senarai_periksa import periksa, _teks, periksa_prompt
    from .senarai_github import (LALAI_JEDA_CARIAN_S, LALAI_HAD_TUNGGU_S, tetapan_had, tunggu_had, _pembuat_jeda,
        pembuat_ambil_json, cari, kumpul, bersih, syarat_produk, bilangan_produk, laman_boleh_indeks,
        robots_sekat_semua, muat_laman, token, dari_fixture)
else:  # salinan berdiri sendiri: modul adik-beradik di sebelah fail ini
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from senarai_asas import (API, BAHASA, SYARAT, KUNCI_ATAS, TOPIK_GITHUB, KUNCI_TEMPLAT, FAIL_SUMBANG, NAMA_REPO,
        SEMENTARA, RALAT_RANGKAIAN, AKHIR, FAIL_HASIL, KUNCI_ASET, LEBAR_PROMPT, LALUAN_HASIL, NISBAH, AmbilJson,
        MuatLaman, RalatSenarai, Entri)
    from senarai_papar import pangkat, bintang, slug, jana, _kandungan, bahagian_prompt, balut, tulis
    from senarai_periksa import periksa, _teks, periksa_prompt
    from senarai_github import (LALAI_JEDA_CARIAN_S, LALAI_HAD_TUNGGU_S, tetapan_had, tunggu_had, _pembuat_jeda,
        pembuat_ambil_json, cari, kumpul, bersih, syarat_produk, bilangan_produk, laman_boleh_indeks,
        robots_sekat_semua, muat_laman, token, dari_fixture)


# Nama yang tidak dipakai fail ini tetapi diimport semula untuk pengguna `senarai.<x>` (kurasi, papan, jaga, ujian, PELAN N6
# Fakta) — rujukan di sini supaya pyflakes tidak menganggapnya import tidak terpakai.
_IMPORT_SEMULA = (bintang, API, BAHASA, SYARAT, KUNCI_ATAS, TOPIK_GITHUB, KUNCI_TEMPLAT, FAIL_SUMBANG, NAMA_REPO,
                  SEMENTARA, RALAT_RANGKAIAN, AKHIR, FAIL_HASIL, KUNCI_ASET, LEBAR_PROMPT, LALUAN_HASIL, NISBAH, slug,
                  _kandungan, bahagian_prompt, balut, _teks, periksa_prompt, LALAI_JEDA_CARIAN_S, LALAI_HAD_TUNGGU_S,
                  tetapan_had, tunggu_had, _pembuat_jeda, bersih, laman_boleh_indeks, robots_sekat_semua)


def muat_toml(laluan: Path) -> dict:
    with open(laluan, "rb") as f:
        return tomllib.load(f)


@dataclass
class Hasil:
    entri: list[Entri]
    buang: list[tuple[str, str]]
    produk: bool
    ditulis: list[str]


def bina(cfg: dict, templat: dict, keluar: Path, ambil: AmbilJson, muat: MuatLaman, hari_ini: dt.date) -> Hasil:
    salah = periksa(cfg, templat)
    if salah:
        raise RalatSenarai("config tidak sah: " + "; ".join(salah))
    lulus, buang = kumpul(cfg, ambil)
    berpangkat = pangkat(lulus, cfg, hari_ini)
    kekal = {id(e) for e in berpangkat}
    buang += [(e.nama, f"tiada tolakan > {cfg['ambang']['hari_tidak_aktif']} hari") for e in lulus if id(e) not in kekal]
    pr: bool | dict = syarat_produk(cfg.get("produk"), ambil, muat)
    if pr and cfg["produk"].get("bilangan"):
        n = bilangan_produk(cfg["produk"], ambil)
        pr = {"bilangan": n} if n else False
    return Hasil(berpangkat, buang, bool(pr), tulis(keluar, jana(cfg, templat, berpangkat, pr)))



def laporan(h: Hasil) -> str:
    baris = [f"{len(h.entri)} entri berpangkat · baris produk: {'ya' if h.produk else 'tidak'} · "
             f"ditulis: {', '.join(h.ditulis) or 'tiada perubahan'}"]
    baris += [f"  dibuang {n}: {s}" for n, s in h.buang]
    return "\n".join(baris)


def laporan_cari(calon: list[dict]) -> str:
    baris = [f"{len(calon)} calon baharu (kurasi: tambah [[entri]] atau masukkan ke kecuali)"]
    baris += [f"  {c['bintang']:>6}★ {c['tolak']} {c['lesen'] or '-':12} {c['repo']} — {c['penerangan'][:100]}"
              for c in calon]
    return "\n".join(baris)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="senarai.py")
    sub = ap.add_subparsers(dest="arahan", required=True)
    for nama in ("bina", "periksa", "cari"):
        s = sub.add_parser(nama)
        s.add_argument("--config", required=True)
        s.add_argument("--templat", required=True)
        if nama == "bina":
            s.add_argument("--keluar", required=True)
            s.add_argument("--fakta", help="fixture JSON (luar talian)")
    args = ap.parse_args(argv)
    cfg, templat = muat_toml(Path(args.config)), muat_toml(Path(args.templat))
    if args.arahan == "periksa":
        salah = periksa(cfg, templat)
        print("\n".join(f"✗ {s}" for s in salah) or f"✓ {args.config}")
        return 1 if salah else 0
    if args.arahan == "cari":
        print(laporan_cari(cari(cfg, pembuat_ambil_json(token()))))
        return 0
    ambil, muat = dari_fixture(Path(args.fakta)) if args.fakta else (pembuat_ambil_json(token()), muat_laman)
    try:
        h = bina(cfg, templat, Path(args.keluar), ambil, muat, dt.datetime.now(dt.timezone.utc).date())
    except RalatSenarai as e:
        print(f"✗ {e} — tiada fail ditulis")
        return 1
    print(laporan(h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
