"""Enjin senarai — pangkat + render README/contributing (PELAN N6; dipindah dari `senarai.py` apa adanya).

Berdiri sendiri (stdlib, tiada import gilap): disalin bersama `senarai.py` ke repo senarai (D30, D152).
"""

from __future__ import annotations

import datetime as dt
import math
import os
import re
import sys
import textwrap
from pathlib import Path

# Import dwi-mod (PELAN N6 §1): dalam pakej gilap = relatif; sebagai salinan dalam repo senarai (`python3 -I senarai.py`,
# folder skrip TIADA dalam sys.path) = folder fail ini dimasukkan dahulu. Satu blok sahaja; jangan import gilap.
if __package__:
    from .senarai_asas import AKHIR, BAHASA, Entri, FAIL_HASIL, FAIL_SUMBANG
else:  # salinan berdiri sendiri: modul adik-beradik di sebelah fail ini
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from senarai_asas import AKHIR, BAHASA, Entri, FAIL_HASIL, FAIL_SUMBANG


# ── pangkat + render ───────────────────────────────────────────────────────────


def pangkat(entri: list[Entri], cfg: dict, hari_ini: dt.date) -> list[Entri]:
    """Buang yang tidak aktif melebihi ambang, kira skor, susun (skor ↓, bintang ↓, nama)."""
    p, had = cfg["pangkat"], cfg["ambang"]["hari_tidak_aktif"]
    hasil = []
    for e in entri:
        hari = (hari_ini - e.tolak).days
        if hari > had:
            continue
        e.skor = p["bintang"] * math.log10(1 + e.bintang) + p["aktif"] * max(0.0, 1 - hari / had)
        hasil.append(e)
    return sorted(hasil, key=lambda e: (-round(e.skor, 9), -e.bintang, e.nama.lower()))


def bintang(n: int, bundar: int) -> str:
    """Dibundar ke BAWAH (README stabil minggu ke minggu); `+` bila nilai sebenar lebih besar."""
    if n >= 1000:
        k = math.floor(n / 100) / 10
        teks = f"{k:g}k"
        return teks + ("+" if k * 1000 < n else "")
    b = n - n % bundar
    return f"{b}" + ("+" if b < n else "")


def slug(tajuk: str) -> str:
    """Anchor tajuk GitHub: huruf kecil, buang tanda baca (kecuali - _), ruang → -."""
    return re.sub(r"[^\w\- ]", "", tajuk.strip().lower()).replace(" ", "-")


def jana(cfg: dict, templat: dict, entri: list[Entri], produk: bool | dict) -> dict[str, str]:
    """{nama fail: kandungan} untuk setiap bahasa. Tiada masa jana dalam teks — fail berubah hanya bila fakta berubah."""
    p, a = cfg["pangkat"], cfg["ambang"]
    bundar = cfg.get("bundar_bintang", 1)
    keluar = {}
    for b in BAHASA:
        t, s = templat[b], cfg[b]
        bahagian = bahagian_prompt(cfg, b)
        for k in cfg["kategori"]:
            milik = [e for e in entri if e.kategori == k["id"]]
            if not milik:
                continue
            baris = []
            for e in milik:
                lesen = t["tiada_lesen"] if not e.lesen else t["lesen_lain"] if e.lesen == "NOASSERTION" else e.lesen
                fakta = t["fakta"].format(bintang=bintang(e.bintang, bundar), lesen=lesen, aktif=e.tolak.strftime("%Y-%m"))
                pen = e.penerangan if e.penerangan[-1] in AKHIR else e.penerangan + t["titik"]
                baris.append(t["entri"].format(nama=e.nama, url=e.url, fakta=fakta, penerangan=pen))
            bahagian.append((k[b], "\n".join(baris)))
        cara = t["cara"].format(w_bintang=f"{p['bintang']:g}", w_aktif=f"{p['aktif']:g}", hari=a["hari_tidak_aktif"],
                                bintang_min=a["bintang_min"], bundar=bundar)
        # Kandungan tidak memaut "menyumbang" (awesome-lint `awesome-toc`); tiada bahagian lesen (`awesome-license`).
        bahagian += [(x[b]["tajuk"], x[b]["badan"].strip()) for x in cfg.get("seksyen", [])]   # sebelum bahagian cara pangkat
        tetap = [(t["cara_tajuk"], cara), (t["kad_tajuk"], t["kad"])]   # awesome-toc: setiap ## selain Contributing dalam Kandungan
        isi = [f"# {s['tajuk']} {t['lencana']}", t["pautan_bahasa"], f"> {s['pembuka']}"]
        if produk:
            pr = cfg["produk"]
            ganti = {"nama": pr["nama"], "url": pr["url"], **(produk if isinstance(produk, dict) else {})}
            isi.append(t["produk"].format(teks=(pr.get(b) or t["produk_lalai"]).format(**ganti)))
        if cfg.get("prompt") and s["prompt"].get("pengenalan"):
            isi.append(s["prompt"]["pengenalan"].strip())
        isi.append(f"## {t['kandungan']}")
        isi.append("\n".join(_kandungan(h, badan) for h, badan in bahagian + tetap))
        for h, badan in bahagian + tetap + [(t["sumbang_tajuk"], t["sumbang"])]:
            isi += [f"## {h}", badan]
        keluar[t["fail"]] = "\n\n".join(isi) + "\n"
    # Satu contributing.md dua bahasa (awesome-lint mewajibkan nama ini); kriteria = nombor config yang sama.
    keluar[FAIL_SUMBANG] = "\n\n".join(
        templat[b]["sumbang_fail"].format(bintang_min=a["bintang_min"], hari=a["hari_tidak_aktif"]).strip()
        for b in BAHASA) + "\n"
    return keluar


def _kandungan(h: str, badan: str) -> str:
    """Baris Kandungan satu bahagian; tajuk ### di dalamnya (prompt) dipaut bersarang supaya setiap prompt ada pautan terus."""
    return "\n".join([f"- [{h}](#{slug(h)})"] + [f"  - [{x}](#{slug(x)})" for x in re.findall(r"^### (.+)$", badan, re.M)])


def bahagian_prompt(cfg: dict, b: str) -> list[tuple[str, str]]:
    """[(tajuk kategori_prompt, badan)] — setiap prompt = ### tajuk + blok ```text + pratonton/pautan bila `hasil` ada.
    Kategori tanpa prompt tidak dipapar. Label datang dari [<bahasa>.prompt] config senarai (bukan templat bersama)."""
    keluar, lebar = [], cfg.get("papar", {}).get("lebar_prompt")
    for k in cfg.get("kategori_prompt", []):
        blok = []
        for p in (x for x in cfg.get("prompt", []) if x["kategori"] == k["id"]):
            isi = [f"### {p[b]['tajuk']}", f"```text\n{balut(p[b]['prompt'].strip(), lebar)}\n```"]
            if p.get("hasil"):
                d = p["hasil"]
                isi.append(cfg[b]["prompt"]["hasil"].format(
                    tajuk=p[b]["tajuk"], gif=f"{d}/{FAIL_HASIL['gif']}", mp4=f"{d}/{FAIL_HASIL['mp4']}", kod=d))
            blok.append("\n\n".join(isi))
        if blok:
            keluar.append((k[b], "\n\n".join(blok)))
    return keluar


def balut(teks: str, lebar: int | None) -> str:
    """Balut setiap baris prompt pada `lebar` aksara ([papar] lebar_prompt, D70): GitHub tidak membalut blok kod, jadi baris
    panjang menatal mendatar dalam kotaknya. Tiada lebar = teks asal. Perkataan tidak dipecah; setiap baris asal jadi
    perenggan (dipisah baris kosong) supaya struktur prompt kekal kelihatan selepas dibalut."""
    if not lebar:
        return teks
    return "\n\n".join(textwrap.fill(b, lebar, break_long_words=False, break_on_hyphens=False)
                       for b in teks.split("\n") if b.strip())


def tulis(folder: Path, fail: dict[str, str]) -> list[str]:
    """Tulis hanya fail yang kandungannya berbeza; pulangkan nama yang ditulis (kosong = tiada perubahan)."""
    folder.mkdir(parents=True, exist_ok=True)
    ditulis = []
    for nama, isi in fail.items():
        laluan = folder / nama
        if laluan.exists() and laluan.read_text(encoding="utf-8") == isi:
            continue
        tmp = laluan.with_name(f".{nama}.tmp")
        tmp.write_text(isi, encoding="utf-8")
        os.replace(tmp, laluan)
        ditulis.append(nama)
    return ditulis
