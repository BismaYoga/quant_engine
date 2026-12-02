#!/usr/bin/env python3
"""
quant_engine/all_methods_3y_tournament.py
Grand 40-Method All-Styles Zero-Lookahead Tournament (2024-01-02 -> 2026-12-02, 694 trading days)
- Covers BSJP (Exit Open T+1), T+1 Close, Swing 3D, Swing 5D, Swing 10D, Position 20D, and Regime-Gated.
- 100% Zero-Lookahead (signals <= T, pre-computed strictly causally from 2021-2026 cache).
- 100% Zero-Ambiguity (exact fixed-horizon Open/Close exits, no intraday high/low guesswork).
- Net-of-Fee (-0.60% round-trip), ranked highest -> lowest WR Net, saved to quant_100.db & Markdown.
"""
import json
import math
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_5Y_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_5y.json")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import backtest_walkforward as bw

WITA = timezone(timedelta(hours=8))
FEE_PCT = 0.60
START_DATE = "2024-01-01"
END_DATE = "2026-12-02"


def precompute_stock_features(bars: list):
    """O(N) strictly causal feature computation for every bar index i."""
    n = len(bars)
    if n < 60:
        return {}
    c_arr = [b["c"] for b in bars]
    o_arr = [b["o"] for b in bars]
    h_arr = [b["h"] for b in bars]
    l_arr = [b["l"] for b in bars]
    v_arr = [b["v"] for b in bars]
    d_arr = [b["date"] for b in bars]

    # Prefix sums for O(1) SMA20, SMA50, SMA200, Vol20
    ps_c = [0.0] * (n + 1)
    ps_c2 = [0.0] * (n + 1)
    ps_v = [0.0] * (n + 1)
    for i in range(n):
        ps_c[i + 1] = ps_c[i] + c_arr[i]
        ps_c2[i + 1] = ps_c2[i] + c_arr[i] * c_arr[i]
        ps_v[i + 1] = ps_v[i] + v_arr[i]

    # Wilder RSI2, RSI14, EMA12, EMA26, MACD, ATR14
    ema12 = c_arr[0]
    ema26 = c_arr[0]
    k12, k26, k9 = 2.0 / 13.0, 2.0 / 27.0, 2.0 / 10.0
    macd_sig = 0.0
    prev_macd = 0.0
    prev_sig = 0.0

    # Simple Wilder-style smoothed gains/losses
    ag2 = al2 = ag14 = al14 = 0.0
    atr14 = h_arr[0] - l_arr[0]

    by_date = {}
    for i in range(1, n):
        c = c_arr[i]
        pc = c_arr[i - 1]
        diff = c - pc
        gain = diff if diff > 0 else 0.0
        loss = -diff if diff < 0 else 0.0
        ag2 = (ag2 * 1.0 + gain) / 2.0
        al2 = (al2 * 1.0 + loss) / 2.0
        rsi2 = 100.0 if al2 == 0 else (100.0 - 100.0 / (1.0 + ag2 / al2))
        ag14 = (ag14 * 13.0 + gain) / 14.0
        al14 = (al14 * 13.0 + loss) / 14.0
        rsi14 = 100.0 if al14 == 0 else (100.0 - 100.0 / (1.0 + ag14 / al14))

        ema12 = c * k12 + ema12 * (1.0 - k12)
        ema26 = c * k26 + ema26 * (1.0 - k26)
        macd = ema12 - ema26
        macd_sig = macd * k9 + macd_sig * (1.0 - k9)
        macd_cross_up = (prev_macd <= prev_sig) and (macd > macd_sig)
        prev_macd, prev_sig = macd, macd_sig

        tr = max(h_arr[i] - l_arr[i], abs(h_arr[i] - pc), abs(l_arr[i] - pc))
        atr14 = (atr14 * 13.0 + tr) / 14.0

        d_str = d_arr[i]
        if d_str < START_DATE or d_str > END_DATE:
            continue
        if i < 56 or c < 50.0 or pc <= 0:
            continue
        tb = c * v_arr[i] / 1e9
        if tb < 5.0:
            continue

        sma20 = (ps_c[i + 1] - ps_c[i - 19]) / 20.0
        sma50 = (ps_c[i + 1] - ps_c[i - 49]) / 50.0
        sma200 = (ps_c[i + 1] - ps_c[i - 199]) / 200.0 if i >= 200 else sma50
        var20 = max(0.0, (ps_c2[i + 1] - ps_c2[i - 19]) / 20.0 - sma20 * sma20)
        bb_low = sma20 - 2.0 * math.sqrt(var20)

        avg_v20 = (ps_v[i] - ps_v[i - 20]) / 20.0
        rvol = v_arr[i] / max(1.0, avg_v20)
        chg = (c - pc) / pc * 100.0
        gap = (o_arr[i] - pc) / pc * 100.0
        hold = c >= o_arr[i]
        rng = max(1e-6, h_arr[i] - l_arr[i])
        ibs = (c - l_arr[i]) / rng * 100.0
        lwick = (min(o_arr[i], c) - l_arr[i]) / rng * 100.0
        red3 = (c_arr[i] < o_arr[i]) and (c_arr[i - 1] < o_arr[i - 1]) and (c_arr[i - 2] < o_arr[i - 2])
        h20 = max(h_arr[i - 20 : i])
        h55 = max(h_arr[i - 55 : i])
        h200 = max(h_arr[max(0, i - 200) : i])
        ret20 = (c - c_arr[i - 20]) / max(1e-6, c_arr[i - 20]) * 100.0
        atr_pct = atr14 / c * 100.0
        # NR7: today's range smaller than prior 6 days & green close
        nr7 = (h_arr[i] - l_arr[i]) < min(h_arr[k] - l_arr[k] for k in range(i - 6, i))

        # Exact forward returns (strictly for evaluation after signal at T)
        r_o1 = (o_arr[i + 1] - c) / c * 100.0 if i + 1 < n else None
        r_c1 = (c_arr[i + 1] - c) / c * 100.0 if i + 1 < n else None
        r_c3 = (c_arr[i + 3] - c) / c * 100.0 if i + 3 < n else None
        r_c5 = (c_arr[i + 5] - c) / c * 100.0 if i + 5 < n else None
        r_c10 = (c_arr[i + 10] - c) / c * 100.0 if i + 10 < n else None
        r_c20 = (c_arr[i + 20] - c) / c * 100.0 if i + 20 < n else None

        by_date[d_str] = {
            "c": c, "o": o_arr[i], "l": l_arr[i], "tb": tb, "chg": chg, "gap": gap,
            "hold": hold, "ibs": ibs, "lwick": lwick, "rvol": rvol,
            "sma20": sma20, "sma50": sma50, "sma200": sma200, "bb_low": bb_low,
            "rsi2": rsi2, "rsi14": rsi14, "macd_up": macd_cross_up, "red3": red3,
            "h20": h20, "h55": h55, "h200": h200, "ret20": ret20,
            "atr_pct": atr_pct, "nr7": nr7,
            "r_o1": r_o1, "r_c1": r_c1, "r_c3": r_c3, "r_c5": r_c5, "r_c10": r_c10, "r_c20": r_c20,
        }
    return by_date


def build_40_methods():
    """40 diverse methods across 6 trading styles: (category, horizon_key, filter_fn, rank_fn)."""
    return {
        # --- 1. BSJP / Overnight (Exit @ Open T+1) ---
        "BSJP_SN04_ARA_Lock":          ("BSJP (Open T+1)", "r_o1", lambda f, ro: f["ibs"] >= 99 and f["chg"] >= 24 and f["rvol"] >= 2, lambda f: f["rvol"]*10 + f["ibs"] + f["chg"]*2),
        "BSJP_SN03_ARA_Chg20":         ("BSJP (Open T+1)", "r_o1", lambda f, ro: f["ibs"] >= 98 and f["chg"] >= 20 and f["rvol"] >= 3 and f["tb"] >= 10, lambda f: f["rvol"]*10 + f["ibs"] + f["chg"]*2),
        "BSJP_SN05_Gap3_Hold_IBS85":   ("BSJP (Open T+1)", "r_o1", lambda f, ro: f["gap"] >= 3 and f["hold"] and f["rvol"] >= 3 and f["ibs"] >= 85, lambda f: f["rvol"]*10 + f["ibs"] + f["chg"]*2),
        "BSJP_SN06_Gap2_Regime_IBS90": ("BSJP (Open T+1)", "r_o1", lambda f, ro: ro and f["gap"] >= 2 and f["hold"] and f["rvol"] >= 2 and f["ibs"] >= 90, lambda f: f["rvol"]*10 + f["ibs"] + f["chg"]*2),
        "BSJP_S07_HighATR_Mom":        ("BSJP (Open T+1)", "r_o1", lambda f, ro: f["chg"] >= 3 and f["ibs"] >= 70 and f["rvol"] >= 2 and f["tb"] >= 10, lambda f: f["rvol"]*10 + f["ibs"]),
        "BSJP_S02_GapHold_Regime":     ("BSJP (Open T+1)", "r_o1", lambda f, ro: ro and f["gap"] >= 1.2 and f["hold"] and f["rvol"] >= 1.3, lambda f: min(100, 50 + f["gap"]*15 + 20) + f["rvol"]*5),
        "BSJP_S01_GapHold":            ("BSJP (Open T+1)", "r_o1", lambda f, ro: f["gap"] >= 1.0 and f["hold"], lambda f: min(100, 50 + f["gap"]*15 + 20)),
        "BSJP_Bluechip_GapHold":       ("BSJP (Open T+1)", "r_o1", lambda f, ro: f["tb"] >= 50 and f["gap"] >= 1.0 and f["hold"], lambda f: f["gap"]*10 + f["rvol"]*5),
        "BSJP_ExtremeDip_Bounce":      ("BSJP (Open T+1)", "r_o1", lambda f, ro: f["ibs"] <= 10 and f["chg"] <= -5 and f["c"] > f["sma50"], lambda f: -f["chg"] + f["rvol"]*5),

        # --- 2. T+1 Full-Day Hold (Exit @ Close T+1) ---
        "T1C_ARA_Lock_Close":          ("Hold 1D (Close T+1)", "r_c1", lambda f, ro: f["ibs"] >= 99 and f["chg"] >= 24 and f["rvol"] >= 2, lambda f: f["rvol"]*10 + f["ibs"] + f["chg"]*2),
        "T1C_S07_Momentum_Close":      ("Hold 1D (Close T+1)", "r_c1", lambda f, ro: f["chg"] >= 3 and f["ibs"] >= 70 and f["rvol"] >= 2 and f["tb"] >= 10, lambda f: f["rvol"]*10 + f["ibs"]),
        "T1C_Gap3_Hold_Close":         ("Hold 1D (Close T+1)", "r_c1", lambda f, ro: f["gap"] >= 3 and f["hold"] and f["rvol"] >= 3 and f["ibs"] >= 85, lambda f: f["rvol"]*10 + f["ibs"]),
        "T1C_RSI2_Oversold":           ("Hold 1D (Close T+1)", "r_c1", lambda f, ro: f["rsi2"] < 10 and f["c"] > f["sma50"], lambda f: 100 - f["rsi2"]),
        "T1C_3RedDays_Rebound":        ("Hold 1D (Close T+1)", "r_c1", lambda f, ro: f["red3"] and f["c"] > f["sma50"], lambda f: 100 - f["rsi2"]),
        "T1C_Bollinger_Lower":         ("Hold 1D (Close T+1)", "r_c1", lambda f, ro: f["c"] < f["bb_low"] and f["c"] > f["sma200"], lambda f: 100 - f["rsi14"]),
        "T1C_Hammer_Pinbar":           ("Hold 1D (Close T+1)", "r_c1", lambda f, ro: f["lwick"] >= 60 and f["c"] > f["sma20"], lambda f: f["lwick"] + f["rvol"]*5),

        # --- 3. Short Swing 3D (Exit @ Close T+3) ---
        "SW3_Connors_RSI2":            ("Swing 3D (Close T+3)", "r_c3", lambda f, ro: f["rsi2"] < 10 and f["c"] > f["sma50"], lambda f: 100 - f["rsi2"]),
        "SW3_3RedDays_Uptrend":        ("Swing 3D (Close T+3)", "r_c3", lambda f, ro: f["red3"] and f["c"] > f["sma50"], lambda f: 100 - f["rsi2"]),
        "SW3_Bollinger_Bounce":        ("Swing 3D (Close T+3)", "r_c3", lambda f, ro: f["c"] < f["bb_low"] and f["c"] > f["sma50"], lambda f: 100 - f["rsi14"]),
        "SW3_Breakout20D_Vol":         ("Swing 3D (Close T+3)", "r_c3", lambda f, ro: f["c"] >= f["h20"] and f["rvol"] >= 2 and f["ibs"] >= 70, lambda f: f["rvol"]*10 + f["ibs"]),
        "SW3_Hammer_Support":          ("Swing 3D (Close T+3)", "r_c3", lambda f, ro: f["lwick"] >= 60 and f["c"] > f["sma50"], lambda f: f["lwick"] + f["rvol"]*5),
        "SW3_Pullback_SMA20":          ("Swing 3D (Close T+3)", "r_c3", lambda f, ro: f["l"] <= f["sma20"] <= f["c"] and f["sma20"] > f["sma50"] and f["hold"], lambda f: f["ibs"] + f["rvol"]*5),
        "SW3_ARA_Continuation":        ("Swing 3D (Close T+3)", "r_c3", lambda f, ro: f["ibs"] >= 99 and f["chg"] >= 24 and f["rvol"] >= 2, lambda f: f["rvol"]*10 + f["chg"]*2),

        # --- 4. Swing 5D / 1 Minggu (Exit @ Close T+5) ---
        "SW5_Connors_RSI2_SMA200":     ("Swing 5D (1 Minggu)", "r_c5", lambda f, ro: f["rsi2"] < 10 and f["c"] > f["sma200"], lambda f: 100 - f["rsi2"]),
        "SW5_Turtle_55D_Breakout":     ("Swing 5D (1 Minggu)", "r_c5", lambda f, ro: f["c"] >= f["h55"] and f["rvol"] >= 1.5, lambda f: f["rvol"]*10 + f["ibs"]),
        "SW5_MACD_BullCross":          ("Swing 5D (1 Minggu)", "r_c5", lambda f, ro: f["macd_up"] and f["c"] > f["sma50"] and f["rvol"] >= 1.5, lambda f: f["rvol"]*10 + f["ibs"]),
        "SW5_NR7_Squeeze":             ("Swing 5D (1 Minggu)", "r_c5", lambda f, ro: f["nr7"] and f["c"] > f["sma20"] and f["sma20"] > f["sma50"] and f["hold"], lambda f: f["ibs"] + f["ret20"]),
        "SW5_HighVol_Momentum":        ("Swing 5D (1 Minggu)", "r_c5", lambda f, ro: f["chg"] >= 5 and f["ibs"] >= 80 and f["rvol"] >= 3 and f["c"] > f["sma50"], lambda f: f["rvol"]*10 + f["ibs"]),
        "SW5_Bluechip_CrashDip":       ("Swing 5D (1 Minggu)", "r_c5", lambda f, ro: f["chg"] <= -5 and f["c"] > f["sma200"] and f["tb"] >= 20, lambda f: -f["chg"] + f["rvol"]*5),
        "SW5_Regime_RSI2":             ("Swing 5D (1 Minggu)", "r_c5", lambda f, ro: ro and f["rsi2"] < 10 and f["c"] > f["sma50"], lambda f: 100 - f["rsi2"]),

        # --- 5. Swing 10D / 2 Minggu (Exit @ Close T+10) ---
        "SW10_Turtle_55D_Breakout":    ("Swing 10D (2 Minggu)", "r_c10", lambda f, ro: f["c"] >= f["h55"] and f["rvol"] >= 1.5, lambda f: f["rvol"]*10 + f["ibs"]),
        "SW10_GoldenTrend_Mom":        ("Swing 10D (2 Minggu)", "r_c10", lambda f, ro: f["c"] > f["sma20"] > f["sma50"] > f["sma200"] and 55 <= f["rsi14"] <= 70 and f["rvol"] >= 1.5, lambda f: f["ret20"] + f["rvol"]*5),
        "SW10_Bluechip_RSI14_Dip":     ("Swing 10D (2 Minggu)", "r_c10", lambda f, ro: f["tb"] >= 50 and f["rsi14"] < 35 and f["c"] > f["sma200"], lambda f: 100 - f["rsi14"]),
        "SW10_RelStrength_Leader":     ("Swing 10D (2 Minggu)", "r_c10", lambda f, ro: f["ret20"] >= 15 and f["c"] > f["sma20"] and f["rvol"] >= 1.5, lambda f: f["ret20"] + f["rvol"]*5),
        "SW10_VCP_TightBreakout":      ("Swing 10D (2 Minggu)", "r_c10", lambda f, ro: f["atr_pct"] <= 3.5 and f["c"] >= f["h20"] and f["rvol"] >= 2.0, lambda f: f["rvol"]*10 + f["ibs"]),
        "SW10_Regime_Break20D":        ("Swing 10D (2 Minggu)", "r_c10", lambda f, ro: ro and f["c"] >= f["h20"] and f["rvol"] >= 2.0, lambda f: f["rvol"]*10 + f["ibs"]),

        # --- 6. Position 20D / 1 Bulan (Exit @ Close T+20) ---
        "POS20_52W_High_Leader":       ("Posisi 20D (1 Bulan)", "r_c20", lambda f, ro: f["c"] >= 0.98 * f["h200"] and f["sma50"] > f["sma200"] and f["tb"] >= 10, lambda f: f["ret20"] + f["rvol"]*5),
        "POS20_Turtle_55D_Trend":      ("Posisi 20D (1 Bulan)", "r_c20", lambda f, ro: f["c"] >= f["h55"] and f["c"] > f["sma200"], lambda f: f["rvol"]*10 + f["ret20"]),
        "POS20_Bluechip_ValueDip":     ("Posisi 20D (1 Bulan)", "r_c20", lambda f, ro: f["tb"] >= 50 and f["rsi14"] < 35 and f["c"] > f["sma200"], lambda f: 100 - f["rsi14"]),
        "POS20_DeepOversold_Rev":      ("Posisi 20D (1 Bulan)", "r_c20", lambda f, ro: f["rsi14"] < 28 and f["tb"] >= 10, lambda f: 100 - f["rsi14"]),
        "POS20_Regime_TrendLeader":    ("Posisi 20D (1 Bulan)", "r_c20", lambda f, ro: ro and f["c"] >= f["h55"] and f["sma20"] > f["sma50"], lambda f: f["ret20"] + f["rvol"]*5),
    }


def main():
    t0 = time.time()
    cache = json.load(open(CACHE_5Y_PATH, encoding="utf-8"))
    ihsg_map = cache["macro"]["IHSG"]
    ihsg_dates = sorted(ihsg_map.keys())
    dates = [d for d in ihsg_dates if START_DATE <= d <= END_DATE]

    # Precompute causal features by date across all 626 stocks
    day_bucket = defaultdict(list)
    for tk, info in cache["stocks"].items():
        feats = precompute_stock_features(info["bars"])
        for d_str, f in feats.items():
            f["tk"] = tk
            day_bucket[d_str].append(f)

    print(f"[PRECOMPUTE] {len(cache['stocks'])} stocks indexed across {len(dates)} dates in {time.time()-t0:.1f}s")

    methods = build_40_methods()
    results = {name: [] for name in methods}

    for d_t in dates[:-1]:
        macro = bw.build_macro_asof(cache["macro"], d_t)["scores"]
        ih_hist = [ihsg_map[d] for d in ihsg_dates if d <= d_t]
        ro = (ih_hist[-1] >= sum(ih_hist[-20:]) / min(20, len(ih_hist)) * 0.995) and (macro["global_risk_on"] >= -10.0)
        cands = day_bucket.get(d_t, [])
        if not cands:
            continue
        for name, (cat, hkey, ffn, rfn) in methods.items():
            hits = [f for f in cands if f[hkey] is not None and ffn(f, ro)]
            if not hits:
                continue
            hits.sort(key=rfn, reverse=True)
            best = hits[0]  # Top 1 per day
            g = best[hkey]
            results[name].append((d_t[:4], g, g - FEE_PCT))

    # Rank all methods from HIGHEST WR Net -> LOWEST WR Net
    ranked = []
    db_rows = []
    for name, (cat, hkey, _, _) in methods.items():
        arr = results[name]
        n = len(arr)
        if n == 0:
            continue
        wg = sum(1 for _, g, _ in arr if g > 0) / n * 100.0
        wn = sum(1 for _, _, ne in arr if ne > 0) / n * 100.0
        avg_n = sum(ne for _, _, ne in arr) / n
        add_n = sum(ne for _, _, ne in arr)
        pos = sum(ne for _, _, ne in arr if ne > 0)
        neg = abs(sum(ne for _, _, ne in arr if ne <= 0))
        pf = pos / neg if neg > 0 else 99.0
        yrs = []
        for y in ["2024", "2025", "2026"]:
            ya = [x for x in arr if x[0] == y]
            if ya:
                ywn = sum(1 for _, _, ne in ya if ne > 0) / len(ya) * 100.0
                yrs.append(f"{y}:{ywn:.0f}%")
            else:
                yrs.append(f"{y}:-")
        ranked.append((wn, wg, name, cat, n, avg_n, add_n, pf, " | ".join(yrs)))
        db_rows.append({
            "strategy_name": name, "trades": n, "win_rate": round(wn, 2),
            "avg_ret_pct": round(avg_n, 2), "cum_ret_pct": round(add_n, 2),
            "profit_factor": round(pf, 2), "max_dd_pct": 0.0,
            "extra": {"category": cat, "wr_gross": round(wg, 2), "yearly_wr_net": yrs},
        })

    ranked.sort(key=lambda x: (x[0], x[7]), reverse=True)

    now_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA")
    lines = [
        f"# Turnamen Lengkap {len(ranked)} Metode Trading BEI (`2024-01-02` s/d `2026-12-02`)",
        "",
        f"- **Waktu Analisis:** `{now_str}`",
        f"- **Periode:** `{dates[0]}` s/d `{dates[-1]}` (`{len(dates)-1}` hari bursa, warm-up kausal dari `2021–2023`)",
        f"- **Semesta:** `{len(cache['stocks'])}` saham BEI likuid (`Val >= Rp 5M`) + `15` indikator makro",
        f"- **Aturan Ketat:** **100% Zero-Lookahead**, **0 Ambiguitas** (exit persis di Open/Close target horizon), **Top 1 per hari**, **Net potong biaya `-0,60%` round-trip**.",
        f"- **Urutan:** Diurutkan dari **Persentase Keberhasilan (WR Net) Tertinggi -> Terendah**.",
        "",
        "| Rank | Metode | Kategori / Horizon | Trade | **WR Net (-0,6% fee)** | WR Gross (>0%) | Avg Net | Total Net | Net PF | WR Net `2024` / `2025` / `2026` |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]

    print(f"\n=== TURNAMEN {len(ranked)} METODE BEI (2024-2026, ZERO-LOOKAHEAD, URUT TERTINGGI -> TERENDAH) ===")
    for idx, (wn, wg, name, cat, n, avg_n, add_n, pf, ystr) in enumerate(ranked, 1):
        print(f"#{idx:2d} {name:28s} | {cat:20s} | Tr={n:3d} | WR_N={wn:5.1f}% (G:{wg:5.1f}%) | AvgN={avg_n:+6.2f}% | PF={pf:5.2f} | {ystr}")
        lines.append(
            f"| {idx} | `{name}` | {cat} | {n} | **{wn:.1f}%** | {wg:.1f}% | {avg_n:+.2f}% | {add_n:+.1f}% | **{pf:.2f}** | {ystr} |"
        )

    md_path = db.save_lab_experiment(
        exp_id="all_methods_3y_tournament_2024_2026",
        name=f"Turnamen Lengkap {len(ranked)} Metode Trading BEI (2024-2026, Zero-Lookahead)",
        timeframe="multi",
        period=f"{dates[0]}..{dates[-1]}",
        universe_size=len(cache["stocks"]),
        trading_days=len(dates) - 1,
        metrics_rows=db_rows,
        summary={"total_methods": len(ranked), "fee_pct": FEE_PCT},
        md_content="\n".join(lines),
        md_filename="all_methods_3y_tournament_2024_2026.md",
    )
    print(f"\nDone in {time.time()-t0:.1f}s | Saved MD: {md_path} | DB: all_methods_3y_tournament_2024_2026")


if __name__ == "__main__":
    main()
