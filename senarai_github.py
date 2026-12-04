"""Enjin senarai — fakta GitHub: had kadar, `cari`, `kumpul`, produk/laman, `token`, `dari_fixture`
(PELAN N6 P3; dipindah dari `senarai.py` apa adanya).

Berdiri sendiri (stdlib, tiada import gilap): disalin bersama `senarai.py` ke repo senarai (D30, D152).
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Callable

# Import dwi-mod (PELAN N6 §1): dalam pakej gilap = relatif; sebagai salinan dalam repo senarai (`python3 -I senarai.py`,
# folder skrip TIADA dalam sys.path) = folder fail ini dimasukkan dahulu. Satu blok sahaja; jangan import gilap.
if __package__:
    from .senarai_asas import API, SEMENTARA, RALAT_RANGKAIAN, AmbilJson, MuatLaman, RalatSenarai, Entri
else:  # salinan berdiri sendiri: modul adik-beradik di sebelah fail ini
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from senarai_asas import API, SEMENTARA, RALAT_RANGKAIAN, AmbilJson, MuatLaman, RalatSenarai, Entri


# ── fakta ──────────────────────────────────────────────────────────────────────


# D152 (24 Nov 2026): kurasi 89 carian tanpa jeda → HTTP 403 had carian (30/min bertoken, dikongsi cron lain) → larian tumbang.
# Rujukan GitHub "Rate limits for the REST API": primer = `x-ratelimit-remaining: 0` → tunggu `x-ratelimit-reset`; sekunder =
# `retry-after`, atau ≥ 1 minit. Nilai dari `config/gilap.toml [had_github]` (`tetapan_had`); lalai di sini hanya sandaran.
LALAI_JEDA_CARIAN_S = 2.1   # 60 / 2.1 ≈ 28.6 carian seminit < 30
LALAI_HAD_TUNGGU_S = 65.0


def tetapan_had(cfg: dict) -> dict:
    """Kwarg had kadar `pembuat_ambil_json` dari config gilap (`[had_github]`)."""
    c = cfg.get("had_github") or {}
    return {"jeda_carian": float(c.get("jeda_carian_s", LALAI_JEDA_CARIAN_S)),
            "had_tunggu": float(c.get("had_tunggu_s", LALAI_HAD_TUNGGU_S))}


def tunggu_had(kod: int, pengepala, badan: str, kini: float, had: float) -> float | None:
    """Saat menunggu bila respons ialah had kadar GitHub (dihad `had`); None = bukan had kadar (403 biasa naik serta-merta)."""
    if kod not in (403, 429) or pengepala is None:
        return None
    ra = (pengepala.get("retry-after") or "").strip()
    if ra.isdigit():
        return min(float(ra), had)
    if (pengepala.get("x-ratelimit-remaining") or "").strip() == "0":
        try:
            return min(max(float(pengepala.get("x-ratelimit-reset")) - kini + 1, 1.0), had)
        except (TypeError, ValueError):
            return had
    return had if "rate limit" in (badan or "").lower() else None


def _pembuat_jeda(jeda: float, jam: Callable[[], float], tidur: Callable[[float], None]) -> Callable[[], None]:
    """Panggil SEBELUM setiap carian: tidur baki `jeda` sejak carian lepas (carian pertama tidak menunggu)."""
    akhir: list[float] = []

    def tunggu() -> None:
        if akhir and jeda > 0 and (baki := jeda - (jam() - akhir[0])) > 0:
            tidur(baki)
        akhir[:] = [jam()]
    return tunggu


def pembuat_ambil_json(token: str | None, timeout: float = 30, cuba: int = 3, rehat: float = 3.0,
                       tidur=time.sleep, jam=time.time, jeda_carian: float = LALAI_JEDA_CARIAN_S,
                       had_tunggu: float = LALAI_HAD_TUNGGU_S) -> AmbilJson:
    """GET JSON dari API GitHub; gangguan (D18/D29) dicuba semula; 404 = RalatSenarai kod 404 serta-merta. D152: had kadar
    (403/429 bertanda) = tunggu ≤ `had_tunggu` lalu cuba semula; carian dijarakkan `jeda_carian` (config `[had_github]`)."""
    h = {"User-Agent": "gilap-senarai", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    jarak = _pembuat_jeda(jeda_carian, jam, tidur)

    def sekali(url: str) -> object:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            try:
                badan = e.read().decode("utf-8", "replace")
            except (OSError, AttributeError, ValueError):
                badan = ""
            x = RalatSenarai(f"HTTP {e.code} {url}", kod=e.code)
            x.tunggu = tunggu_had(e.code, e.headers, badan, jam(), had_tunggu)
            x.sementara = x.sementara or x.tunggu is not None
            raise x from e
        except (json.JSONDecodeError, *RALAT_RANGKAIAN) as e:
            raise RalatSenarai(f"{type(e).__name__}: {getattr(e, 'reason', e)} {url}", sementara=True, luar=True) from e

    def ambil(url: str) -> object:
        for i in range(cuba):
            if "/search/" in url:
                jarak()
            try:
                return sekali(url)
            except RalatSenarai as e:
                tunggu = getattr(e, "tunggu", None)
                if (tunggu is None and e.kod not in SEMENTARA | {None}) or i == cuba - 1:
                    raise
                if tunggu is not None:
                    tidur(tunggu)
                    continue
            tidur(rehat)
        raise AssertionError("tidak tercapai")

    return ambil


def cari(cfg: dict, ambil: AmbilJson) -> list[dict]:
    """Calon BAHARU dari carian GitHub (`[cari] pertanyaan`): lulus ambang bintang, ada penerangan, bukan fork/arkib,
    belum dalam entri/kecuali/produk. Untuk kurasi manusia/agen — calon TIDAK masuk senarai dengan sendirinya."""
    from urllib.parse import quote

    c, a = cfg.get("cari") or {}, cfg["ambang"]
    sudah = {str(e["repo"]).lower() for e in cfg.get("entri", [])} | {str(n).lower() for n in cfg.get("kecuali", [])}
    if (cfg.get("produk") or {}).get("repo"):
        sudah.add(str(cfg["produk"]["repo"]).lower())
    calon: dict[str, dict] = {}
    for q in c.get("pertanyaan", []):
        jawab = ambil(f"{API}/search/repositories?q={quote(q)}&sort=stars&order=desc&per_page={c.get('had', 30)}")
        for i in jawab.get("items", []):
            n = i["full_name"]
            if (n.lower() in sudah or i.get("fork") or i.get("archived") or not (i.get("description") or "").strip()
                    or i["stargazers_count"] < a["bintang_min"]):
                continue
            calon.setdefault(n, {"repo": n, "bintang": i["stargazers_count"], "tolak": i["pushed_at"][:10],
                                 "lesen": (i.get("license") or {}).get("spdx_id"), "penerangan": i["description"],
                                 "pertanyaan": []})["pertanyaan"].append(q)
    return sorted(calon.values(), key=lambda x: (-x["bintang"], x["repo"].lower()))


def kumpul(cfg: dict, ambil: AmbilJson) -> tuple[list[Entri], list[tuple[str, str]]]:
    """(entri yang lulus, [(repo, sebab dibuang)]). Gangguan selain 404 NAIK — senarai tidak pernah ditulis dengan
    entri yang hilang kerana rangkaian."""
    a = cfg["ambang"]
    kecuali = {n.lower() for n in cfg.get("kecuali", [])}
    lulus, buang = [], []
    for e in cfg.get("entri", []):
        n = e["repo"]
        if n.lower() in kecuali:
            buang.append((n, "kecuali"))
            continue
        try:
            i = ambil(f"{API}/repos/{n}")
        except RalatSenarai as x:
            if x.kod != 404:
                raise
            buang.append((n, "tiada (404)"))
            continue
        lesen = (i.get("license") or {}).get("spdx_id")
        en = Entri(i["full_name"], f"https://github.com/{i['full_name']}", e["kategori"], int(i["stargazers_count"]),
                   dt.date.fromisoformat(i["pushed_at"][:10]), lesen, bersih(i.get("description") or ""))
        sebab = ("diarkib" if i.get("archived") else "fork" if i.get("fork") and cfg.get("buang_fork", True)
                 else "peribadi" if i.get("private") else "tiada penerangan" if not en.penerangan
                 else f"bintang < {a['bintang_min']}" if en.bintang < a["bintang_min"] else None)
        if sebab:
            buang.append((n, sebab))
        else:
            lulus.append(en)
    return lulus, buang


def bersih(teks: str) -> str:
    """Penerangan dipetik apa adanya; hanya ruang dirapatkan dan aksara markdown/HTML dilepaskan (bukan disunting)."""
    teks = " ".join("".join(c for c in teks if c.isprintable()).split())
    return re.sub(r"([\\`*_\[\]<>|#])", r"\\\1", teks)


def syarat_produk(pr: dict | None, ambil: AmbilJson, muat: MuatLaman) -> bool:
    """§2.2: baris produk sendiri hanya bila syaratnya BENAR pada larian ini. Apa-apa ralat = tidak (gagal-tertutup)."""
    if not pr:
        return False
    try:
        if pr["syarat"] == "repo_awam":
            return ambil(f"{API}/repos/{pr['repo']}").get("private") is False
        return laman_boleh_indeks(pr["url"], muat)
    except (RalatSenarai, *RALAT_RANGKAIAN, KeyError, ValueError, AttributeError):
        return False


def bilangan_produk(pr: dict, ambil: AmbilJson) -> int | None:
    """Angka dalam blok produk dikira daripada repo produk itu sendiri (cth adapter dalam registry bayarkit), tidak ditaip.
    Gagal membaca = None → blok tidak dipapar (gagal-tertutup: tiada angka basi atau rekaan)."""
    b = pr["bilangan"]
    try:
        isi = ambil(f"{API}/repos/{pr['repo']}/contents/{b['fail']}")
        data = json.loads(base64.b64decode(isi["content"]).decode("utf-8"))
        return sum(1 for x in data[b["senarai"]] if x.get(b["ada"]))
    except (RalatSenarai, *RALAT_RANGKAIAN, KeyError, ValueError, TypeError, AttributeError):
        return None


def laman_boleh_indeks(url: str, muat: MuatLaman) -> bool:
    kod, peng, html = muat(url)
    if kod != 200 or "noindex" in str({k.lower(): v for k, v in peng.items()}.get("x-robots-tag", "")).lower():
        return False
    for m in re.finditer(r"<meta\b[^>]*>", html, re.I):
        if re.search(r"name\s*=\s*[\"']?(robots|googlebot)", m.group(0), re.I) and "noindex" in m.group(0).lower():
            return False
    kod, _, robots = muat(url.rstrip("/") + "/robots.txt")
    return kod == 404 or (kod == 200 and not robots_sekat_semua(robots))


def robots_sekat_semua(robots: str) -> bool:
    """`Disallow: /` dalam kumpulan `User-agent: *` (atau Googlebot) = laman tidak boleh diindeks."""
    agen, sekat, baru = set(), False, False
    for baris in robots.splitlines():
        k, _, v = baris.split("#", 1)[0].partition(":")
        k, v = k.strip().lower(), v.strip()
        if k == "user-agent":
            if not baru:
                agen = set()
            agen.add(v.lower())
            baru = True
        elif k in ("disallow", "allow"):
            baru = False
            if k == "disallow" and v == "/" and agen & {"*", "googlebot"}:
                sekat = True
    return sekat


def muat_laman(url: str, timeout: float = 30) -> tuple[int, dict, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "gilap-senarai"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read(2_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), ""


def token() -> str | None:
    """Actions: GITHUB_TOKEN. Hos: `gh auth token` semasa larian. Tiada = API tanpa token (had 60/jam)."""
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"]
    try:
        r = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=20)
        return r.stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None


def dari_fixture(laluan: Path) -> tuple[AmbilJson, MuatLaman]:
    """Fakta luar talian: {"repos": {"o/n": <jawapan API>}, "laman": {"url": [kod, {pengepala}, "badan"]}}."""
    data = json.loads(laluan.read_text(encoding="utf-8"))
    repos = {k.lower(): v for k, v in data.get("repos", {}).items()}

    def ambil(url: str) -> object:
        n = url.removeprefix(f"{API}/repos/").lower()
        if n not in repos:
            raise RalatSenarai(f"HTTP 404 {url}", kod=404)
        return repos[n]

    def muat(url: str) -> tuple[int, dict, str]:
        kod, peng, badan = data.get("laman", {}).get(url, [404, {}, ""])
        return kod, peng, badan

    return ambil, muat
