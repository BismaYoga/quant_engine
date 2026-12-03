#!/usr/bin/env python3
"""
quant_engine/antigorengan.py — Anti-Gorengan Healthy Trend + Automated News/UMA Sanity Filter
Digunakan bersama oleh bsjp_screener.py dan preopen_screener.py.

Dua lapis proteksi:
  1. Filter Tren Sehat (Zero-Lookahead): memblokir saham downtrend / dead-cat bounce 1 hari ARA.
  2. News & UMA Sanity Check (Google News RSS via IPv4): memblokir emiten yang sedang tersandung
     berita negatif, UMA, suspensi, delisting, PKPU/pailit, polemik, atau kasus hukum.
"""

import email.utils
import re
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

# Keyword berita berisiko tinggi (blokir otomatis jika muncul di berita 45 hari terakhir)
SEVERE_NEWS_KEYWORDS = [
    "uma",
    "unusual market activity",
    "suspensi",
    "disuspensi",
    "delisting",
    "pailit",
    "pkpu",
    "gagal bayar",
    "pemantauan khusus",
    "call auction",
    "polemik",
    "ambles",
    "investor kabur",
    "tersangka",
    "korupsi",
    "fraud",
    "manipulasi",
    "digugat",
    "sanksi bei",
    "sanksi ojk",
    "rugi bersih",
    "rugi bengkak",
    "rugi melonjak",
    "bangkrut",
    "likuidasi",
]

# Keyword negatif ringan (hanya blokir jika muncul di 30 hari terakhir + saham berpola spike)
MODERATE_NEWS_KEYWORDS = [
    "anjlok",
    "terjun bebas",
    "longsor",
    "turun tajam",
    "kabur",
    "dilepas massal",
    "masalah keuangan",
    "utang jatuh tempo",
]

# Cache in-process agar tidak fetch berulang untuk ticker yang sama dalam 1 sesi
_NEWS_CACHE = {}


def is_healthy_trend(f: dict, mode: str = "F2_GC") -> tuple[bool, str]:
    """
    Verifikasi apakah saham berada di struktur tren sehat (bukan gorengan downtrend 1 hari).
    f wajib memiliki: c, sma20, sma50 (opsional: prev_c, prev_sma20, ret20_prev).
    """
    c = float(f.get("c", 0.0))
    sma20 = float(f.get("sma20", 0.0))
    sma50 = float(f.get("sma50", 0.0))
    prev_c = float(f.get("prev_c", c))
    prev_sma20 = float(f.get("prev_sma20", sma20))
    ret20_prev = float(f.get("ret20_prev", 0.0))

    if sma20 <= 0 or sma50 <= 0:
        return False, "Data MA20/MA50 tidak cukup"

    if mode == "F1_UPTREND":
        if c <= sma20:
            return False, f"Close {c:.0f} <= SMA20 {sma20:.0f}"
        if c <= sma50:
            return False, f"Close {c:.0f} <= SMA50 {sma50:.0f} (Downtrend Menengah)"
        if prev_c <= prev_sma20:
            return False, f"PrevClose {prev_c:.0f} <= PrevSMA20 {prev_sma20:.0f} (Baru loncat 1 hari)"
        return True, "OK (Uptrend)"

    if mode == "F3_STRICT":
        if c <= sma20 or sma20 <= sma50:
            return False, f"Downtrend (SMA20 {sma20:.0f} <= SMA50 {sma50:.0f})"
        if prev_c <= prev_sma20:
            return False, f"PrevClose {prev_c:.0f} <= PrevSMA20 {prev_sma20:.0f}"
        if ret20_prev <= 0.0:
            return False, f"Ret20 sebelum lonjakan negatif ({ret20_prev:+.1f}%)"
        return True, "OK (Strict Uptrend)"

    # Default: F2_GC (Golden Cross Struktur Tren Menengah)
    if c <= sma20:
        return False, f"Close {c:.0f} <= SMA20 {sma20:.0f}"
    if sma20 <= sma50:
        return False, f"Downtrend Menengah (SMA20 {sma20:.0f} <= SMA50 {sma50:.0f})"
    return True, "OK (Golden Cross SMA20>SMA50)"


def check_news_sanity(tk: str, max_days: int = 45) -> dict:
    """
    Cek berita terbaru emiten melalui Google News RSS (IPv4) untuk mendeteksi
    UMA, suspensi, delisting, polemik, atau sentimen negatif berat.
    """
    tk_u = tk.upper().strip()
    if tk_u in _NEWS_CACHE:
        return _NEWS_CACHE[tk_u]

    res = {
        "ticker": tk_u,
        "status": "CLEAN",
        "flags": [],
        "headline": "",
        "pub_date": "",
        "headlines_checked": 0,
    }
    try:
        q = urllib.parse.quote(f'"{tk_u}" saham OR emiten OR BEI OR IDX OR UMA OR suspensi')
        url = f"https://news.google.com/rss/search?q={q}&hl=id&gl=ID&ceid=ID:id"
        out = subprocess.check_output(
            ["curl", "-4", "-sL", "--max-time", "6", url],
            stderr=subprocess.DEVNULL,
        )
        root = ET.fromstring(out)
        now_utc = datetime.now(timezone.utc)
        cutoff = now_utc - timedelta(days=max_days)

        items = root.findall("./channel/item")[:8]
        res["headlines_checked"] = len(items)
        for item in items:
            title = (item.findtext("title") or "").strip()
            pub_raw = (item.findtext("pubDate") or "").strip()
            t_low = title.lower()

            # Pastikan berita benar-benar menyebut kode saham (word boundary)
            if not re.search(rf"\b{re.escape(tk_u.lower())}\b", t_low):
                continue

            pub_dt = None
            pub_str = ""
            if pub_raw:
                try:
                    pub_dt = email.utils.parsedate_to_datetime(pub_raw)
                    if pub_dt.tzinfo is None:
                        pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                    pub_str = pub_dt.strftime("%Y-%m-%d")
                except Exception:
                    pub_str = pub_raw[:16]

            # Filter umur berita (kecuali delisting/suspensi/pailit tetap diwaspadai s/d 180 hari)
            is_recent = (pub_dt is None) or (pub_dt >= cutoff)
            is_semi_recent = (pub_dt is None) or (pub_dt >= now_utc - timedelta(days=180))

            matched_sev = [kw for kw in SEVERE_NEWS_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", t_low)]
            matched_mod = [kw for kw in MODERATE_NEWS_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", t_low)]

            if matched_sev and (is_recent or (is_semi_recent and any(k in matched_sev for k in ("delisting", "pailit", "pkpu", "suspensi", "disuspensi", "gagal bayar")))):
                res["status"] = "BLOCK"
                res["flags"].extend(matched_sev)
                if not res["headline"]:
                    res["headline"] = title
                    res["pub_date"] = pub_str
            elif matched_mod and is_recent and res["status"] != "BLOCK":
                res["status"] = "WARN"
                res["flags"].extend(matched_mod)
                if not res["headline"]:
                    res["headline"] = title
                    res["pub_date"] = pub_str

        res["flags"] = sorted(set(res["flags"]))
    except Exception as e:
        res["status"] = "CLEAN"
        res["error"] = str(e)

    _NEWS_CACHE[tk_u] = res
    return res
