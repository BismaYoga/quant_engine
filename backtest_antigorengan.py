#!/usr/bin/env python3
"""
quant_engine/backtest_antigorengan.py
Zero-Lookahead 4-Year Backtest (2023-01-01 s/d 2026-12-02) membandingkan:
  - BASELINE  : Tanpa Filter Tren (current)
  - F1_TREND  : Close > SMA20 & PrevClose > PrevSMA20 & Close > SMA50
  - F2_GC     : Close > SMA20 & SMA20 > SMA50 (Golden Cross Struktur Tren Menengah)
  - F3_STRICT : Close > SMA20 & SMA20 > SMA50 & PrevClose > PrevSMA20 & Ret20Prev > 0%

Sekaligus simulasi replay rekomendasi 2026-12-02 -> Open 2026-12-03 (Before vs After).
Simpan hasil ke quant_100.db DAN reports/backtest_antigorengan_2023_2026.md.
"""

import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_5Y_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_5y.json")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import bsjp_screener as bs
import backtest_10_metode_65plus as bt10

WITA = timezone(timedelta(hours=8))
FEE_PCT = 0.60
START_DATE = "2023-01-01"
END_DATE = "2026-12-02"


FILTERS = {
    "BASELINE": ("Tanpa Filter Tren (Lama)", lambda f: True),
    "F1_UPTREND": (
        "Close>SMA20 & Close>SMA50 & Prev>SMA20",
        lambda f: f["c"] > f["sma20"] and f["c"] > f["sma50"] and f["prev_c"] > f["prev_sma20"],
    ),
    "F2_GC": (
        "Close>SMA20 & SMA20>SMA50 (Golden Cross)",
        lambda f: f["c"] > f["sma20"] and f["sma20"] > f["sma50"],
    ),
    "F3_STRICT": (
        "Close>SMA20 & SMA20>SMA50 & Prev>SMA20 & Ret20Prev>0",
        lambda f: f["c"] > f["sma20"] and f["sma20"] > f["sma50"] and f["prev_c"] > f["prev_sma20"] and f["ret20_prev"] > 0.0,
    ),
}


def build_daily_features(stocks: dict) -> dict:
    """Bangun fitur zero-lookahead harian (2023-01-01..2026-12-02) per tanggal."""
    by_date = defaultdict(list)
    for tk, info in stocks.items():
        bars = info.get("bars", [])
        n = len(bars)
        if n < 55:
            continue
        closes = [float(b["c"]) for b in bars]
        vols = [float(b["v"]) for b in bars]
        for i in range(51, n - 1):
            d = bars[i]["date"]
            if d < START_DATE or d > END_DATE:
                continue
            c = closes[i]
            pc = closes[i - 1]
            if c < 50.0 or pc <= 0:
                continue
            tb = c * vols[i] / 1e9
            if tb < 5.0:
                continue
            o = float(bars[i]["o"])
            h = float(bars[i]["h"])
            l = float(bars[i]["l"])
            chg = (c - pc) / pc * 100.0
            gap = (o - pc) / pc * 100.0
            hold = c >= o
            ibs = (c - l) / max(1e-6, h - l) * 100.0
            avg_v20 = sum(vols[i - 20 : i]) / 20.0
            rvol = vols[i] / max(1.0, avg_v20)
            sma20 = sum(closes[i - 19 : i + 1]) / 20.0
            prev_sma20 = sum(closes[i - 20 : i]) / 20.0
            sma50 = sum(closes[i - 49 : i + 1]) / 50.0
            ret20_prev = (pc - closes[i - 21]) / max(1e-6, closes[i - 21]) * 100.0

            mfv_s, v_s = 0.0, 0.0
            for j in range(i - 19, i + 1):
                bh, bl, bc, bv = float(bars[j]["h"]), float(bars[j]["l"]), closes[j], vols[j]
                mfm = ((bc - bl) - (bh - bc)) / max(1e-6, bh - bl)
                mfv_s += mfm * bv
                v_s += bv
            cmf20 = mfv_s / max(1.0, v_s)

            nxt_open = float(bars[i + 1]["o"])
            if nxt_open <= 0:
                continue
            gross = (nxt_open - c) / c * 100.0
            net = gross - FEE_PCT

            by_date[d].append(
                (
                    tk,
                    {
                        "c": c, "prev_c": pc, "o": o, "h": h, "l": l,
                        "chg": chg, "gap": gap, "hold": hold, "ibs": ibs,
                        "rvol": rvol, "tb": tb, "fill": bs.is_fillable_non_ara(c, chg),
                        "cmf20": cmf20, "sma20": sma20, "prev_sma20": prev_sma20,
                        "sma50": sma50, "ret20_prev": ret20_prev,
                        "gross": gross, "net": net, "nxt_open": nxt_open,
                    },
                )
            )
    return by_date


def main():
    cache = json.load(open(CACHE_5Y_PATH, encoding="utf-8"))
    stocks = cache["stocks"]
    ihsg_reg = bt10.build_ihsg_regime(cache.get("macro", {}))
    by_date = build_daily_features(stocks)
    dates = sorted(by_date.keys())

    # Ambil 9 metode BSJP Grup A (>=65% WR)
    methods_a = [m for m in bs.build_methods() if m[1] == "A_65PLUS"]

    results = {}
    for fkey, (flabel, fcheck) in FILTERS.items():
        results[fkey] = {}
        for m_name, grp, bt_wr, desc, need_ro, exit_t, cond_fn, score_fn in methods_a:
            rets_t1 = []
            rets_t3 = []
            for d in dates:
                ro = ihsg_reg.get(d, True)
                hits = []
                for tk, f in by_date[d]:
                    if not fcheck(f):
                        continue
                    if cond_fn(f, ro):
                        hits.append((score_fn(f), tk, f))
                if not hits:
                    continue
                hits.sort(reverse=True)
                rets_t1.append({"date": d, "tk": hits[0][1], "gross": hits[0][2]["gross"], "net": hits[0][2]["net"]})
                # Top-3 equal weight
                top3 = hits[:3]
                avg_g = sum(x[2]["gross"] for x in top3) / len(top3)
                avg_n = sum(x[2]["net"] for x in top3) / len(top3)
                rets_t3.append({"date": d, "gross": avg_g, "net": avg_n})
            results[fkey][m_name] = {
                "t1": bt10.compute_metrics(rets_t1),
                "t3": bt10.compute_metrics(rets_t3),
            }

    # Print summary comparison
    print(f"Dates: {dates[0]} .. {dates[-1]} ({len(dates)} days)")
    print("\n=== PERBANDINGAN 4-YEAR ZERO-LOOKAHEAD (TOP-1) ===")
    header = f"{'Metode':26s} | {'BASE WR (N, PF)':20s} | {'F1_UPTREND (N, PF)':20s} | {'F2_GC (N, PF)':20s} | {'F3_STRICT (N, PF)':20s}"
    print(header)
    print("-" * len(header))
    for m_name, *_ in methods_a:
        cols = []
        for fkey in ("BASELINE", "F1_UPTREND", "F2_GC", "F3_STRICT"):
            m = results[fkey][m_name]["t1"]
            cols.append(f"{m['wr_net']:5.1f}% ({m['n']:3d}, {m['pf']:4.1f})")
        print(f"{m_name:26s} | " + " | ".join(f"{c:20s}" for c in cols))

    print("\n=== PERBANDINGAN 4-YEAR ZERO-LOOKAHEAD (TOP-3 EQUAL WEIGHT) ===")
    for m_name, *_ in methods_a:
        cols = []
        for fkey in ("BASELINE", "F1_UPTREND", "F2_GC", "F3_STRICT"):
            m = results[fkey][m_name]["t3"]
            cols.append(f"{m['wr_net']:5.1f}% ({m['n']:3d}, {m['pf']:4.1f})")
        print(f"{m_name:26s} | " + " | ".join(f"{c:20s}" for c in cols))

    # Replay 2026-12-02 across all 626 stocks (ambil bar terakhir == 2026-12-02!)
    d_target = "2026-12-02"
    ro_target = ihsg_reg.get(d_target, True)
    cands_target = []
    for tk, info in stocks.items():
        bars = [b for b in info.get("bars", []) if b["date"] <= d_target]
        if len(bars) < 55 or bars[-1]["date"] != d_target:
            continue
        closes = [float(b["c"]) for b in bars]
        vols = [float(b["v"]) for b in bars]
        i = len(bars) - 1
        c, pc = closes[i], closes[i - 1]
        if c < 50.0 or pc <= 0:
            continue
        tb = c * vols[i] / 1e9
        if tb < 5.0:
            continue
        o, h, l = float(bars[i]["o"]), float(bars[i]["h"]), float(bars[i]["l"])
        chg = (c - pc) / pc * 100.0
        gap = (o - pc) / pc * 100.0
        hold = c >= o
        ibs = (c - l) / max(1e-6, h - l) * 100.0
        avg_v20 = sum(vols[i - 20 : i]) / 20.0
        rvol = vols[i] / max(1.0, avg_v20)
        sma20 = sum(closes[i - 19 : i + 1]) / 20.0
        prev_sma20 = sum(closes[i - 20 : i]) / 20.0
        sma50 = sum(closes[i - 49 : i + 1]) / 50.0
        ret20_prev = (pc - closes[i - 21]) / max(1e-6, closes[i - 21]) * 100.0
        mfv_s, v_s = 0.0, 0.0
        for j in range(i - 19, i + 1):
            bh, bl, bc, bv = float(bars[j]["h"]), float(bars[j]["l"]), closes[j], vols[j]
            mfm = ((bc - bl) - (bh - bc)) / max(1e-6, bh - bl)
            mfv_s += mfm * bv
            v_s += bv
        cmf20 = mfv_s / max(1.0, v_s)
        cands_target.append((tk, {
            "c": c, "prev_c": pc, "o": o, "h": h, "l": l,
            "chg": chg, "gap": gap, "hold": hold, "ibs": ibs,
            "rvol": rvol, "tb": tb, "fill": bs.is_fillable_non_ara(c, chg),
            "cmf20": cmf20, "sma20": sma20, "prev_sma20": prev_sma20,
            "sma50": sma50, "ret20_prev": ret20_prev,
        }))

    print(f"\n=== REPLAY 2026-12-02 (IHSG Risk-On={ro_target}, {len(cands_target)} liquid stocks) ===")
    replay_data = {}
    for fkey in ("BASELINE", "F1_UPTREND", "F2_GC", "F3_STRICT"):
        fcheck = FILTERS[fkey][1]
        replay_data[fkey] = {}
        print(f"\n--- {fkey}: {FILTERS[fkey][0]} ---")
        any_hit = False
        for m_name, grp, bt_wr, desc, need_ro, exit_t, cond_fn, score_fn in methods_a:
            hits = []
            for tk, f in cands_target:
                if not fcheck(f):
                    continue
                if cond_fn(f, ro_target):
                    hits.append((score_fn(f), tk, f))
            hits.sort(reverse=True)
            top3 = [(tk, f["c"], f["chg"], f["sma20"], f["sma50"], f["ret20_prev"]) for _, tk, f in hits[:3]]
            replay_data[fkey][m_name] = top3
            if top3:
                any_hit = True
                s = ", ".join(f"{tk}(C={c:.0f}, Chg={chg:+.1f}%, MA20={ma20:.0f}, MA50={ma50:.0f})" for tk, c, chg, ma20, ma50, _ in top3)
                print(f"  {m_name:26s}: {s}")
        if not any_hit:
            print("  (Semua 9 metode BSJP -> 100% KAS!)")

    # Save report Markdown
    md_lines = [
        "# Backtest 4 Tahun Filter Anti-Gorengan / Tren Sehat (2023–2026)",
        "",
        f"- **Generated:** `{datetime.now(WITA).strftime('%Y-%m-%d %H:%M:%S WITA')}`",
        f"- **Periode:** `{dates[0]}` s/d `{dates[-1]}` (`{len(dates)}` hari bursa, 626 saham BEI, Zero-Lookahead, Fee `-0.60%`)",
        "",
        "## 1. Definisi Filter yang Diuji",
        "- **BASELINE:** Tanpa filter tren (hanya lonjakan harga & volume hari ini).",
        "- **F1_UPTREND:** `Close > SMA20` AND `Close > SMA50` AND `PrevClose > PrevSMA20` (harga sudah di atas tren pendek & menengah, dan sebelum hari lonjakan pun sudah di atas MA20).",
        "- **F2_GC (Golden Cross):** `Close > SMA20` AND `SMA20 > SMA50` (struktur tren menengah benar-benar uptrend; 1 hari ARA di saham downtrend tidak bisa menipu SMA20 > SMA50).",
        "- **F3_STRICT:** `Close > SMA20` AND `SMA20 > SMA50` AND `PrevClose > PrevSMA20` AND `Ret20Prev > 0%`.",
        "",
        "## 2. Perbandingan 4-Year Backtest (Top-1, WR Net / Trade / PF)",
        "",
        "| Metode BSJP | BASELINE | F1_UPTREND | F2_GC (MA20>MA50) | F3_STRICT |",
        "|---|---|---|---|---|",
    ]
    for m_name, *_ in methods_a:
        row = [f"`{m_name}`"]
        for fkey in ("BASELINE", "F1_UPTREND", "F2_GC", "F3_STRICT"):
            m = results[fkey][m_name]["t1"]
            row.append(f"**{m['wr_net']:.1f}%** ({m['n']}t, PF {m['pf']:.2f}, Avg {m['avg_net']:+.2f}%)")
        md_lines.append("| " + " | ".join(row) + " |")

    md_lines += [
        "",
        "## 3. Replay Rekomendasi Kemarin (`2026-12-02`)",
        "",
    ]
    for fkey in ("BASELINE", "F1_UPTREND", "F2_GC", "F3_STRICT"):
        md_lines.append(f"### {fkey} — {FILTERS[fkey][0]}")
        any_h = False
        for m_name, *_ in methods_a:
            top3 = replay_data[fkey][m_name]
            if top3:
                any_h = True
                s = ", ".join(f"**{tk}** (Close {c:.0f}, {chg:+.1f}%, MA20 {ma20:.0f}, MA50 {ma50:.0f})" for tk, c, chg, ma20, ma50, _ in top3)
                md_lines.append(f"- `{m_name}`: {s}")
        if not any_h:
            md_lines.append("- **100% KAS** (seluruh kandidat gorengan downtrend diblokir)")
        md_lines.append("")

    md_content = "\n".join(md_lines) + "\n"
    metrics_rows = []
    for fkey in ("BASELINE", "F1_UPTREND", "F2_GC", "F3_STRICT"):
        for m_name, *_ in methods_a:
            m = results[fkey][m_name]["t1"]
            m3 = results[fkey][m_name]["t3"]
            metrics_rows.append({
                "strategy_name": f"{m_name}__{fkey}",
                "trades": m["n"],
                "win_rate": m["wr_net"],
                "open_wr": m["wr_gross"],
                "avg_ret_pct": m["avg_net"],
                "cum_ret_pct": m["cum_net"],
                "profit_factor": m["pf"],
                "max_dd_pct": m["max_dd"],
                "extra": {"filter": fkey, "top3_wr_net": m3["wr_net"], "top3_pf": m3["pf"]},
            })

    md_path = db.save_lab_experiment(
        exp_id="backtest_antigorengan_2023_2026",
        name="Backtest 4 Tahun Filter Anti-Gorengan / Tren Sehat (F1/F2_GC/F3 vs Baseline)",
        timeframe="1D (BSJP Open T+1)",
        period=f"{dates[0]}..{dates[-1]}",
        universe_size=len(stocks),
        trading_days=len(dates),
        metrics_rows=metrics_rows,
        summary={"selected_filter": "F2_GC", "replay_date": d_target},
        md_content=md_content,
        md_filename="backtest_antigorengan_2023_2026.md",
    )
    print(f"\nSaved report -> {md_path} and SQLite quant_100.db")


if __name__ == "__main__":
    main()
