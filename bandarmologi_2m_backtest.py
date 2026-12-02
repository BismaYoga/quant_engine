#!/usr/bin/env python3
"""
quant_engine/bandarmologi_2m_backtest.py
Uji Zero-Lookahead 8 Metode Bandarmologi (Volume-Price / Money-Flow / VSA / Wyckoff Proxy)
pada 2 bulan terakhir (2026-10-01 s/d 2026-12-02) di 626 saham BEI likuid.
Menguji 4 horizon keluar: T+1 Open (BSJP), T+3 Close, T+5 Close, T+10 Close (semua potong biaya 0.60%).
Menyimpan hasil ke quant_100.db dan reports/bandarmologi_2m_2026_10_12.md.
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
START_DATE = "2026-10-01"
END_DATE = "2026-12-02"


def is_fillable_non_ara(c: float, chg: float) -> bool:
    if c <= 200.0:
        return chg <= 25.0
    if c <= 5000.0:
        return chg <= 18.0
    return chg <= 15.0


def load_data():
    cache = json.load(open(CACHE_2Y, encoding="utf-8"))
    stocks = {}
    all_dates = set()
    for tk, info in cache.get("stocks", {}).items():
        bars = info.get("bars", [])
        if len(bars) < 60:
            continue
        # Ensure date string present
        norm = []
        for b in bars:
            d = b.get("date")
            if not d:
                d = datetime.fromtimestamp(b["t"], WITA).strftime("%Y-%m-%d")
            norm.append({
                "date": d, "o": float(b["o"]), "h": float(b["h"]),
                "l": float(b["l"]), "c": float(b["c"]), "v": float(b["v"]),
            })
            all_dates.add(d)
        stocks[tk] = norm
    # IHSG regime from macro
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
        sma20 = sum(w) / len(w)
        ihsg_regime[d] = (c >= sma20 * 0.995)

    sorted_dates = sorted(all_dates)
    return stocks, sorted_dates, ihsg_regime


def precompute_stock_series(stocks: dict):
    """Precompute O(N) bandarmologi volume-price indicators per stock."""
    out = {}
    for tk, bars in stocks.items():
        n = len(bars)
        by_date = {}
        # Precompute Money Flow Multiplier, MFV, OBV, A/D Line
        obv = [0.0] * n
        adl = [0.0] * n
        mfv = [0.0] * n
        vols = [b["v"] for b in bars]
        closes = [b["c"] for b in bars]
        highs = [b["h"] for b in bars]
        lows = [b["l"] for b in bars]
        opens = [b["o"] for b in bars]

        for i in range(n):
            h, l, c, v = highs[i], lows[i], closes[i], vols[i]
            mfm = ((c - l) - (h - c)) / max(1e-6, h - l)
            mfv[i] = mfm * v
            adl[i] = (adl[i - 1] if i > 0 else 0.0) + mfv[i]
            if i == 0:
                obv[i] = 0.0
            else:
                if c > closes[i - 1]:
                    obv[i] = obv[i - 1] + v
                elif c < closes[i - 1]:
                    obv[i] = obv[i - 1] - v
                else:
                    obv[i] = obv[i - 1]

        # Prefix sums for O(1) rolling windows
        pv = [0.0] * (n + 1)
        pmfv = [0.0] * (n + 1)
        for i in range(n):
            pv[i + 1] = pv[i] + vols[i]
            pmfv[i + 1] = pmfv[i] + mfv[i]

        for i in range(25, n):
            d = bars[i]["date"]
            if d < START_DATE or d > END_DATE:
                continue
            c, o, h, l, v = closes[i], opens[i], highs[i], lows[i], vols[i]
            pc = closes[i - 1]
            if c < 50.0 or pc <= 0:
                continue
            tb = c * v / 1e9
            if tb < 5.0:
                continue
            chg = (c - pc) / pc * 100.0
            gap = (o - pc) / pc * 100.0
            rng = (h - l) / max(1e-6, pc) * 100.0
            ibs = (c - l) / max(1e-6, h - l) * 100.0
            avg_v20 = (pv[i] - pv[i - 20]) / 20.0
            avg_v5_prev = (pv[i] - pv[i - 5]) / 5.0
            rvol = v / max(1.0, avg_v20)
            sum_v20_inc = pv[i + 1] - pv[i - 19]
            cmf20 = (pmfv[i + 1] - pmfv[i - 19]) / max(1.0, sum_v20_inc)
            adl_high20 = max(adl[i - 20:i])
            low10_prev = min(lows[i - 10:i])
            ret5 = (c - closes[i - 5]) / max(1e-6, closes[i - 5]) * 100.0
            obv_up5 = obv[i] > obv[i - 5]
            obv_up20 = obv[i] > obv[i - 20]
            # 3-day consecutive green + above-avg vol
            green3 = all(closes[j] >= opens[j] and vols[j] >= avg_v20 for j in (i - 2, i - 1, i))
            # Forward exits (strictly > i)
            ret_t1_open = ((opens[i + 1] - c) / c * 100.0 - FEE_PCT) if i + 1 < n else None
            ret_t3 = ((closes[i + 3] - c) / c * 100.0 - FEE_PCT) if i + 3 < n else None
            ret_t5 = ((closes[i + 5] - c) / c * 100.0 - FEE_PCT) if i + 5 < n else None
            ret_t10 = ((closes[i + 10] - c) / c * 100.0 - FEE_PCT) if i + 10 < n else None

            by_date[d] = {
                "tk": tk, "c": c, "o": o, "h": h, "l": l, "tb": tb,
                "chg": chg, "gap": gap, "rng": rng, "ibs": ibs,
                "rvol": rvol, "avg_v5_ratio": avg_v5_prev / max(1.0, avg_v20),
                "cmf20": cmf20, "adl": adl[i], "adl_break20": adl[i] > adl_high20,
                "spring": (l < low10_prev) and (c >= o) and (c > low10_prev),
                "ret5": ret5, "obv_up5": obv_up5, "obv_up20": obv_up20,
                "green3": green3, "fill": is_fillable_non_ara(c, chg),
                "t1_open": ret_t1_open, "t3": ret_t3, "t5": ret_t5, "t10": ret_t10,
            }
        if by_date:
            out[tk] = by_date
    return out


def build_bandar_methods():
    return [
        (
            "B01_Stealth_Accum",
            "Akumulasi Diam-Diam (Harga tenang <=3%, Vol >=2.5x, IBS >=70%, CMF20 >0)",
            lambda f, ro: f["fill"] and -0.5 <= f["chg"] <= 3.0 and f["rng"] <= 5.0 and f["rvol"] >= 2.5 and f["ibs"] >= 70 and f["cmf20"] > 0.05 and f["tb"] >= 5,
            lambda f: f["cmf20"] * 100 + f["rvol"] * 10 + f["ibs"] * 0.5,
        ),
        (
            "B02_Wyckoff_Spring",
            "Wyckoff Spring / Sapu SL lalu Serap (Jebol Low10, tutup hijau IBS >=75%, Vol >=2x)",
            lambda f, ro: f["fill"] and f["spring"] and f["rvol"] >= 2.0 and f["ibs"] >= 75 and f["tb"] >= 5,
            lambda f: f["rvol"] * 15 + f["ibs"] + f["cmf20"] * 50,
        ),
        (
            "B03_CMF_AD_Breakout",
            "Akumulasi CMF20 >= +0.20 + A/D Breakout 20H + Vol >=2x (Non-ARA)",
            lambda f, ro: f["fill"] and f["cmf20"] >= 0.20 and f["adl_break20"] and f["obv_up20"] and 1.0 <= f["chg"] <= 12.0 and f["rvol"] >= 2.0 and f["ibs"] >= 70 and f["tb"] >= 10,
            lambda f: f["cmf20"] * 120 + f["rvol"] * 10 + f["ibs"],
        ),
        (
            "B04_BigMoney_Footprint",
            "Jejak Uang Besar (Turnover >= Rp 30M, Vol >=3x, IBS >=80%, Non-ARA)",
            lambda f, ro: f["fill"] and f["tb"] >= 30.0 and f["rvol"] >= 3.0 and f["ibs"] >= 80 and f["chg"] >= 2.0 and f["cmf20"] > 0.0,
            lambda f: f["tb"] * 0.3 + f["rvol"] * 12 + f["ibs"] + f["cmf20"] * 60,
        ),
        (
            "B05_VSA_StoppingVol",
            "VSA Stopping Volume di Support (Turun 5H <= -5%, Vol >=2.5x, IBS >=65%)",
            lambda f, ro: f["fill"] and f["ret5"] <= -5.0 and f["rvol"] >= 2.5 and f["ibs"] >= 65 and f["c"] >= f["o"] and f["tb"] >= 5,
            lambda f: f["rvol"] * 12 + f["ibs"] - f["ret5"],
        ),
        (
            "B06_DryUp_Ignition",
            "Volume Kering 5H lalu Bandar Ignition (Vol5 <0.75x -> Hari ini >=3x, IBS >=80%)",
            lambda f, ro: f["fill"] and f["avg_v5_ratio"] <= 0.75 and f["rvol"] >= 3.0 and f["ibs"] >= 80 and f["c"] >= f["o"] and f["tb"] >= 5,
            lambda f: f["rvol"] * 12 + f["ibs"] + f["chg"] * 2,
        ),
        (
            "B07_Hybrid_BSJP_Bandar",
            "Hybrid BSJP Non-ARA + Filter Akumulasi (Regime + CMF20 >0.10 + OBV Naik + Gap>=1.5% + IBS>=85%)",
            lambda f, ro: f["fill"] and ro and f["cmf20"] >= 0.10 and f["obv_up5"] and f["gap"] >= 1.5 and f["c"] >= f["o"] and f["rvol"] >= 2.0 and f["ibs"] >= 85 and f["tb"] >= 5,
            lambda f: f["rvol"] * 10 + f["ibs"] + f["cmf20"] * 80 + f["chg"] * 2,
        ),
        (
            "B08_Markup_3D_Streak",
            "Fase Markup Bandar (3 Hari Hijau Beruntun + Vol Di Atas Rata2 + CMF20 >= 0.15)",
            lambda f, ro: f["fill"] and f["green3"] and f["cmf20"] >= 0.15 and f["ibs"] >= 70 and f["tb"] >= 10,
            lambda f: f["cmf20"] * 100 + f["rvol"] * 10 + f["ibs"],
        ),
    ]


def eval_stats(rets: list):
    if not rets:
        return {"n": 0, "wr": 0.0, "avg": 0.0, "cum": 0.0, "pf": 0.0}
    n = len(rets)
    wins = [r for r in rets if r > 0]
    losses = [r for r in rets if r <= 0]
    wr = len(wins) / n * 100.0
    avg = sum(rets) / n
    cum = sum(rets)
    gp = sum(wins)
    gl = abs(sum(losses))
    pf = (gp / gl) if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
    return {"n": n, "wr": round(wr, 1), "avg": round(avg, 2), "cum": round(cum, 2), "pf": round(min(pf, 99.0), 2)}


def main():
    stocks, all_dates, ihsg_regime = load_data()
    feats_by_tk = precompute_stock_series(stocks)
    test_dates = [d for d in all_dates if START_DATE <= d <= END_DATE]

    # Index by date
    by_date = {d: [] for d in test_dates}
    for tk, dmap in feats_by_tk.items():
        for d, f in dmap.items():
            if d in by_date:
                by_date[d].append(f)

    methods = build_bandar_methods()
    results = []
    sample_trades = {}

    for mname, desc, flt, rnk in methods:
        horizons = {"t1_open": [], "t3": [], "t5": [], "t10": []}
        picks_log = []
        for d in test_dates:
            ro = ihsg_regime.get(d, True)
            cands = [f for f in by_date[d] if flt(f, ro)]
            if not cands:
                continue
            cands.sort(key=rnk, reverse=True)
            top = cands[0]  # Top-1 per day
            for hkey in horizons:
                if top[hkey] is not None:
                    horizons[hkey].append(top[hkey])
            picks_log.append((d, top["tk"], top["c"], top["chg"], top["rvol"], top["cmf20"], top["t1_open"], top["t3"], top["t5"], top["t10"]))

        row = {
            "method": mname,
            "desc": desc,
            "days_active": len(picks_log),
            "t1_open": eval_stats(horizons["t1_open"]),
            "t3": eval_stats(horizons["t3"]),
            "t5": eval_stats(horizons["t5"]),
            "t10": eval_stats(horizons["t10"]),
        }
        results.append(row)
        sample_trades[mname] = picks_log[-6:]

    # Save Markdown Report
    ts_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA")
    lines = [
        "# Uji 8 Metode Bandarmologi (Volume-Price / Money-Flow Proxy) — 2 Bulan Terakhir",
        "",
        f"- **Periode Uji:** `{test_dates[0]}` s/d `{test_dates[-1]}` (`{len(test_dates)}` hari bursa)",
        f"- **Semesta Saham:** `{len(feats_by_tk)}` saham BEI likuid (100% Non-ARA / Fillable, Turnover >= Rp 5M)",
        f"- **Biaya Realistis:** `0.60%` round-trip (fee beli + jual + slippage) — Zero-Lookahead, Top-1 per hari",
        f"- **Catatan Sumber:** Menggunakan *Bandarmologi Volume-Price / Money Flow (CMF20, A/D Line, OBV, VSA, Wyckoff)* karena data historis kode broker IPOT malam ini `HTTP 502` dan sesi Stockbit belum dihubungkan.",
        f"- **Waktu Analisis:** `{ts_str}`",
        "",
        "## 1. Perbandingan 4 Horizon Keluar (T+1 Open vs T+3 vs T+5 vs T+10 Close — Net Setelah Biaya 0.60%)",
        "",
        "| Metode | Aktif | **T+1 Open (BSJP)** WR / Avg / PF | **T+3 Close** WR / Avg / PF | **T+5 Close** WR / Avg / PF | **T+10 Close** WR / Avg / PF |",
        "|---|---:|---|---|---|---|",
    ]
    for r in results:
        t1, t3, t5, t10 = r["t1_open"], r["t3"], r["t5"], r["t10"]
        lines.append(
            f"| `{r['method']}` | {r['days_active']}h | "
            f"**{t1['wr']:.1f}%** / {t1['avg']:+.2f}% / PF {t1['pf']:.2f} ({t1['n']}tr) | "
            f"{t3['wr']:.1f}% / {t3['avg']:+.2f}% / PF {t3['pf']:.2f} ({t3['n']}tr) | "
            f"{t5['wr']:.1f}% / {t5['avg']:+.2f}% / PF {t5['pf']:.2f} ({t5['n']}tr) | "
            f"{t10['wr']:.1f}% / {t10['avg']:+.2f}% / PF {t10['pf']:.2f} ({t10['n']}tr) |"
        )

    lines += ["", "## 2. Rincian Cumulative Net Return (%) per Horizon", "", "| Metode | Deskripsi | Cum T+1 Open | Cum T+3 | Cum T+5 | Cum T+10 |", "|---|---|---:|---:|---:|---:|"]
    for r in results:
        lines.append(f"| `{r['method']}` | {r['desc']} | **{r['t1_open']['cum']:+.2f}%** | {r['t3']['cum']:+.2f}% | {r['t5']['cum']:+.2f}% | {r['t10']['cum']:+.2f}% |")

    lines += ["", "## 3. Contoh Sinyal Terbaru (2 Metode Terbaik)", ""]
    best_by_t1 = sorted(results, key=lambda x: (x["t1_open"]["pf"], x["t1_open"]["cum"]), reverse=True)[:2]
    for br in best_by_t1:
        m = br["method"]
        lines += [f"### `{m}`", "", "| Tanggal | Saham | Close | Chg % | RVOL | CMF20 | T+1 Open Net | T+3 Net | T+5 Net |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        for d, tk, c, chg, rv, cmf, r1, r3, r5, r10 in sample_trades[m]:
            s1 = f"{r1:+.2f}%" if r1 is not None else "PENDING"
            s3 = f"{r3:+.2f}%" if r3 is not None else "PENDING"
            s5 = f"{r5:+.2f}%" if r5 is not None else "PENDING"
            lines.append(f"| {d} | **`{tk}`** | {c:.0f} | {chg:+.1f}% | {rv:.1f}x | {cmf:+.2f} | **{s1}** | {s3} | {s5} |")
        lines.append("")

    md_path = os.path.join(REPORTS_DIR, "bandarmologi_2m_2026_10_12.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # Save to quant_100.db
    con = db.get_conn()
    con.execute("""
        CREATE TABLE IF NOT EXISTS backtest_experiments (
            exp_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            title TEXT NOT NULL,
            summary_json TEXT NOT NULL,
            md_path TEXT
        )
    """)
    con.execute("""
        INSERT OR REPLACE INTO backtest_experiments (exp_id, created_at, title, summary_json, md_path)
        VALUES (?, ?, ?, ?, ?)
    """, ("bandarmologi_2m_2026_10_12", ts_str, "Uji 8 Metode Bandarmologi (Volume-Price Proxy) 2 Bulan Terakhir", json.dumps(results), md_path))
    con.commit()
    con.close()

    # Print clean summary
    print(f"PERIOD: {test_dates[0]} .. {test_dates[-1]} ({len(test_dates)} days, {len(feats_by_tk)} stocks)")
    for r in results:
        t1, t3, t5, t10 = r["t1_open"], r["t3"], r["t5"], r["t10"]
        print(
            f"{r['method']:24s} | T+1O: {t1['wr']:4.1f}% avg {t1['avg']:+5.2f}% cum {t1['cum']:+6.2f}% PF {t1['pf']:5.2f} ({t1['n']:2d}tr) "
            f"| T+3: {t3['wr']:4.1f}% cum {t3['cum']:+6.2f}% PF {t3['pf']:4.2f} "
            f"| T+5: {t5['wr']:4.1f}% cum {t5['cum']:+6.2f}% PF {t5['pf']:4.2f} "
            f"| T+10: {t10['wr']:4.1f}% cum {t10['cum']:+6.2f}% PF {t10['pf']:4.2f}"
        )
    print(f"SAVED: {md_path} + quant_100.db")


if __name__ == "__main__":
    main()
