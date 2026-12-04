"""Enjin senarai — semakan skema config + templat, luar talian (PELAN N6; dipindah dari `senarai.py` apa adanya).

Berdiri sendiri (stdlib, tiada import gilap): disalin bersama `senarai.py` ke repo senarai (D30, D152).
"""

from __future__ import annotations

import datetime as dt
import os
import re
import sys

# Import dwi-mod (PELAN N6 §1): dalam pakej gilap = relatif; sebagai salinan dalam repo senarai (`python3 -I senarai.py`,
# folder skrip TIADA dalam sys.path) = folder fail ini dimasukkan dahulu. Satu blok sahaja; jangan import gilap.
if __package__:
    from .senarai_asas import (BAHASA, Entri, KUNCI_ASET, KUNCI_ATAS, KUNCI_TEMPLAT, LALUAN_HASIL, LEBAR_PROMPT,
        NAMA_REPO, NISBAH, SYARAT, TOPIK_GITHUB)
    from .senarai_papar import jana, slug
else:  # salinan berdiri sendiri: modul adik-beradik di sebelah fail ini
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from senarai_asas import (BAHASA, Entri, KUNCI_ASET, KUNCI_ATAS, KUNCI_TEMPLAT, LALUAN_HASIL, LEBAR_PROMPT,
        NAMA_REPO, NISBAH, SYARAT, TOPIK_GITHUB)
    from senarai_papar import jana, slug


# ── semakan skema (luar talian) ──────────────────────────────────────────────────


def periksa(cfg: dict, templat: dict) -> list[str]:
    """Semua kesilapan config + templat; kosong = sah. Tiada rangkaian (dipanggil gerbang autopilot)."""
    r: list[str] = []
    for k in sorted(set(cfg) - KUNCI_ATAS):
        r.append(f"kunci tidak dikenali: {k}")
    if not re.fullmatch(r"[a-z0-9-]+", str(cfg.get("id", ""))):
        r.append("id mesti huruf kecil/angka/sengkang")
    if cfg.get("repo") and not NAMA_REPO.match(str(cfg["repo"])):
        r.append(f"repo bukan owner/nama: {cfg['repo']}")
    for b in BAHASA:
        for k in ("tajuk", "pembuka"):
            if not str(cfg.get(b, {}).get(k, "")).strip():
                r.append(f"{b}.{k} kosong")
        t = templat.get(b, {})
        for k in KUNCI_TEMPLAT:
            if not isinstance(t.get(k), str):
                r.append(f"templat {b}.{k} tiada")
    # [github] = deskripsi + topik repo senarai: teks awam yang diluluskan bersama tajuk/pembuka (D38), terbit bait-sama.
    gh = cfg.get("github", {})
    for k in sorted(set(gh) - {"penerangan", "topik"}):
        r.append(f"github: kunci tidak dikenali: {k}")
    if gh and not str(gh.get("penerangan", "")).strip():
        r.append("github.penerangan kosong")
    topik = gh.get("topik", [])
    if gh and (not isinstance(topik, list) or not 1 <= len(topik) <= 20):
        r.append("github.topik mesti senarai 1–20 topik")
    for t in topik if isinstance(topik, list) else []:
        if not TOPIK_GITHUB.match(str(t)):
            r.append(f"github.topik tidak sah: {t!r}")
    p, a = cfg.get("pangkat", {}), cfg.get("ambang", {})
    for k in ("bintang", "aktif"):
        if not isinstance(p.get(k), (int, float)) or p[k] < 0:
            r.append(f"pangkat.{k} mesti nombor ≥ 0")
    if not isinstance(a.get("bintang_min"), int) or a["bintang_min"] < 0:
        r.append("ambang.bintang_min mesti integer ≥ 0")
    if not isinstance(a.get("hari_tidak_aktif"), int) or a["hari_tidak_aktif"] <= 0:
        r.append("ambang.hari_tidak_aktif mesti integer > 0")
    if not isinstance(cfg.get("bundar_bintang", 1), int) or cfg.get("bundar_bintang", 1) < 1:
        r.append("bundar_bintang mesti integer ≥ 1")
    elif isinstance(a.get("bintang_min"), int) and cfg.get("bundar_bintang", 1) > max(1, a["bintang_min"]):
        r.append("bundar_bintang > ambang.bintang_min — entri kecil akan tertulis ★ 0+ (D33)")
    kat = cfg.get("kategori", [])
    if not kat:
        r.append("tiada kategori")
    id_kat = [k.get("id") for k in kat]
    if len(set(id_kat)) != len(id_kat):
        r.append("id kategori berulang")
    for k in kat:
        for b in BAHASA:
            if not str(k.get(b, "")).strip():
                r.append(f"kategori {k.get('id')}: tajuk {b} kosong")
    dilihat: set[str] = set()
    for e in cfg.get("entri", []):
        n = str(e.get("repo", ""))
        if not NAMA_REPO.match(n):
            r.append(f"entri bukan owner/nama: {n!r}")
        if n.lower() in dilihat:
            r.append(f"entri berulang: {n}")
        dilihat.add(n.lower())
        if cfg.get("repo") and n.split("/")[0].lower() == str(cfg["repo"]).split("/")[0].lower():
            r.append(f"entri {n}: milik pemilik senarai sendiri — produk sendiri tidak dipangkat (§2.2)")
        if e.get("kategori") not in id_kat:
            r.append(f"entri {n}: kategori tidak dikenali {e.get('kategori')!r}")
    for n in cfg.get("kecuali", []):
        if not NAMA_REPO.match(str(n)):
            r.append(f"kecuali bukan owner/nama: {n!r}")
    c = cfg.get("cari")
    if c is not None:
        q = c.get("pertanyaan")
        if not isinstance(q, list) or not q or not all(isinstance(x, str) and x.strip() for x in q):
            r.append("cari.pertanyaan mesti senarai rentetan tidak kosong")
        if not isinstance(c.get("had", 30), int) or not 1 <= c.get("had", 30) <= 100:
            r.append("cari.had mesti integer 1–100")
    pr = cfg.get("produk")
    if pr is not None:
        if not str(pr.get("nama", "")).strip() or not str(pr.get("url", "")).startswith("https://"):
            r.append("produk perlu nama + url https://")
        b = pr.get("bilangan")
        if b is not None and not (isinstance(b, dict) and all(isinstance(b.get(k), str) and b[k] for k in ("fail", "senarai", "ada"))):
            r.append("produk.bilangan perlu fail + senarai + ada")
        for bh in BAHASA:
            if "{bilangan}" in str(pr.get(bh, "")) and b is None:
                r.append(f"produk.{bh} memakai {{bilangan}} tanpa produk.bilangan")
        if pr.get("syarat") not in SYARAT:
            r.append(f"produk.syarat mesti salah satu {SYARAT}")
        if pr.get("syarat") == "repo_awam" and not NAMA_REPO.match(str(pr.get("repo", ""))):
            r.append("produk.syarat repo_awam perlu produk.repo owner/nama")
        if pr.get("repo") and str(pr["repo"]).lower() in dilihat:
            r.append(f"produk sendiri {pr['repo']} tidak boleh menjadi entri berpangkat (§2.2)")
    r += periksa_prompt(cfg, templat)
    if not r:  # slot templat yang tidak dikenali = KeyError semasa bina; tangkap di sini, bukan di Actions
        contoh = Entri("o/n", "https://github.com/o/n", kat[0]["id"], 1, dt.date(2000, 1, 1), "MIT", "x")
        try:
            jana({**cfg, "produk": {"nama": "x", "url": "https://x"}}, templat, [contoh], True)
        except (KeyError, IndexError, ValueError, AttributeError) as e:
            r.append(f"slot templat tidak dikenali: {e!r}")
    return r


def _teks(d: object, kunci: tuple[str, ...]) -> bool:
    return isinstance(d, dict) and all(isinstance(d.get(k), str) and d[k].strip() for k in kunci)


def periksa_prompt(cfg: dict, templat: dict) -> list[str]:
    """Skema blok pilihan [[kategori_prompt]] / [[prompt]] / [[seksyen]] / [aset] + label [<bahasa>.prompt] + sauh unik."""
    r: list[str] = []
    kp, prompt, seksyen = cfg.get("kategori_prompt", []), cfg.get("prompt", []), cfg.get("seksyen", [])
    for nama, blok, kunci in (("kategori_prompt", kp, {"id", "en", "ms"}), ("prompt", prompt, {"id", "kategori", "en", "ms", "hasil", "nisbah"}),
                              ("seksyen", seksyen, {"id", "en", "ms"})):
        ids = [x.get("id") for x in blok]
        if len(set(ids)) != len(ids):
            r.append(f"id {nama} berulang")
        for x in blok:
            if not re.fullmatch(r"[a-z0-9-]+", str(x.get("id", ""))):
                r.append(f"{nama} {x.get('id')!r}: id mesti huruf kecil/angka/sengkang")
            for k in sorted(set(x) - kunci):
                r.append(f"{nama} {x.get('id')}: kunci tidak dikenali: {k}")
    for k in kp:
        if not all(isinstance(k.get(b), str) and k[b].strip() for b in BAHASA):
            r.append(f"kategori_prompt {k.get('id')}: tajuk kosong")
    id_kp = {k.get("id") for k in kp}
    for p in prompt:
        pid = p.get("id")
        if p.get("kategori") not in id_kp:
            r.append(f"prompt {pid}: kategori tidak dikenali {p.get('kategori')!r}")
        for b in BAHASA:
            for k in sorted(set(p.get(b, {})) - {"tajuk", "prompt"}):
                r.append(f"prompt {pid}.{b}: kunci tidak dikenali: {k}")
            if not _teks(p.get(b), ("tajuk", "prompt")):
                r.append(f"prompt {pid}.{b}: tajuk + prompt wajib")
            elif "```" in p[b]["prompt"]:
                r.append(f"prompt {pid}.{b}: ``` dalam prompt memecah blok kod")
        if "hasil" in p and not LALUAN_HASIL.match(str(p["hasil"])):
            r.append(f"prompt {pid}: hasil mesti laluan relatif huruf kecil (tiada ..)")
        if "nisbah" in p and not NISBAH.match(str(p["nisbah"])):
            r.append(f"prompt {pid}: nisbah mesti bentuk L:T, cth 9:16")
    for s in seksyen:
        for b in BAHASA:
            for k in sorted(set(s.get(b, {})) - {"tajuk", "badan"}):
                r.append(f"seksyen {s.get('id')}.{b}: kunci tidak dikenali: {k}")
            if not _teks(s.get(b), ("tajuk", "badan")):
                r.append(f"seksyen {s.get('id')}.{b}: tajuk + badan wajib")
    if prompt:
        aset = cfg.get("aset")
        if not isinstance(aset, dict) or set(aset) != KUNCI_ASET or not all(
                isinstance(v, int) and v > 0 for v in aset.values()):
            r.append(f"aset wajib bila ada prompt: {', '.join(sorted(KUNCI_ASET))} (integer > 0)")
        for b in BAHASA:
            lb = cfg.get(b, {}).get("prompt")
            for k in sorted(set(lb or {}) - {"hasil", "pengenalan"}):
                r.append(f"{b}.prompt: kunci tidak dikenali: {k}")
            if not _teks(lb, ("hasil",)):
                r.append(f"{b}.prompt.hasil (label hasil) wajib bila ada prompt")
                continue
            try:
                lb["hasil"].format(tajuk="t", gif="g", mp4="m", kod="k")
            except (KeyError, IndexError, ValueError) as e:
                r.append(f"{b}.prompt.hasil: slot tidak dikenali {e!r}")
        papar = cfg.get("papar", {})
        lp = papar.get("lebar_prompt") if isinstance(papar, dict) else None
        if not isinstance(papar, dict) or set(papar) - {"lebar_prompt"} or (lp is not None and not (
                isinstance(lp, int) and LEBAR_PROMPT[0] <= lp <= LEBAR_PROMPT[1])):
            r.append(f"papar: hanya lebar_prompt (integer {LEBAR_PROMPT[0]}–{LEBAR_PROMPT[1]})")
    elif cfg.get("aset") is not None or cfg.get("papar") is not None or kp:
        r.append("aset / papar / kategori_prompt tanpa sebarang prompt")
    if r or not (prompt or seksyen):
        return r
    for b in BAHASA:   # sauh = slug tajuk; GitHub menambah -1 pada pendua → pautan Threads (K11) tersasar
        t = templat.get(b, {})
        tajuk = [cfg[b]["tajuk"], t.get("kandungan", ""), t.get("cara_tajuk", ""), t.get("kad_tajuk", ""),
                 t.get("sumbang_tajuk", "")] + [str(k.get(b, "")) for k in kp + cfg.get("kategori", [])]
        tajuk += [p[b]["tajuk"] for p in prompt] + [s[b]["tajuk"] for s in seksyen]
        sauh = [slug(h) for h in tajuk]
        for d in sorted({x for x in sauh if sauh.count(x) > 1}):
            r.append(f"sauh berulang ({b}): #{d}")
    return r
