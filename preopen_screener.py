#!/usr/bin/env python3
"""
quant_engine/preopen_screener.py — Morning Pre-Opening Desk Screener (08:00 WIB / 09:00 WITA)
Strategi: Opening-Auction Scalping (IEP-to-Open Burst: Match 08:58 WIB -> Exit 09:02 / 09:04 WIB)

Menyaring kandidat dari 9 strategi Walk-Forward akurasi >= 65% WR Net hasil riset 3.200 strategi:
  1. PO_W3_MOM_403   (80.0% WR | PF 8.28 | Exit 09:02 | IEP +2%..+6%)
  2. PO_W3_MOM_159   (71.4% WR | PF 2.28 | Exit 09:02 | IEP +0.5%..+3%)
  3. PO_W5_EXIT_125  (68.3% WR | PF 1.54 | Exit 09:04 | IEP -6%..-2% | >Rp 2.000)
  4. PO_W3_MOM_283   (68.2% WR | PF 3.13 | Exit 09:02 | IEP +1%..+4%)
  5. PO_W5_EXIT_118  (67.9% WR | PF 1.68 | Exit 09:04 | IEP -6%..-2% | Rp 500-2.000)
  6. PO_W5_EXIT_022  (67.7% WR | PF 1.70 | Exit 09:04 | IEP -6%..-2% | Rp 500-2.000)
  7. PO_W3_MOM_153   (66.7% WR | PF 2.94 | Exit 09:02 | IEP +0.5%..+3% | 100% Non-ARA)
  8. PO_W3_MOM_156   (66.7% WR | PF 2.45 | Exit 09:02 | IEP +0.5%..+3% | Val >= Rp 30M)
  9. PO_W4_MACRO_079 (65.2% WR | PF 2.12 | Exit 09:02 | IEP -6%..-1.5% | S&P500 Merah + KSEI+)

Menghasilkan watchlist pagi lengkap dengan ZONA HARGA IEP (Rp) eksak untuk dicek jam 08:56-08:57 WIB.
"""

import argparse
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_9M_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_976.json")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import bsjp_screener as bs
import macro as macro_mod
import methods_100 as m100
import antigorengan as ag

WIB = timezone(timedelta(hours=7))
WITA = timezone(timedelta(hours=8))


PREOPEN_STRATEGIES = [
    # (id, friendly_name, wr_net40, pf, avg_net, iep_lo, iep_hi, exit_wib, mode_label, filter_fn, rank_fn)
    (
        "PO_W3_MOM_403", "Lonjakan Volume 3x & IEP Kuat", 80.0, 8.28, 2.42, 2.0, 6.0, "09:02 WIB", "Momentum",
        lambda f, sp_dn: f["ibs"] >= 60 and f["rvol"] >= 3.0 and f["tb"] >= 10.0,
        lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"],
    ),
    (
        "PO_W3_MOM_159", "Arus Dana Positif & Volume 4x", 71.4, 2.28, 0.76, 0.5, 3.0, "09:02 WIB", "Momentum",
        lambda f, sp_dn: f["ibs"] >= 60 and f["rvol"] >= 4.0 and f["cmf20"] >= 0.05 and f["tb"] >= 10.0,
        lambda f: f["rvol"] * 10 + f["cmf20"] * 100 + f["ibs"],
    ),
    (
        "PO_W5_EXIT_125", "Pantulan Panic Flush Big-Cap", 68.3, 1.54, 0.24, -6.0, -2.0, "09:04 WIB", "Snapback",
        lambda f, sp_dn: f["c"] > 2000.0 and f["atr14_pct"] >= 4.0 and f["tb"] >= 10.0,
        lambda f: f["atr14_pct"] * 10 + f["tb"] * 0.2,
    ),
    (
        "PO_W3_MOM_283", "Momentum Volume 4x & IEP Sedang", 68.2, 3.13, 1.37, 1.0, 4.0, "09:02 WIB", "Momentum",
        lambda f, sp_dn: f["ibs"] >= 60 and f["rvol"] >= 4.0 and f["tb"] >= 10.0,
        lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"],
    ),
    (
        "PO_W5_EXIT_118", "Pantulan Panic Flush Volatil (500–2.000)", 67.9, 1.68, 0.44, -6.0, -2.0, "09:04 WIB", "Snapback",
        lambda f, sp_dn: 500.0 <= f["c"] <= 2000.0 and f["atr14_pct"] >= 4.0 and f["tb"] >= 10.0,
        lambda f: f["atr14_pct"] * 10 + f["rvol"] * 5,
    ),
    (
        "PO_W5_EXIT_022", "Pantulan Diskon Pre-Opening (500–2.000)", 67.7, 1.70, 0.43, -6.0, -2.0, "09:04 WIB", "Snapback",
        lambda f, sp_dn: 500.0 <= f["c"] <= 2000.0 and f["tb"] >= 10.0,
        lambda f: f["rvol"] * 8 + f["atr14_pct"] * 5 + f["tb"] * 0.1,
    ),
    (
        "PO_W3_MOM_153", "Momentum Volume 4x Likuid (Non-ARA)", 66.7, 2.94, 0.85, 0.5, 3.0, "09:02 WIB", "Momentum",
        lambda f, sp_dn: f["fill"] and f["ibs"] >= 60 and f["rvol"] >= 4.0 and f["tb"] >= 10.0,
        lambda f: f["rvol"] * 10 + f["ibs"] + f["tb"] * 0.1,
    ),
    (
        "PO_W3_MOM_156", "Volume 4x Transaksi Besar (≥ Rp 30M)", 66.7, 2.45, 0.68, 0.5, 3.0, "09:02 WIB", "Momentum",
        lambda f, sp_dn: f["ibs"] >= 60 and f["rvol"] >= 4.0 and f["tb"] >= 30.0,
        lambda f: f["rvol"] * 10 + f["tb"] * 0.2,
    ),
    (
        "PO_W4_MACRO_079", "Pantulan Institusi KSEI (Global Merah)", 65.2, 2.12, 0.50, -6.0, -1.5, "09:02 WIB", "Snapback",
        lambda f, sp_dn: sp_dn and f["ksei_inst"] >= 0.3 and f["atr14_pct"] >= 7.5 and f["tb"] >= 10.0,
        lambda f: f["ksei_inst"] * 10 + f["atr14_pct"] * 5,
    ),
]


def is_fca_call_auction(tk: str) -> bool:
    """
    Auto-deteksi saham Papan Pemantauan Khusus ([X] / Full Call Auction BEI) secara real-time:
    Gunakan hari bursa PENUH terakhir (jika hari ini belum lewat 15:30 WIB, gunakan hari bursa sebelumnya
    agar tidak false-positive saat bursa pagi baru berjalan < 1 jam).
    Saham FCA hanya match di 5 sesi lelang (09:55, 10:55, 11:55, 14:55, 16:00 WIB -> <= 10 bar 5m aktif
    dan TIDAK ada transaksi continuous di 09:05-09:25 WIB). Wajib di-skip dari BSJP & Pre-Opening!
    """
    try:
        res = m100.fetch_yahoo(f"{tk}.JK", "5d", "5m")
        bars, _ = m100.parse_bars(res)
        if not bars:
            return False
        by_day = {}
        for b in bars:
            dt = datetime.fromtimestamp(b["t"], WIB)
            d_str = dt.strftime("%Y-%m-%d")
            t_str = dt.strftime("%H:%M")
            by_day.setdefault(d_str, []).append((t_str, float(b["v"])))
        days = sorted(by_day.keys())
        target_day = days[-1]
        # Jika hari terakhir belum melewati jam 15:00 WIB dan ada hari sebelumnya, pakai hari penuh sebelumnya
        last_t = max(t for t, _ in by_day[target_day])
        if last_t < "15:00" and len(days) >= 2:
            target_day = days[-2]
        times = [t for t, v in by_day[target_day] if v > 0]
        if not times:
            return True
        has_early_cont = any(t in times for t in ("09:05", "09:10", "09:15", "09:20", "09:25"))
        return (len(times) <= 10) or (not has_early_cont)
    except Exception:
        return False


def round_bei_tick(price: float) -> int:
    if price < 200: t = 1
    elif price < 500: t = 2
    elif price < 2000: t = 5
    elif price < 5000: t = 10
    else: t = 25
    return max(50, int(round(price / t) * t))


def extract_features_from_bars(tk: str, bars: list, ksei_map: dict):
    if len(bars) < 55:
        return None
    last, prev = bars[-1], bars[-2]
    c, pc = float(last["c"]), float(prev["c"])
    if c < 50.0 or pc <= 0:
        return None
    tb = c * float(last["v"]) / 1e9
    if tb < 10.0:
        return None
    o, h, l = float(last["o"]), float(last["h"]), float(last["l"])
    chg = (c - pc) / pc * 100.0
    ibs = (c - l) / max(1e-6, h - l) * 100.0
    avg_v20 = sum(float(b["v"]) for b in bars[-21:-1]) / 20.0
    rvol = float(last["v"]) / max(1.0, avg_v20)

    closes = [float(b["c"]) for b in bars]
    sma20 = sum(closes[-20:]) / 20.0
    prev_sma20 = sum(closes[-21:-1]) / 20.0
    sma50 = sum(closes[-50:]) / 50.0
    ret20_prev = (pc - closes[-22]) / max(1e-6, closes[-22]) * 100.0 if len(closes) >= 22 else 0.0

    mfv_s, v_s = 0.0, 0.0
    for b in bars[-20:]:
        bh, bl, bc, bv = float(b["h"]), float(b["l"]), float(b["c"]), float(b["v"])
        mfm = ((bc - bl) - (bh - bc)) / max(1e-6, bh - bl)
        mfv_s += mfm * bv
        v_s += bv
    cmf20 = mfv_s / max(1.0, v_s)

    tr_sum = 0.0
    for i in range(len(bars) - 14, len(bars)):
        bh, bl, bpc = float(bars[i]["h"]), float(bars[i]["l"]), float(bars[i - 1]["c"])
        tr_sum += max(bh - bl, abs(bh - bpc), abs(bl - bpc))
    atr14_pct = (tr_sum / 14.0) / c * 100.0

    bar_date = last.get("date") or datetime.fromtimestamp(last["t"], WITA).strftime("%Y-%m-%d")
    k_inst = ksei_map.get(tk, {}).get("d_inst", 0.0)
    return tk, {
        "c": c, "prev_c": pc, "chg": chg, "ibs": ibs, "rvol": rvol, "tb": tb, "cmf20": cmf20,
        "sma20": sma20, "prev_sma20": prev_sma20, "sma50": sma50, "ret20_prev": ret20_prev,
        "atr14_pct": atr14_pct, "fill": bs.is_fillable_non_ara(c, chg),
        "ksei_inst": k_inst, "bar_date": bar_date,
    }


def load_candidates(ksei_map: dict, use_cache: bool = False, max_stocks: int = 200) -> list:
    if use_cache and os.path.exists(CACHE_9M_PATH):
        raw = json.load(open(CACHE_9M_PATH, encoding="utf-8"))
        cands = []
        for tk, info in raw.get("stocks", {}).items():
            r = extract_features_from_bars(tk, info.get("bars", []), ksei_map)
            if r:
                cands.append(r)
        return cands

    tickers = bs.get_liquid_universe(max_stocks)
    cands = []

    def _fetch(tk):
        time.sleep(0.08)
        res = m100.fetch_yahoo(f"{tk}.JK", "6mo", "1d")
        bars, _ = m100.parse_bars(res)
        return extract_features_from_bars(tk, bars, ksei_map)

    with ThreadPoolExecutor(max_workers=6) as ex:
        for fut in as_completed([ex.submit(_fetch, tk) for tk in tickers]):
            r = fut.result()
            if r:
                cands.append(r)
    return cands


def build_preopen_email_html(
    trade_date: str,
    prev_bar_date: str,
    sp_ret: float,
    ihsg_now: float,
    ihsg_vs_ma: float,
    picks_out: dict,
    consensus: list,
    is_primary: bool = True,
) -> str:
    font_display = "'Space Grotesk','Helvetica Neue',Arial,sans-serif"
    font_body = "'IBM Plex Sans','Helvetica Neue',Arial,sans-serif"
    font_mono = "'IBM Plex Mono',ui-monospace,Menlo,Consolas,monospace"

    sp_col = "#0D6E4C" if sp_ret >= 0 else "#A61C1C"
    ihsg_col = "#0D6E4C" if ihsg_vs_ma >= 0 else "#A61C1C"

    # 01 Consensus Watchlist
    consensus_section = ""
    if consensus:
        c_rows = []
        for idx_c, c_item in enumerate(consensus, 1):
            mode_col = "#0D6E4C" if c_item["mode"] == "Momentum" else "#9A5B13"
            ksei_note = f" &middot; Inst +{c_item['ksei_inst']:.1f}%" if c_item["ksei_inst"] >= 0.3 else ""
            c_rows.append(
                "<tr>"
                f"<td style='padding:12px 0;border-bottom:1px solid #E5E5E5;vertical-align:baseline;width:28px;font-family:{font_mono};font-size:12px;color:#8A8A8A;'>0{idx_c}</td>"
                f"<td style='padding:12px 8px 12px 0;border-bottom:1px solid #E5E5E5;vertical-align:baseline;'>"
                f"<span style='font-family:{font_display};font-size:16px;font-weight:700;color:#0A0A0A;letter-spacing:-0.01em;'>{c_item['ticker']}</span>"
                f"<span style='font-family:{font_mono};font-size:11px;color:{mode_col};margin-left:8px;'>{c_item['mode']}</span>"
                f"<div style='font-size:12px;color:#666666;margin-top:2px;'>{c_item['count']} strategi &middot; Close {c_item['close']:,.0f} ({c_item['chg']:+.1f}%) &middot; Vol {c_item['rvol']:.1f}x{ksei_note}</div></td>"
                f"<td style='padding:12px 8px;border-bottom:1px solid #E5E5E5;text-align:right;vertical-align:baseline;font-family:{font_mono};'>"
                f"<div style='font-size:13px;font-weight:600;color:#0A0A0A;'>IEP {c_item['iep_rp_lo']:,}&ndash;{c_item['iep_rp_hi']:,}</div>"
                f"<div style='font-size:11px;color:#737373;margin-top:2px;'>({c_item['iep_lo']:+.1f}% s/d {c_item['iep_hi']:+.1f}%)</div></td>"
                f"<td style='padding:12px 0;border-bottom:1px solid #E5E5E5;text-align:right;vertical-align:baseline;font-family:{font_mono};font-size:11px;font-weight:600;color:#0A0A0A;white-space:nowrap;'>Exit {c_item['exit_wib'][:5]}</td>"
                "</tr>"
            )
        consensus_section = f"""
        <div style="padding:28px 0 0 0;">
          <table style="width:100%;border-collapse:collapse;border-bottom:2px solid #0A0A0A;">
            <tr>
              <td style="padding-bottom:8px;font-family:{font_mono};font-size:11px;font-weight:600;letter-spacing:0.1em;color:#0A0A0A;text-transform:uppercase;">01 &mdash; Watchlist Prioritas (08:56 WIB)</td>
              <td style="padding-bottom:8px;text-align:right;font-size:11px;color:#737373;">Masuk hanya jika IEP di zona harga</td>
            </tr>
          </table>
          <table style="width:100%;border-collapse:collapse;">
            <tbody>{"".join(c_rows)}</tbody>
          </table>
        </div>
        """

    # 02 Per-Strategy Breakdown
    active_blocks = []
    cash_names = []
    for sid, friendly, wr, pf, avg_n, lo, hi, ex_wib, mode_lbl, _, _ in PREOPEN_STRATEGIES:
        pks = picks_out.get(sid, [])[:3]
        if not pks:
            cash_names.append(f"{friendly} ({wr:.1f}%)")
            continue
        rows = []
        for idx_p, p in enumerate(pks, 1):
            liq_txt = "<span style='color:#0D6E4C;'>Non-ARA</span>" if p["fill"] else "<span style='color:#9A5B13;'>ARA</span>"
            rows.append(
                "<tr>"
                f"<td style='padding:8px 0;border-bottom:1px solid #F0F0F0;width:24px;font-family:{font_mono};font-size:11px;color:#8A8A8A;'>{idx_p}.</td>"
                f"<td style='padding:8px 8px 8px 0;border-bottom:1px solid #F0F0F0;'>"
                f"<span style='font-family:{font_display};font-size:14px;font-weight:700;color:#0A0A0A;'>{p['ticker']}</span>"
                f"<span style='font-size:12px;color:#737373;margin-left:8px;'>Close {p['close']:,.0f} &middot; Vol {p['rvol']:.1f}x &middot; {liq_txt}</span></td>"
                f"<td style='padding:8px 8px;border-bottom:1px solid #F0F0F0;text-align:right;font-family:{font_mono};font-size:12px;color:#0A0A0A;white-space:nowrap;'>IEP {p['iep_rp_lo']:,}&ndash;{p['iep_rp_hi']:,}</td>"
                f"<td style='padding:8px 0;border-bottom:1px solid #F0F0F0;text-align:right;font-family:{font_mono};font-size:11px;color:#525252;white-space:nowrap;'>{ex_wib[:5]}</td>"
                "</tr>"
            )
        active_blocks.append(f"""
        <div style="padding-top:16px;">
          <table style="width:100%;border-collapse:collapse;border-bottom:1px solid #0A0A0A;">
            <tr>
              <td style="padding-bottom:5px;font-size:13px;font-weight:600;color:#0A0A0A;">{friendly}</td>
              <td style="padding-bottom:5px;text-align:right;font-family:{font_mono};font-size:11px;color:#666666;">WR {wr:.1f}% &middot; IEP {lo:+.1f}%..{hi:+.1f}% &middot; {ex_wib[:5]}</td>
            </tr>
          </table>
          <table style="width:100%;border-collapse:collapse;">
            <tbody>{"".join(rows)}</tbody>
          </table>
        </div>
        """)

    cash_line = ""
    if cash_names:
        cash_line = (
            f"<div style='margin-top:16px;padding-top:12px;border-top:1px solid #E5E5E5;font-size:12px;color:#737373;line-height:1.6;'>"
            f"<span style='font-family:{font_mono};font-size:10px;text-transform:uppercase;letter-spacing:0.08em;color:#525252;'>Status Kas (0 kandidat):</span> "
            f"{' &middot; '.join(cash_names)}"
            f"</div>"
        )

    picks_section = f"""
    <div style="padding:32px 0 0 0;">
      <table style="width:100%;border-collapse:collapse;border-bottom:2px solid #0A0A0A;">
        <tr>
          <td style="padding-bottom:8px;font-family:{font_mono};font-size:11px;font-weight:600;letter-spacing:0.1em;color:#0A0A0A;text-transform:uppercase;">02 &mdash; Rincian 9 Strategi (&ge; 65% WR)</td>
          <td style="padding-bottom:8px;text-align:right;font-size:11px;color:#737373;">Maks. 3 emiten / strategi</td>
        </tr>
      </table>
      {"".join(active_blocks)}
      {cash_line}
    </div>
    """

    status_txt, status_col = ("SIAP PANTAU PRE-OPENING", "#0D6E4C") if is_primary else ("KONSERVATIF / ARSIP", "#666666")
    footer_note = "Dikirim setiap pagi pukul 08:00 WIB (09:00 WITA) sebelum sesi Pre-Opening BEI 08:45 WIB. Bukan nasihat keuangan; disiplin batas risiko."

    return f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600&family=Space+Grotesk:wght@600;700&display=swap');
    </style>
    <div style="font-family:{font_body};background:#FFFFFF;color:#0A0A0A;padding:32px 20px;-webkit-font-smoothing:antialiased;">
      <div style="max-width:600px;margin:0 auto;border-top:3px solid #0A0A0A;padding-top:20px;">

        <!-- Swiss Typographic Masthead -->
        <table style="width:100%;border-collapse:collapse;">
          <tr>
            <td style="vertical-align:top;">
              <div style="font-family:{font_mono};font-size:10px;letter-spacing:0.14em;color:#737373;text-transform:uppercase;">IDX Pre-Opening Desk Brief</div>
              <div style="font-family:{font_display};font-size:28px;font-weight:700;color:#0A0A0A;letter-spacing:-0.03em;line-height:1.15;margin-top:6px;">Watchlist Lelang Pembukaan</div>
            </td>
            <td style="text-align:right;vertical-align:top;white-space:nowrap;">
              <div style="font-family:{font_mono};font-size:11px;font-weight:600;letter-spacing:0.08em;color:{status_col};">{status_txt}</div>
              <div style="font-family:{font_mono};font-size:11px;color:#8A8A8A;margin-top:4px;">{trade_date} &middot; 08:00 WIB</div>
            </td>
          </tr>
        </table>

        <!-- Flat Horizontal Metric Rule -->
        <table style="width:100%;border-collapse:collapse;margin-top:22px;border-top:1px solid #0A0A0A;border-bottom:1px solid #E5E5E5;">
          <tr>
            <td style="padding:12px 0;width:34%;">
              <div style="font-family:{font_mono};font-size:10px;color:#737373;text-transform:uppercase;letter-spacing:0.08em;">IHSG ({prev_bar_date})</div>
              <div style="font-family:{font_mono};font-size:15px;font-weight:600;color:#0A0A0A;margin-top:3px;">{ihsg_now:,.1f} <span style="font-size:11px;color:{ihsg_col};">{ihsg_vs_ma:+.1f}%</span></div>
            </td>
            <td style="padding:12px 0;width:33%;">
              <div style="font-family:{font_mono};font-size:10px;color:#737373;text-transform:uppercase;letter-spacing:0.08em;">S&amp;P 500 Semalam</div>
              <div style="font-family:{font_mono};font-size:15px;font-weight:600;color:{sp_col};margin-top:3px;">{sp_ret:+.2f}%</div>
            </td>
            <td style="padding:12px 0;width:33%;text-align:right;">
              <div style="font-family:{font_mono};font-size:10px;color:#737373;text-transform:uppercase;letter-spacing:0.08em;">Jendela Eksekusi</div>
              <div style="font-family:{font_mono};font-size:15px;font-weight:600;color:#0A0A0A;margin-top:3px;">08:58 &rarr; 09:02</div>
            </td>
          </tr>
        </table>

        {consensus_section}
        {picks_section}

        <!-- Plain Editorial Execution Playbook -->
        <div style="margin-top:32px;padding-top:16px;border-top:2px solid #0A0A0A;font-size:12px;color:#404040;line-height:1.65;">
          <strong style="color:#0A0A0A;">Alur Eksekusi Pagi:</strong><br>
          1. <strong>08:56&ndash;08:57 WIB:</strong> Cek harga IEP aktual di orderbook. Hanya masuk jika IEP berada tepat di <strong>Zona Harga IEP</strong> di atas dan Bid tidak dicabut mendadak.<br>
          2. <strong>08:57:45 WIB:</strong> Pasang order beli 1&ndash;3 fraksi di atas IEP agar pasti <em>match</em> pukul <strong>08:58 WIB</strong>.<br>
          3. <strong>09:00&ndash;09:02 WIB (Momentum) / 09:04 WIB (Snapback):</strong> Realisasi cepat sesuai jadwal exit; jangan ditahan sampai penutupan sesi.
        </div>
        <div style="margin-top:14px;font-size:11px;color:#8A8A8A;line-height:1.5;">
          {footer_note}
        </div>

      </div>
    </div>
    """


def run_preopen_screener(use_cache: bool = False, send_email: bool = True):
    now_wib = datetime.now(WIB)
    trade_date = now_wib.strftime("%Y-%m-%d")

    # Macro overnight check
    m_snap = macro_mod.collect_macro_sentiment()
    sp_ret = float(m_snap.get("raw", {}).get("SP500", {}).get("chg_1d", 0.0) or 0.0)
    sp_dn = sp_ret < -0.2

    ihsg_res = m100.fetch_yahoo("^JKSE", "2mo", "1d")
    ihsg_bars, _ = m100.parse_bars(ihsg_res)
    ih_closes = [float(b["c"]) for b in ihsg_bars[-20:]] if ihsg_bars else [5476.0]
    ihsg_now = ih_closes[-1]
    ihsg_sma20 = sum(ih_closes) / max(1, len(ih_closes))
    ihsg_vs_ma = (ihsg_now - ihsg_sma20) / max(1e-6, ihsg_sma20) * 100.0

    _, ksei_map = bs.load_ksei_inst_delta()
    cands = load_candidates(ksei_map, use_cache=use_cache, max_stocks=200)
    prev_bar_date = Counter(f["bar_date"] for _, f in cands).most_common(1)[0][0] if cands else trade_date

    picks_out = {}
    agg = {}
    fca_cache = {}
    fca_blocked = []
    news_cache = {}
    news_blocked = []
    trend_blocked = set()

    def _is_fca(tk: str) -> bool:
        if tk not in fca_cache:
            fca_cache[tk] = is_fca_call_auction(tk)
            if fca_cache[tk]:
                fca_blocked.append(tk)
        return fca_cache[tk]

    def _is_bad_news(tk: str) -> bool:
        if tk not in news_cache:
            news_cache[tk] = ag.check_news_sanity(tk)
            if news_cache[tk]["status"] == "BLOCK":
                news_blocked.append((tk, news_cache[tk]["flags"]))
        return news_cache[tk]["status"] == "BLOCK"

    for sid, friendly, wr, pf, avg_n, lo, hi, ex_wib, mode_lbl, ffn, rfn in PREOPEN_STRATEGIES:
        raw_hits = [x for x in cands if ffn(x[1], sp_dn)]
        # Lapis 1 Anti-Gorengan: Momentum wajib Close>SMA20 & SMA20>SMA50; Snapback wajib SMA20>SMA50
        hits = []
        for tk, f in raw_hits:
            if mode_lbl == "Momentum":
                ok_tr, _ = ag.is_healthy_trend(f, mode="F2_GC")
            else:
                ok_tr = float(f.get("sma20", 0.0)) > float(f.get("sma50", 0.0))
            if not ok_tr:
                trend_blocked.add(tk)
                continue
            hits.append((tk, f))
        hits.sort(key=lambda x: rfn(x[1]), reverse=True)
        # Filter out [X] FCA Call Auction & Bad News/UMA stocks on top candidates
        clean_hits = []
        for tk, f in hits[:12]:
            if _is_fca(tk) or _is_bad_news(tk):
                continue
            clean_hits.append((tk, f))
            if len(clean_hits) >= 3:
                break
        top = []
        for rank, (tk, f) in enumerate(clean_hits[:3], 1):
            rp_lo = round_bei_tick(f["c"] * (1.0 + lo / 100.0))
            rp_hi = round_bei_tick(f["c"] * (1.0 + hi / 100.0))
            item = {
                "rank": rank, "ticker": tk, "close": round(f["c"], 2), "chg": round(f["chg"], 2),
                "rvol": round(f["rvol"], 2), "tb": round(f["tb"], 1), "ibs": round(f["ibs"], 1),
                "atr14": round(f["atr14_pct"], 1), "fill": f["fill"], "ksei_inst": f["ksei_inst"],
                "iep_lo": lo, "iep_hi": hi, "iep_rp_lo": rp_lo, "iep_rp_hi": rp_hi,
                "exit_wib": ex_wib, "mode": mode_lbl,
            }
            top.append(item)
            # Aggregate for consensus
            rec = agg.setdefault(tk, {
                "ticker": tk, "close": item["close"], "chg": item["chg"], "rvol": item["rvol"],
                "tb": item["tb"], "fill": item["fill"], "ksei_inst": item["ksei_inst"],
                "iep_lo": lo, "iep_hi": hi, "iep_rp_lo": rp_lo, "iep_rp_hi": rp_hi,
                "exit_wib": ex_wib, "mode": mode_lbl, "count": 0, "score": 0.0, "strategies": [],
            })
            rec["count"] += 1
            rec["score"] += (wr / 100.0) * (1.2 if rank == 1 else (1.0 if rank == 2 else 0.8)) + (0.2 if item["fill"] else 0.0)
            rec["strategies"].append(friendly)
        picks_out[sid] = top

    consensus = sorted(agg.values(), key=lambda x: (x["count"], x["score"]), reverse=True)[:5]
    active_count = sum(1 for v in picks_out.values() if v)
    is_primary = active_count >= 2

    html_body = build_preopen_email_html(
        trade_date, prev_bar_date, sp_ret, ihsg_now, ihsg_vs_ma,
        picks_out, consensus, is_primary=is_primary,
    )
    preview_path = os.path.join(REPORTS_DIR, "preopen_email_preview.html")
    full_doc = (
        "<!DOCTYPE html><html lang='id'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>IDX Pre-Opening Desk Brief</title>"
        "<link rel='preconnect' href='https://fonts.googleapis.com'>"
        "<link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
        "<link href='https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600&family=Space+Grotesk:wght@600;700&display=swap' rel='stylesheet'>"
        "</head><body style='margin:0;padding:0;background:#FFFFFF;'>"
        f"{html_body}</body></html>"
    )
    with open(preview_path, "w", encoding="utf-8") as f:
        f.write(full_doc)

    # Save MD report & DB record
    md_lines = [
        f"# IDX Pre-Opening Desk Brief — Watchlist {trade_date} (Data Penutupan {prev_bar_date})",
        "",
        f"- **IHSG:** `{ihsg_now:,.1f}` ({ihsg_vs_ma:+.1f}% vs MA20) | **S&P 500 Semalam:** `{sp_ret:+.2f}%` | **Emiten Likuid Dianalisis (`>= Rp 10M`):** `{len(cands)}`",
        "",
        "## 1. Watchlist Prioritas Konsensus (Cek IEP jam 08:56–08:57 WIB)",
        "",
        "| # | Emiten | Mode | Close | Vol | Zona IEP Wajib (Rp) | Exit | Didukung |",
        "|---:|---|---|---:|---:|---|---|---:|",
    ]
    for i, c in enumerate(consensus, 1):
        md_lines.append(
            f"| {i} | **`{c['ticker']}`** | {c['mode']} | Rp {c['close']:,.0f} ({c['chg']:+.1f}%) | {c['rvol']:.1f}x | "
            f"**Rp {c['iep_rp_lo']:,} – {c['iep_rp_hi']:,}** ({c['iep_lo']:+.1f}%..{c['iep_hi']:+.1f}%) | `{c['exit_wib']}` | {c['count']} strategi |"
        )
    md_lines += ["", "## 2. Rincian 9 Strategi (>= 65% WR)", ""]
    for sid, friendly, wr, pf, avg_n, lo, hi, ex_wib, mode_lbl, _, _ in PREOPEN_STRATEGIES:
        pks = picks_out[sid]
        pstr = ", ".join(f"**{p['ticker']}** (Close {p['close']:.0f}, IEP Rp {p['iep_rp_lo']:,}–{p['iep_rp_hi']:,})" for p in pks) if pks else "*KAS (0 lolos)*"
        md_lines.append(f"- **{friendly}** (`{sid}` • WR `{wr:.1f}%` • Exit `{ex_wib}`): {pstr}")

    md_path = os.path.join(REPORTS_DIR, f"preopen_watchlist_{prev_bar_date}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))

    con = db.get_conn()
    con.execute("""
        CREATE TABLE IF NOT EXISTS preopen_scans (
            scan_date TEXT PRIMARY KEY,
            prev_bar_date TEXT,
            sp_ret REAL,
            ihsg_now REAL,
            consensus_json TEXT,
            picks_json TEXT,
            md_path TEXT
        )
    """)
    con.execute(
        "INSERT OR REPLACE INTO preopen_scans VALUES (?,?,?,?,?,?,?)",
        (trade_date, prev_bar_date, sp_ret, ihsg_now, json.dumps(consensus), json.dumps(picks_out), md_path),
    )
    con.commit()
    con.close()

    email_status = "SKIP (preview only)"
    if send_email:
        subj = f"IDX Pre-Opening Brief — {trade_date} | Watchlist Lelang Pembukaan (08:58)"
        txt = f"IDX Pre-Opening Desk Brief ({trade_date} • 08:00 WIB)\nData penutupan: {prev_bar_date} | IHSG {ihsg_now:,.1f} | S&P500 {sp_ret:+.2f}%"
        email_status = bs.send_alert_email(subj, html_body, txt, route="PRIMARY" if is_primary else "ARCHIVE")

    print(f"=== IDX PRE-OPENING SCREENER | Data {prev_bar_date} -> Trade {trade_date} ===")
    print(f"IHSG={ihsg_now:,.1f} ({ihsg_vs_ma:+.1f}%) | S&P500={sp_ret:+.2f}% | Cands={len(cands)} | FCA[X] Blocked={sorted(set(fca_blocked))} | Email={email_status}")
    print("--- TOP CONSENSUS WATCHLIST ---")
    for i, c in enumerate(consensus, 1):
        print(f"  #{i} {c['ticker']:5s} [{c['mode']:8s}] Close={c['close']:,.0f} ({c['chg']:+.1f}%) Vol={c['rvol']:.1f}x | IEP Rp {c['iep_rp_lo']:,}-{c['iep_rp_hi']:,} ({c['iep_lo']:+.1f}%..{c['iep_hi']:+.1f}%) | Exit {c['exit_wib']} | {c['count']} strat | Fill={c['fill']}")
    print("--- PER STRATEGY ---")
    for sid, friendly, wr, *_ in PREOPEN_STRATEGIES:
        pks = picks_out[sid]
        print(f"  {sid:16s} ({wr:4.1f}%): {[p['ticker'] for p in pks] if pks else 'KAS'}")
    print(f"Preview: {preview_path} | MD: {md_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--use-cache", action="store_true", help="Gunakan cache 976 saham (terbaru 2026-12-02)")
    ap.add_argument("--no-email", action="store_true")
    args = ap.parse_args()
    run_preopen_screener(use_cache=args.use_cache, send_email=not args.no_email)
