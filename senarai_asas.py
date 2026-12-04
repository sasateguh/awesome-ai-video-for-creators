"""Enjin senarai — asas: pemalar, jenis, `RalatSenarai`, `Entri` (PELAN N6; dipindah dari `senarai.py` apa adanya).

Berdiri sendiri (stdlib, tiada import gilap): disalin bersama `senarai.py` ke repo senarai (D30, D152).
"""

from __future__ import annotations

import datetime as dt
import http.client
import re
import urllib.error
from dataclasses import dataclass
from typing import Callable

API = "https://api.github.com"
BAHASA = ("en", "ms")
SYARAT = ("laman_indeks", "repo_awam")
KUNCI_ATAS = {"id", "repo", "en", "ms", "pangkat", "ambang", "bundar_bintang", "buang_fork", "kecuali", "produk",
              "kategori", "entri", "cari", "github", "kategori_prompt", "prompt", "seksyen", "aset", "papar"}
TOPIK_GITHUB = re.compile(r"^[a-z0-9][a-z0-9-]{0,49}$")  # peraturan topik GitHub (huruf kecil, ≤ 50 aksara)
KUNCI_TEMPLAT = ("fail", "lencana", "pautan_bahasa", "kandungan", "entri", "fakta", "titik", "tiada_lesen",
                 "lesen_lain", "produk", "produk_lalai", "cara_tajuk", "cara", "sumbang_tajuk", "sumbang", "sumbang_fail",
                 "kad_tajuk", "kad")
FAIL_SUMBANG = "contributing.md"  # nama yang awesome-lint `awesome-contributing` wajibkan
NAMA_REPO = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")
SEMENTARA = {408, 425, 429, 500, 502, 503, 504}  # D18: gangguan yang biasanya hilang sendiri
RALAT_RANGKAIAN = (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException)  # D29
AKHIR = ".!?…"
# Blok PILIHAN (D66): [[prompt]] + [[seksyen]] + [aset]. Senarai tanpanya = keluaran sama bait seperti sebelum blok ini wujud.
FAIL_HASIL = {"gif": "pratonton.gif", "mp4": "hasil.mp4", "meta": "meta.json"}  # dalam folder `hasil` setiap prompt
KUNCI_ASET = {"pratonton_kb", "video_kb", "meta_kb", "jumlah_mb"}
LEBAR_PROMPT = (30, 120)   # [papar] lebar_prompt: had munasabah balutan baris blok prompt (D70)
LALUAN_HASIL = re.compile(r"^[a-z0-9-]+(/[a-z0-9-]+)*$")   # relatif, tiada `..`
NISBAH = re.compile(r"^[1-9][0-9]?:[1-9][0-9]?$")

AmbilJson = Callable[[str], object]
MuatLaman = Callable[[str], tuple[int, dict, str]]


class RalatSenarai(Exception):
    """`luar` = GitHub/rangkaian gagal (jaga: token/sementara/sumber, rc 3 — D152), bukan config/pepijat."""

    def __init__(self, mesej: str, kod: int | None = None, sementara: bool | None = None, luar: bool | None = None):
        super().__init__(mesej)
        self.kod = kod
        self.sementara = sementara if sementara is not None else kod in SEMENTARA
        self.luar = luar if luar is not None else kod is not None


@dataclass
class Entri:
    nama: str
    url: str
    kategori: str
    bintang: int
    tolak: dt.date
    lesen: str | None  # SPDX; "NOASSERTION" = lesen lain; None = tiada
    penerangan: str
    skor: float = 0.0
