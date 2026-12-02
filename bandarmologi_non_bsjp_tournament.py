#!/usr/bin/env python3
"""
quant_engine/bandarmologi_non_bsjp_tournament.py
Turnamen 10 Strategi NON-BSJP berbasis Bandarmologi (Volume-Price, CMF20, A/D Line, OBV, VCP, Wyckoff)
dengan Manajemen Risiko Realistis (Hard SL, Trailing Stop, & Exit saat Bandar Distribusi).
Diuji Zero-Lookahead pada:
  1) 2 Bulan Terakhir (2026-10-01 .. 2026-12-02)
  2) 2 Tahun Penuh (2024-12-02 .. 2026-12-02)
Semua 100% Non-ARA / Fillable, Turnover >= Rp 5M, potong biaya 0.60% round-trip.
Simpan ke quant_100.db dan reports/bandarmologi_non_bsjp_tournament.md.
"""

import json
import os
import sys
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_2Y = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_2y.json")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db

WITA = timezone(timedelta(hours=8))
FEE_PCT = 0.60


def is_fillable_non_ara(c: float, chg: float) -> bool:
    if c <= 200.0:
        return chg <= 25.0
    if c <= 5000.0:
        return chg <= 18.0
    return chg <= 15.0


def load_cache():
    cache = json.load(open(CACHE_2Y, encoding="utf-8"))
    stocks = {}
    all_dates = set()
    for tk, info in cache.get("stocks", {}).items():
        bars = info.get("bars", [])
        if len(bars) < 80:
            continue
        norm = []
        for b in bars:
            d = b.get("date") or datetime.fromtimestamp(b["t"], WITA).strftime("%Y-%m-%d")
            norm.append({
                "date": d, "o": float(b["o"]), "h": float(b["h"]),
                "l": float(b["l"]), "c": float(b["c"]), "v": float(b["v"]),
            })
            all_dates.add(d)
        stocks[tk] = norm

    ihsg_bars = []
    for k, info in cache.get("macro", {}).items():
        if "JKSE" in k.upper() or k.upper() == "IHSG":
            for b in info.get("bars", []):
                d = b.get("date") or datetime.fromtimestamp(b["t"], WITA).strftime("%Y-%m-%d")
                ihsg_bars.append((d, float(b["c"])))
            break
    ihsg_bars.sort()
    ihsg_regime = {}
    for i in range(len(ihsg_bars)):
        d, c = ihsg_bars[i]
        w = [x[1] for x in ihsg_bars[max(0, i - 19):i + 1]]
        ihsg_regime[d] = (c >= (sum(w) / len(w)) * 0.995)

    return stocks, sorted(all_dates), ihsg_regime


def precompute(stocks: dict):
    """Precompute O(N) indicators + attach bar arrays for realistic SL/Trailing/CMF exit simulation."""
    series = {}
    by_date = {}

    for tk, bars in stocks.items():
        n = len(bars)
        closes = [b["c"] for b in bars]
        opens = [b["o"] for b in bars]
        highs = [b["h"] for b in bars]
        lows = [b["l"] for b in bars]
        vols = [b["v"] for b in bars]
        dates = [b["date"] for b in bars]

        obv = [0.0] * n
        adl = [0.0] * n
        mfv = [0.0] * n
        for i in range(n):
            h, l, c, v = highs[i], lows[i], closes[i], vols[i]
            mfm = ((c - l) - (h - c)) / max(1e-6, h - l)
            mfv[i] = mfm * v
            adl[i] = (adl[i - 1] if i > 0 else 0.0) + mfv[i]
            if i == 0:
                obv[i] = 0.0
            else:
                obv[i] = obv[i - 1] + (v if c > closes[i - 1] else (-v if c < closes[i - 1] else 0.0))

        pc = [0.0] * (n + 1)
        pv = [0.0] * (n + 1)
        pmfv = [0.0] * (n + 1)
        for i in range(n):
            pc[i + 1] = pc[i] + closes[i]
            pv[i + 1] = pv[i] + vols[i]
            pmfv[i + 1] = pmfv[i] + mfv[i]

        cmf20_arr = [0.0] * n
        sma10_arr = [0.0] * n
        for i in range(20, n):
            sv20 = pv[i + 1] - pv[i - 19]
            cmf20_arr[i] = (pmfv[i + 1] - pmfv[i - 19]) / max(1.0, sv20)
            sma10_arr[i] = (pc[i + 1] - pc[i - 9]) / 10.0

        series[tk] = {
            "bars": bars, "cmf20": cmf20_arr, "sma10": sma10_arr, "n": n
        }

        for i in range(60, n - 1):
            c, o, h, l, v = closes[i], opens[i], highs[i], lows[i], vols[i]
            prev_c = closes[i - 1]
            if c < 50.0 or prev_c <= 0:
                continue
            tb = c * v / 1e9
            if tb < 5.0:
                continue
            chg = (c - prev_c) / prev_c * 100.0
            if not is_fillable_non_ara(c, chg):
                continue
            ibs = (c - l) / max(1e-6, h - l) * 100.0
            avg_v20 = (pv[i] - pv[i - 20]) / 20.0
            rvol = v / max(1.0, avg_v20)
            sma10 = sma10_arr[i]
            sma20 = (pc[i + 1] - pc[i - 19]) / 20.0
            sma50 = (pc[i + 1] - pc[i - 49]) / 50.0
            win_200 = min(200, i)
            sma200 = (pc[i + 1] - pc[i + 1 - win_200]) / win_200
            h20_prev = max(highs[i - 20:i])
            l20_prev = min(lows[i - 20:i])
            base20_rng = (h20_prev - l20_prev) / max(1e-6, l20_prev) * 100.0
            h10_prev = max(highs[i - 10:i])
            dd_from_h10 = (c - h10_prev) / max(1e-6, h10_prev) * 100.0
            h_look = max(highs[max(0, i - 200):i])
            adl_h20 = max(adl[i - 20:i])
            obv_h20 = max(obv[i - 20:i])
            ret20 = (c - closes[i - 20]) / max(1e-6, closes[i - 20]) * 100.0
            prev_v3 = (pv[i] - pv[i - 3]) / 3.0

            rec = {
                "tk": tk, "idx": i, "date": dates[i], "c": c, "o": o, "tb": tb,
                "chg": chg, "ibs": ibs, "rvol": rvol,
                "cmf20": cmf20_arr[i], "sma10": sma10, "sma20": sma20, "sma50": sma50, "sma200": sma200,
                "break20": c > h20_prev, "base20_rng": base20_rng,
                "dd_h10": dd_from_h10, "near_52w": c >= 0.96 * h_look,
                "adl_break20": adl[i] > adl_h20, "obv_break20": obv[i] > obv_h20,
                "obv_up10": obv[i] > obv[i - 10], "ret20": ret20,
                "dry3": prev_v3 < 0.85 * avg_v20,
            }
            by_date.setdefault(dates[i], []).append(rec)

    return series, by_date


def simulate_trade(sdata: dict, entry_idx: int, sl_pct: float, tp_pct: float | None, trail_pct: float | None, max_days: int, exit_on_cmf_neg: bool = False):
    """Conservative bar-by-bar exit simulation starting from entry_idx + 1 (entry at Close[entry_idx])."""
    bars = sdata["bars"]
    cmf = sdata["cmf20"]
    n = sdata["n"]
    entry = bars[entry_idx]["c"]
    sl_price = entry * (1.0 - sl_pct / 100.0)
    tp_price = entry * (1.0 + tp_pct / 100.0) if tp_pct else None
    peak = entry

    last_j = min(n - 1, entry_idx + max_days)
    if entry_idx + 1 >= n:
        return None

    for j in range(entry_idx + 1, last_j + 1):
        b = bars[j]
        o, h, l, c = b["o"], b["h"], b["l"], b["c"]
        # Gap down below SL -> exit at Open
        if o <= sl_price:
            return ((o - entry) / entry * 100.0 - FEE_PCT, j - entry_idx, "SL_GAP")
        # Conservative: check SL before TP if both hit in same bar
        if l <= sl_price:
            return (-sl_pct - FEE_PCT, j - entry_idx, "SL")
        # Check trailing stop based on previous peak
        if trail_pct and peak > entry:
            tr_price = peak * (1.0 - trail_pct / 100.0)
            if o <= tr_price:
                return ((o - entry) / entry * 100.0 - FEE_PCT, j - entry_idx, "TRAIL_GAP")
            if l <= tr_price:
                return ((tr_price - entry) / entry * 100.0 - FEE_PCT, j - entry_idx, "TRAIL")
        # Check TP
        if tp_price and h >= tp_price:
            return (tp_pct - FEE_PCT, j - entry_idx, "TP")
        # Update peak after checking stops (no intrabar lookahead)
        if h > peak:
            peak = h
        # Bandar distribution exit at Close
        if exit_on_cmf_neg and (j - entry_idx) >= 2 and cmf[j] < 0.0:
            return ((c - entry) / entry * 100.0 - FEE_PCT, j - entry_idx, "BANDAR_DIST")

    # Max hold exit at Close
    ex = bars[last_j]["c"]
    return ((ex - entry) / entry * 100.0 - FEE_PCT, last_j - entry_idx, "TIME")


def build_strategies():
    """Return list of (name, desc, filter_fn, rank_fn, exit_cfg)."""
    return [
        ("SW01_Bandar_52W_Leader", "52W High + CMF20>=0.15 + OBV Naik | SL -7% / Trail 10% (30H)",
         lambda f, ro: f["near_52w"] and f["sma50"] > f["sma200"] and f["cmf20"] >= 0.15 and f["obv_up10"] and f["tb"] >= 10,
         lambda f: f["cmf20"] * 100 + f["ret20"] + f["rvol"] * 5,
         dict(sl_pct=7.0, tp_pct=None, trail_pct=10.0, max_days=30, exit_on_cmf_neg=False)),

        ("SW02_VCP_Bandar_Breakout", "Base Sempit <=18% + Breakout 20H + CMF20>=0.10 + Vol>=1.8x | SL -6% / Trail 8%",
         lambda f, ro: f["base20_rng"] <= 18.0 and f["break20"] and f["cmf20"] >= 0.10 and f["rvol"] >= 1.8 and f["ibs"] >= 65 and f["tb"] >= 5,
         lambda f: f["cmf20"] * 100 + f["rvol"] * 12 + f["ibs"],
         dict(sl_pct=6.0, tp_pct=None, trail_pct=8.0, max_days=20, exit_on_cmf_neg=False)),

        ("SW03_Bandar_Ride_CMFExit", "Uptrend + CMF20>=0.18 + Vol>=1.8x | Exit otomatis saat Bandar Distribusi (CMF<0) / SL -6%",
         lambda f, ro: f["c"] > f["sma20"] and f["sma20"] > f["sma50"] and f["cmf20"] >= 0.18 and f["rvol"] >= 1.8 and f["ibs"] >= 65 and f["tb"] >= 10,
         lambda f: f["cmf20"] * 120 + f["rvol"] * 10,
         dict(sl_pct=6.0, tp_pct=None, trail_pct=10.0, max_days=25, exit_on_cmf_neg=True)),

        ("SW04_Bandar_Pullback_Dip", "Uptrend + Koreksi -3%..-9% Vol Kering + CMF20>=0.12 + Mantul Hijau | SL -5% / TP +12%",
         lambda f, ro: f["c"] > f["sma50"] and f["sma50"] > f["sma200"] and -9.0 <= f["dd_h10"] <= -2.5 and f["dry3"] and f["cmf20"] >= 0.12 and f["c"] >= f["o"] and f["ibs"] >= 65 and f["tb"] >= 5,
         lambda f: f["cmf20"] * 100 + f["ibs"] - f["dd_h10"],
         dict(sl_pct=5.0, tp_pct=12.0, trail_pct=7.0, max_days=15, exit_on_cmf_neg=False)),

        ("SW05_BigMoney_Uptrend", "Turnover >= Rp 25M + Vol>=2.5x + Close>MA20 + CMF20>=0.10 | SL -6% / Trail 8%",
         lambda f, ro: f["tb"] >= 25.0 and f["rvol"] >= 2.5 and f["c"] > f["sma20"] and f["cmf20"] >= 0.10 and f["ibs"] >= 70,
         lambda f: f["tb"] * 0.2 + f["rvol"] * 10 + f["cmf20"] * 80,
         dict(sl_pct=6.0, tp_pct=None, trail_pct=8.0, max_days=15, exit_on_cmf_neg=False)),

        ("SW06_Wyckoff_AD_Breakout", "Base <=16% + A/D Line New High + Breakout 20H + Vol>=2x | SL -6% / Trail 10%",
         lambda f, ro: f["base20_rng"] <= 16.0 and f["adl_break20"] and f["break20"] and f["rvol"] >= 2.0 and f["tb"] >= 5,
         lambda f: f["rvol"] * 15 + f["cmf20"] * 80 + f["ibs"],
         dict(sl_pct=6.0, tp_pct=None, trail_pct=10.0, max_days=25, exit_on_cmf_neg=False)),

        ("SW07_OBV_Divergence_Turn", "OBV Rekor 20H saat Harga belum naik tinggi (<8%) + Close>MA10 + Vol>=1.5x | SL -6% / TP +15%",
         lambda f, ro: f["obv_break20"] and -5.0 <= f["ret20"] <= 8.0 and f["c"] > f["sma10"] and f["rvol"] >= 1.5 and f["cmf20"] >= 0.08 and f["tb"] >= 5,
         lambda f: f["cmf20"] * 100 + f["rvol"] * 10 + f["ibs"],
         dict(sl_pct=6.0, tp_pct=15.0, trail_pct=8.0, max_days=20, exit_on_cmf_neg=False)),

        ("SW08_Regime_Bandar_Leader", "Regime IHSG OPEN + 52W High + CMF20>=0.15 + OBV Naik | SL -7% / Trail 10% (30H)",
         lambda f, ro: ro and f["near_52w"] and f["sma50"] > f["sma200"] and f["cmf20"] >= 0.15 and f["obv_up10"] and f["tb"] >= 10,
         lambda f: f["cmf20"] * 100 + f["ret20"] + f["rvol"] * 5,
         dict(sl_pct=7.0, tp_pct=None, trail_pct=10.0, max_days=30, exit_on_cmf_neg=False)),

        ("SW09_ShortSwing5D_Bandar", "Swing Pendek 5H + CMF20>=0.15 + Vol>=2x + Close>MA20 + Regime | SL -4% / TP +10%",
         lambda f, ro: ro and f["c"] > f["sma20"] and f["cmf20"] >= 0.15 and f["rvol"] >= 2.0 and f["ibs"] >= 70 and f["tb"] >= 10,
         lambda f: f["cmf20"] * 100 + f["rvol"] * 12 + f["ibs"],
         dict(sl_pct=4.0, tp_pct=10.0, trail_pct=None, max_days=5, exit_on_cmf_neg=False)),

        ("SW10_Position40D_Whale", "Position 40H + Regime + 52W High + CMF20>=0.10 | SL -8% / Trail 12% (40H)",
         lambda f, ro: ro and f["near_52w"] and f["sma50"] > f["sma200"] and f["cmf20"] >= 0.10 and f["tb"] >= 10,
         lambda f: f["ret20"] + f["cmf20"] * 80 + f["rvol"] * 5,
         dict(sl_pct=8.0, tp_pct=None, trail_pct=12.0, max_days=40, exit_on_cmf_neg=False)),
    ]


def run_window(series, by_date, dates, ihsg_regime, strats, start_d, end_d):
    """Simulate realistic non-overlapping portfolio (max 3 concurrent slots, equal weight) per strategy."""
    w_dates = [d for d in dates if start_d <= d <= end_d]
    out = {}
    for name, desc, flt, rnk, ex_cfg in strats:
        trades = []
        active_until = {}  # tk -> exit_date_idx
        date_to_i = {d: idx for idx, d in enumerate(w_dates)}
        for di, d in enumerate(w_dates):
            # Remove expired positions
            active_until = {tk: ex_di for tk, ex_di in active_until.items() if ex_di > di}
            if len(active_until) >= 3:
                continue
            ro = ihsg_regime.get(d, True)
            cands = [f for f in by_date.get(d, []) if f["tk"] not in active_until and flt(f, ro)]
            if not cands:
                continue
            cands.sort(key=rnk, reverse=True)
            top = cands[0]
            res = simulate_trade(series[top["tk"]], top["idx"], **ex_cfg)
            if res is None:
                continue
            ret_net, hold_d, reason = res
            active_until[top["tk"]] = di + hold_d
            trades.append({"date": d, "tk": top["tk"], "ret": ret_net, "hold": hold_d, "reason": reason})

        n = len(trades)
        if n == 0:
            out[name] = {"n": 0, "wr": 0.0, "avg": 0.0, "cum": 0.0, "pf": 0.0, "avg_hold": 0.0, "last": []}
            continue
        wins = [t["ret"] for t in trades if t["ret"] > 0]
        losses = [t["ret"] for t in trades if t["ret"] <= 0]
        gp = sum(wins)
        gl = abs(sum(losses))
        pf = (gp / gl) if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
        out[name] = {
            "n": n,
            "wr": round(len(wins) / n * 100.0, 1),
            "avg": round(sum(t["ret"] for t in trades) / n, 2),
            "cum": round(sum(t["ret"] for t in trades), 2),
            "pf": round(min(pf, 99.0), 2),
            "avg_hold": round(sum(t["hold"] for t in trades) / n, 1),
            "last": trades[-4:],
        }
    return out


def main():
    stocks, all_dates, ihsg_regime = load_cache()
    series, by_date = precompute(stocks)
    strats = build_strategies()

    res_2m = run_window(series, by_date, all_dates, ihsg_regime, strats, "2026-10-01", "2026-12-02")
    res_2y = run_window(series, by_date, all_dates, ihsg_regime, strats, "2024-12-02", "2026-12-02")

    ts_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA")
    lines = [
        "# Turnamen 10 Strategi NON-BSJP Berbasis Bandarmologi (Swing & Position)",
        "",
        f"- **Waktu Analisis:** `{ts_str}`",
        f"- **Jendela Uji:** 2 Bulan Terakhir (`2026-10-01..2026-12-02`) **dan** Validasi 2 Tahun Penuh (`2024-12-02..2026-12-02`)",
        f"- **Aturan Realistis:** 100% Non-ARA / Fillable, Turnover >= Rp 5M, maks 3 posisi paralel, Hard SL + Trailing Stop / Exit Bandar Distribusi, potong biaya `0.60%` round-trip.",
        "",
        "## 1. Perbandingan Performa (Diurutkan berdasarkan Profit Factor 2 Tahun)",
        "",
        "| Strategi | Deskripsi | **2 Bulan (Okt–Des 2026)** | **2 Tahun (2024–2026)** | Avg Hold |",
        "|---|---|---|---|---:|",
    ]
    ranked = sorted(strats, key=lambda s: (res_2y[s[0]]["pf"], res_2y[s[0]]["cum"]), reverse=True)
    for name, desc, _, _, _ in ranked:
        r2m = res_2m[name]
        r2y = res_2y[name]
        lines.append(
            f"| `{name}` | {desc} | "
            f"{r2m['wr']:.1f}% WR / **{r2m['cum']:+.1f}%** / PF {r2m['pf']:.2f} ({r2m['n']}tr) | "
            f"**{r2y['wr']:.1f}% WR / {r2y['cum']:+.1f}% / PF {r2y['pf']:.2f}** ({r2y['n']}tr) | {r2y['avg_hold']:.1f}h |"
        )

    lines += ["", "## 2. Contoh Trade Terbaru 2 Bulan Terakhir (Top 3 Strategi)", ""]
    for name, _, _, _, _ in ranked[:3]:
        lines.append(f"### `{name}`")
        lines.append("| Tgl Masuk | Saham | Hold | Exit | **Net %** |")
        lines.append("|---|---|---:|---|---:|")
        for t in res_2m[name]["last"]:
            lines.append(f"| {t['date']} | **`{t['tk']}`** | {t['hold']}h | {t['reason']} | **{t['ret']:+.2f}%** |")
        lines.append("")

    md_path = os.path.join(REPORTS_DIR, "bandarmologi_non_bsjp_tournament.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    con = db.get_conn()
    con.execute("""
        INSERT OR REPLACE INTO backtest_experiments (exp_id, created_at, title, summary_json, md_path)
        VALUES (?, ?, ?, ?, ?)
    """, ("bandarmologi_non_bsjp_tournament", ts_str, "Turnamen 10 Strategi Non-BSJP Bandarmologi (2M & 2Y)", json.dumps({"2m": res_2m, "2y": res_2y}), md_path))
    con.commit()
    con.close()

    print("=== TURNAMEN 10 STRATEGI NON-BSJP BANDARMOLOGI (2M vs 2Y) ===")
    for name, _, _, _, _ in ranked:
        r2m, r2y = res_2m[name], res_2y[name]
        print(
            f"{name:26s} | 2M: {r2m['wr']:4.1f}% WR {r2m['cum']:+6.1f}% PF {r2m['pf']:5.2f} ({r2m['n']:2d}tr) "
            f"| 2Y: {r2y['wr']:4.1f}% WR {r2y['cum']:+7.1f}% avg {r2y['avg']:+5.2f}% PF {r2y['pf']:5.2f} ({r2y['n']:3d}tr, {r2y['avg_hold']:4.1f}h)"
        )
    print(f"SAVED: {md_path} + quant_100.db")


if __name__ == "__main__":
    main()
