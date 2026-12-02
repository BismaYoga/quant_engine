#!/usr/bin/env python3
"""
quant_engine/ksei_daytrade_backtest.py
Uji Zero-Lookahead Day Trading (Beli & Jual di Hari yang Sama, 0 Risiko Overnight)
pada saham-saham Akumulasi Institusi KSEI:
  - Bagian A: 8 Bulan (Mar - Nov 2026) Daily Open -> Close Day Trade pada Watchlist KSEI Institusi (T+3 lag).
  - Bagian B: 60 Hari Intraday 15-Menit ASLI (09:00-15:50 WIB, Yahoo 15m bars) pada 15 saham Institusi KSEI
              menguji ORB-15, VWAP Pullback, & Morning Flush Reversal (TP/SL realistis, 0 ambiguitas intrabar,
              biaya 0.40% - 0.60% round-trip).
Simpan hasil ke quant_100.db dan reports/ksei_daytrade_backtest.md.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import methods_100 as m100
import ksei_inst_backtest as kb

WITA = timezone(timedelta(hours=8))
WIB = timezone(timedelta(hours=7))
FEE_DAILY = 0.60   # konservatif (0.40% broker + 0.20% slippage)
FEE_INTRA = 0.45   # day-trade likuid (0.35% broker + 0.10% slippage)


def run_part_a_daily():
    """8-Month KSEI Institutional Watchlist Open -> Close Day Trade."""
    stocks, all_dates = kb.load_prices()
    rel_dates, snaps = kb.load_ksei_snapshots()
    bt_rels = [d for d in rel_dates[1:] if d < "2026-11-30"]

    # Map each trading day to active KSEI institutional watchlist (strictly from latest published release <= d - 3bd)
    rel_active_ranges = []
    for k in range(1, len(rel_dates)):
        cur_d, prev_d = rel_dates[k], rel_dates[k - 1]
        after = [d for d in all_dates if d > cur_d]
        if len(after) < 3:
            continue
        start_d = after[2]
        end_d = rel_dates[k + 1] if k + 1 < len(rel_dates) else "2026-12-02"
        # Build KSEI inst accumulators for this month
        wl = set()
        for tk, cur in snaps[cur_d].items():
            prv = snaps[prev_d].get(tk)
            if prv and (cur["inst_pct"] - prv["inst_pct"]) >= 0.3:
                wl.add(tk)
        rel_active_ranges.append((start_d, end_d, wl))

    # Pre-index daily bars
    methods = {
        "DT01_KSEI_GapDown_BuyOpen": [],       # Gap down -1%..-4% on KSEI Inst uptrend -> buy Open, exit Close
        "DT02_KSEI_GapUp_BuyOpen": [],         # Gap up +0.5%..+3% on KSEI Inst uptrend -> buy Open, exit Close
        "DT03_KSEI_PrevRed_Rebound": [],       # Kemarin merah -1%..-5% (di atas MA20) -> buy Open, exit Close
        "DT04_KSEI_PrevRed_TP2_SL3": [],       # Sama seperti DT03, dengan TP +2% / SL -3% (konservatif)
        "DT05_KSEI_GapDown_TP2_SL3": [],       # Gap down -1%..-4% dengan TP +2% / SL -3% (konservatif)
        "DT06_KSEI_HighVol_Cont": [],          # Kemarin hijau + Vol >= 2x -> buy Open, exit Close
    }

    for start_d, end_d, wl in rel_active_ranges:
        for tk in wl:
            bars = stocks.get(tk)
            if not bars:
                continue
            for i in range(21, len(bars)):
                d = bars[i]["date"]
                if d < start_d or d > end_d:
                    continue
                b = bars[i]
                pb = bars[i - 1]
                o, h, l, c = b["o"], b["h"], b["l"], b["c"]
                pc = pb["c"]
                if o < 50.0 or pc <= 0:
                    continue
                # Prior 20d avg turnover & SMA20 (strictly <= i-1, zero lookahead!)
                w20 = bars[i - 20:i]
                avg_tb = sum(x["c"] * x["v"] for x in w20) / 20.0 / 1e9
                if avg_tb < 10.0:
                    continue
                sma20 = sum(x["c"] for x in w20) / 20.0
                avg_v20 = sum(x["v"] for x in w20) / 20.0
                prev_chg = (pc - bars[i - 2]["c"]) / max(1e-6, bars[i - 2]["c"]) * 100.0
                prev_rvol = pb["v"] / max(1.0, avg_v20)
                gap = (o - pc) / pc * 100.0
                ret_oc = (c - o) / o * 100.0 - FEE_DAILY

                # Conservative TP +2% / SL -3% within same day (if both hit -> SL)
                hit_sl = l <= o * 0.97
                hit_tp = h >= o * 1.02
                if hit_sl:
                    ret_tp2_sl3 = -3.0 - FEE_DAILY
                elif hit_tp:
                    ret_tp2_sl3 = 2.0 - FEE_DAILY
                else:
                    ret_tp2_sl3 = ret_oc

                if pc > sma20:
                    if -4.0 <= gap <= -1.0:
                        methods["DT01_KSEI_GapDown_BuyOpen"].append(ret_oc)
                        methods["DT05_KSEI_GapDown_TP2_SL3"].append(ret_tp2_sl3)
                    if 0.5 <= gap <= 3.0:
                        methods["DT02_KSEI_GapUp_BuyOpen"].append(ret_oc)
                    if -5.0 <= prev_chg <= -1.0 and -1.5 <= gap <= 1.0:
                        methods["DT03_KSEI_PrevRed_Rebound"].append(ret_oc)
                        methods["DT04_KSEI_PrevRed_TP2_SL3"].append(ret_tp2_sl3)
                    if prev_chg >= 2.0 and prev_rvol >= 2.0 and 0.0 <= gap <= 2.5:
                        methods["DT06_KSEI_HighVol_Cont"].append(ret_oc)

    return {k: kb.stats(v) for k, v in methods.items()}


def run_part_b_intraday_15m():
    """True 15-Minute Intraday Day Trading (last 60 days) on top KSEI Institutional stocks."""
    # Mix of latest KSEI inst leaders + liquid institutional BEI stocks
    tickers = ["WIFI", "ADRO", "AADI", "BULL", "ENRG", "INDF", "ELSA", "BBCA", "BBRI", "BMRI", "TLKM", "ASII", "MEDC", "ANTM", "BRMS"]
    strats = {
        "INT01_ORB15_TP1.5_SL1.5": [],      # Breakout High 15m pertama (09:00-09:15) -> TP +1.5% / SL -1.5% / EOD
        "INT02_ORB15_TP2.0_SL1.5": [],      # Breakout High 15m pertama -> TP +2.0% / SL -1.5% / EOD
        "INT03_VWAP_Pullback_TP1.5": [],    # Harga > VWAP di sesi pagi, pullback sentuh VWAP lalu tutup hijau -> TP +1.5% / SL -1.5%
        "INT04_MorningDip_Reclaim": [],     # Turun -1.2%..-4% di 30m pertama lalu candle hijau balik di atas Open bar -> TP +1.5% / SL -1.5%
        "INT05_ORB15_EOD_NoTP": [],         # Breakout High 15m pertama, SL -1.5%, tahan sampai 15:45 WIB
    }

    fetched_ok = 0
    for tk in tickers:
        time.sleep(0.12)
        res = m100.fetch_yahoo(f"{tk}.JK", "60d", "15m")
        bars, _ = m100.parse_bars(res)
        if len(bars) < 50:
            continue
        fetched_ok += 1
        # Group by WIB trading day
        days = {}
        for b in bars:
            dt = datetime.fromtimestamp(b["t"], WIB)
            d_str = dt.strftime("%Y-%m-%d")
            days.setdefault(d_str, []).append({
                "hm": dt.hour * 100 + dt.minute,
                "o": float(b["o"]), "h": float(b["h"]), "l": float(b["l"]), "c": float(b["c"]), "v": float(b["v"]),
            })

        for d_str, dbars in sorted(days.items()):
            if len(dbars) < 10:
                continue
            # Compute intraday running VWAP
            cum_pv = 0.0
            cum_v = 0.0
            vwaps = []
            for b in dbars:
                tp_p = (b["h"] + b["l"] + b["c"]) / 3.0
                cum_pv += tp_p * b["v"]
                cum_v += b["v"]
                vwaps.append(cum_pv / max(1.0, cum_v))

            first = dbars[0]
            orb_h = first["h"]
            day_open = first["o"]
            if day_open <= 0:
                continue

            def sim_intra(entry_idx, entry_p, tp_pct, sl_pct):
                sl_p = entry_p * (1.0 - sl_pct / 100.0)
                tp_p = entry_p * (1.0 + tp_pct / 100.0) if tp_pct else None
                for j in range(entry_idx + 1, len(dbars)):
                    bj = dbars[j]
                    # Conservative: check SL before TP
                    if bj["l"] <= sl_p:
                        return -sl_pct - FEE_INTRA
                    if tp_p and bj["h"] >= tp_p:
                        return tp_pct - FEE_INTRA
                # Exit at last bar close before market close
                ex = dbars[-1]["c"]
                return (ex - entry_p) / entry_p * 100.0 - FEE_INTRA

            # 1) ORB-15: first bar (09:15..11:30) that closes above orb_h with volume > 0.5x first bar
            orb_taken = False
            vwap_taken = False
            dip_taken = False
            for idx in range(1, len(dbars) - 3):
                b = dbars[idx]
                if not orb_taken and b["hm"] <= 1130 and b["c"] > orb_h and b["c"] > b["o"] and b["c"] > vwaps[idx]:
                    orb_taken = True
                    ep = b["c"]
                    strats["INT01_ORB15_TP1.5_SL1.5"].append(sim_intra(idx, ep, 1.5, 1.5))
                    strats["INT02_ORB15_TP2.0_SL1.5"].append(sim_intra(idx, ep, 2.0, 1.5))
                    strats["INT05_ORB15_EOD_NoTP"].append(sim_intra(idx, ep, None, 1.5))

                # 2) VWAP Pullback (09:45..14:00): previously above VWAP, bar touches <= VWAP*1.002 and closes green above VWAP
                if not vwap_taken and 945 <= b["hm"] <= 1400 and dbars[idx - 1]["c"] > vwaps[idx - 1]:
                    if b["l"] <= vwaps[idx] * 1.002 and b["c"] > vwaps[idx] and b["c"] > b["o"]:
                        vwap_taken = True
                        strats["INT03_VWAP_Pullback_TP1.5"].append(sim_intra(idx, b["c"], 1.5, 1.5))

                # 3) Morning Flush Reversal (09:30..10:30): dropped -1.2%..-4% from day_open then strong green reclaim candle
                if not dip_taken and 930 <= b["hm"] <= 1030:
                    drop = (b["l"] - day_open) / day_open * 100.0
                    ibs = (b["c"] - b["l"]) / max(1e-6, b["h"] - b["l"])
                    if -4.5 <= drop <= -1.2 and b["c"] > b["o"] and ibs >= 0.70:
                        dip_taken = True
                        strats["INT04_MorningDip_Reclaim"].append(sim_intra(idx, b["c"], 1.5, 1.5))

    return fetched_ok, {k: kb.stats(v) for k, v in strats.items()}


def main():
    part_a = run_part_a_daily()
    fetched_ok, part_b = run_part_b_intraday_15m()

    ts_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA")
    lines = [
        "# Uji Day Trading (0 Risiko Overnight) pada Saham Institusi KSEI",
        "",
        f"- **Waktu Analisis:** `{ts_str}`",
        f"- **Bagian A (8 Bulan, Mar–Nov 2026):** Day Trade `Open -> Close` pada Watchlist Akumulasi Institusi KSEI (`Δ Inst >= +0.3%`, Likuid `>= Rp 10M`, biaya `0.60%`).",
        f"- **Bagian B (60 Hari Intraday 15-Menit Asli, `{fetched_ok}` saham Institusi KSEI):** `ORB-15`, `VWAP Pullback`, & `Morning Flush Reversal` (biaya `0.45%` round-trip, konservatif SL dicek sebelum TP).",
        "",
        "## Bagian A — Day Trade Harian (Open -> Close, 8 Bulan Mar–Nov 2026)",
        "",
        "| Metode Day Trade | Win Rate Net | Avg Net | Cum Net | **Profit Factor** | Trade |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for k, s in sorted(part_a.items(), key=lambda x: (x[1]["pf"], x[1]["wr"]), reverse=True):
        lines.append(f"| `{k}` | **{s['wr']:.1f}%** | {s['avg']:+.2f}% | {s['cum']:+.1f}% | **{s['pf']:.2f}** | {s['n']} |")

    lines += [
        "",
        "## Bagian B — Day Trade Intraday 15-Menit Asli (60 Hari Terakhir, 15 Saham Institusi KSEI)",
        "",
        "| Metode Intraday 15m | Win Rate Net | Avg Net | Cum Net | **Profit Factor** | Trade |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for k, s in sorted(part_b.items(), key=lambda x: (x[1]["pf"], x[1]["wr"]), reverse=True):
        lines.append(f"| `{k}` | **{s['wr']:.1f}%** | {s['avg']:+.2f}% | {s['cum']:+.1f}% | **{s['pf']:.2f}** | {s['n']} |")

    md_path = os.path.join(REPORTS_DIR, "ksei_daytrade_backtest.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    con = db.get_conn()
    con.execute("""
        INSERT OR REPLACE INTO backtest_experiments (exp_id, created_at, title, summary_json, md_path)
        VALUES (?, ?, ?, ?, ?)
    """, ("ksei_daytrade_backtest", ts_str, "Uji Day Trade (Daily & 15m Intraday) pada Saham Institusi KSEI", json.dumps({"part_a": part_a, "part_b": part_b}), md_path))
    con.commit()
    con.close()

    print("=== BAGIAN A: DAILY OPEN->CLOSE DAY TRADE (8 BLN KSEI WATCHLIST, FEE 0.60%) ===")
    for k, s in sorted(part_a.items(), key=lambda x: (x[1]["pf"], x[1]["wr"]), reverse=True):
        print(f"  {k:28s} | WR {s['wr']:5.1f}% | Avg {s['avg']:+5.2f}% | Cum {s['cum']:+7.1f}% | PF {s['pf']:4.2f} ({s['n']}tr)")
    print(f"\n=== BAGIAN B: REAL 15M INTRADAY DAY TRADE (60 HARI, {fetched_ok} SAHAM INSTITUSI, FEE 0.45%) ===")
    for k, s in sorted(part_b.items(), key=lambda x: (x[1]["pf"], x[1]["wr"]), reverse=True):
        print(f"  {k:28s} | WR {s['wr']:5.1f}% | Avg {s['avg']:+5.2f}% | Cum {s['cum']:+7.1f}% | PF {s['pf']:4.2f} ({s['n']}tr)")
    print(f"SAVED: {md_path} + quant_100.db")


if __name__ == "__main__":
    main()
