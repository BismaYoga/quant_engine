#!/usr/bin/env python3
"""
quant_engine/backtest_10_metode_65plus.py
Strict Zero-Lookahead Day-by-Day Backtest (2023-01-01 s/d 2026-12-02)
untuk seluruh 10 metode akurasi >= 65% yang masuk rekomendasi email di bsjp_screener.py:
  - 9 Metode BSJP (Exit Open T+1, fee 0.60%, evaluasi Top-1 dan Top-3 sesuai email)
  - 1 Metode Non-BSJP Swing Institusi KSEI (data resmi KSEI 2026, lag T+3, TP +8% / SL -8%, maks 3 saham/rilis)

Semua hasil disimpan ke quant_100.db (backtest_experiments) DAN reports/backtest_10_metode_65plus_2023_2026.md.
"""

import json
import os
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_5Y_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_5y.json")
KSEI_DB_PATH = "/root/.local/share/idx/ownership.sqlite"
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import bsjp_screener as bs

WITA = timezone(timedelta(hours=8))
FEE_PCT = 0.60
START_DATE = "2023-01-01"
END_DATE = "2026-12-02"


def compute_metrics(rets: list) -> dict:
    n = len(rets)
    if n == 0:
        return {"n": 0, "wr_net": 0.0, "wr_gross": 0.0, "avg_net": 0.0, "cum_net": 0.0, "pf": 0.0, "max_dd": 0.0}
    wins_net = sum(1 for r in rets if r["net"] > 0)
    wins_gross = sum(1 for r in rets if r["gross"] > 0)
    gp = sum(r["net"] for r in rets if r["net"] > 0)
    gl = abs(sum(r["net"] for r in rets if r["net"] < 0))
    pf = gp / gl if gl > 1e-9 else (99.99 if gp > 0 else 0.0)
    cum = 0.0
    peak = 0.0
    max_dd = 0.0
    for r in rets:
        cum += r["net"]
        if cum > peak:
            peak = cum
        dd = cum - peak
        if dd < max_dd:
            max_dd = dd
    return {
        "n": n,
        "wr_net": round(wins_net / n * 100.0, 2),
        "wr_gross": round(wins_gross / n * 100.0, 2),
        "avg_net": round(sum(r["net"] for r in rets) / n, 2),
        "cum_net": round(cum, 2),
        "pf": round(min(pf, 99.99), 2),
        "max_dd": round(max_dd, 2),
    }


def build_ihsg_regime(macro_data: dict) -> dict:
    """Bangun IHSG Regime Gate zero-lookahead (hanya pakai Close <= tanggal t)."""
    ihsg_raw = None
    for k in ("IHSG", "^JKSE", "JKSE"):
        if k in macro_data and macro_data[k]:
            ihsg_raw = macro_data[k]
            break
    reg = {}
    if not ihsg_raw:
        return reg
    if isinstance(ihsg_raw, dict):
        items = sorted((d, float(c)) for d, c in ihsg_raw.items() if c is not None)
    else:
        items = [(b["date"], float(b["c"])) for b in ihsg_raw if "date" in b and "c" in b]
    closes = []
    for d, c in items:
        closes.append(c)
        if len(closes) >= 20:
            sma20 = sum(closes[-20:]) / 20.0
            reg[d] = c >= sma20 * 0.995
        else:
            reg[d] = True
    return reg


def run_ksei_swing_backtest(stocks: dict) -> dict:
    """Zero-lookahead backtest Swing Institusi KSEI (data resmi KSEI 2026, lag T+3, Top 3/rilis, TP +8% / SL -8%)."""
    if not os.path.exists(KSEI_DB_PATH):
        return {"n": 0, "wr_net": 0.0, "wr_gross": 0.0, "avg_net": 0.0, "cum_net": 0.0, "pf": 0.0, "max_dd": 0.0, "period": "N/A"}

    con = sqlite3.connect(KSEI_DB_PATH)
    rels = con.execute("SELECT id, as_of FROM releases ORDER BY as_of ASC").fetchall()
    # Build holdings map per release
    rel_inst = {}
    for rid, asof in rels:
        m = defaultdict(float)
        for sym, itype, pct in con.execute("SELECT symbol, investor_type, pct FROM holdings WHERE release_id=?", (rid,)):
            if (itype or "").upper() in bs.KSEI_INST_TYPES:
                m[sym] += float(pct or 0.0)
        rel_inst[asof] = m
    con.close()

    # Pre-index stock bars by date
    tk_bars = {}
    for tk, info in stocks.items():
        bars = info.get("bars", [])
        if bars:
            tk_bars[tk] = bars

    trades = []
    asofs = [r[1] for r in rels]
    for idx in range(1, len(asofs)):
        prev_asof = asofs[idx - 1]
        cur_asof = asofs[idx]
        # Only evaluate releases that still have forward bars (exclude final snapshot if no future bars)
        cands = []
        for tk, bars in tk_bars.items():
            d_inst = rel_inst[cur_asof].get(tk, 0.0) - rel_inst[prev_asof].get(tk, 0.0)
            if d_inst < 0.3:
                continue
            # Find first trading bar >= cur_asof + 3 trading days (T+3 lag zero lookahead)
            pos = None
            for i, b in enumerate(bars):
                if b["date"] > cur_asof:
                    pos = i + 2  # T+3 trading days after month-end as_of
                    break
            if pos is None or pos < 20 or pos >= len(bars) - 1:
                continue
            b_ent = bars[pos]
            c_ent = float(b_ent["c"])
            tb = c_ent * float(b_ent["v"]) / 1e9
            sma20 = sum(float(bars[j]["c"]) for j in range(pos - 19, pos + 1)) / 20.0
            if c_ent <= sma20 or tb < 10.0:
                continue
            cands.append((d_inst, tk, pos, c_ent, b_ent["date"]))
        cands.sort(reverse=True)
        for d_inst, tk, pos, c_ent, ent_date in cands[:3]:
            bars = tk_bars[tk]
            tp_p = c_ent * 1.08
            sl_p = c_ent * 0.92
            exit_p = float(bars[min(pos + 25, len(bars) - 1)]["c"])
            for k in range(pos + 1, min(pos + 26, len(bars))):
                bh = float(bars[k]["h"])
                bl = float(bars[k]["l"])
                bo = float(bars[k]["o"])
                if bo <= sl_p:
                    exit_p = bo
                    break
                if bo >= tp_p:
                    exit_p = bo
                    break
                # Conservative: if both touched same day, assume SL first
                if bl <= sl_p:
                    exit_p = sl_p
                    break
                if bh >= tp_p:
                    exit_p = tp_p
                    break
            gross = (exit_p - c_ent) / c_ent * 100.0
            net = gross - FEE_PCT
            trades.append({"date": ent_date, "ticker": tk, "gross": gross, "net": net})

    m = compute_metrics(trades)
    m["period"] = f"{asofs[1]} s/d {asofs[-1]} (KSEI resmi, lag T+3)"
    return m


def main():
    print("Memuat cache 5 tahun (626 saham BEI, 2021-2026)...")
    raw = json.load(open(CACHE_5Y_PATH, encoding="utf-8"))
    stocks = raw.get("stocks", {})
    ihsg_reg = build_ihsg_regime(raw.get("macro", {}))
    print(f"Loaded {len(stocks)} stocks | IHSG regime dates: {len(ihsg_reg)}")

    # Precompute strictly causal (<= day i) features per date, and store T+1 Open exit strictly from bar i+1
    by_date = defaultdict(list)
    for tk, info in stocks.items():
        bars = info.get("bars", [])
        n = len(bars)
        if n < 60:
            continue
        opens = [float(b["o"]) for b in bars]
        highs = [float(b["h"]) for b in bars]
        lows = [float(b["l"]) for b in bars]
        closes = [float(b["c"]) for b in bars]
        vols = [float(b["v"]) for b in bars]
        dates = [b["date"] for b in bars]

        # Causal prefix sums for O(1) volume & CMF20
        pv = [0.0] * (n + 1)
        pmfv = [0.0] * (n + 1)
        for i in range(n):
            h, l, c, v = highs[i], lows[i], closes[i], vols[i]
            mfm = ((c - l) - (h - c)) / max(1e-6, h - l)
            pv[i + 1] = pv[i] + v
            pmfv[i + 1] = pmfv[i] + mfm * v

        for i in range(25, n - 1):
            d = dates[i]
            if d < START_DATE or d > END_DATE:
                continue
            c, o, h, l, v = closes[i], opens[i], highs[i], lows[i], vols[i]
            pc = closes[i - 1]
            if c < 50.0 or pc <= 0:
                continue
            tb = c * v / 1e9
            if tb < 5.0:
                continue
            next_o = opens[i + 1]
            if next_o <= 0 or dates[i + 1] <= d:
                continue

            chg = (c - pc) / pc * 100.0
            gap = (o - pc) / pc * 100.0
            hold = c >= o
            ibs = (c - l) / max(1e-6, h - l) * 100.0
            avg_v20 = (pv[i] - pv[i - 20]) / 20.0
            rvol = v / max(1.0, avg_v20)
            cmf20 = (pmfv[i + 1] - pmfv[i - 19]) / max(1.0, pv[i + 1] - pv[i - 19])

            gross_t1 = (next_o - c) / c * 100.0
            net_t1 = gross_t1 - FEE_PCT

            by_date[d].append((tk, {
                "c": c, "o": o, "h": h, "l": l, "chg": chg, "gap": gap, "hold": hold,
                "ibs": ibs, "rvol": rvol, "tb": tb, "fill": bs.is_fillable_non_ara(c, chg),
                "cmf20": cmf20,
                # Strictly used ONLY AFTER selection on day d:
                "_gross_t1": gross_t1, "_net_t1": net_t1, "_next_date": dates[i + 1],
            }))

    all_dates = sorted(by_date.keys())
    print(f"Total hari bursa disimulasikan (zero-lookahead): {len(all_dates)} hari ({all_dates[0]} s/d {all_dates[-1]})")

    # Get all 9 Grup A (>=65% WR) BSJP methods directly from bsjp_screener.py
    methods_a = [m for m in bs.build_methods() if m[1] == "A_65PLUS"]

    results = {}
    for name, tier, bt_wr, bt_note, is_gated, horizon, ffn, rfn in methods_a:
        top1_trades = []
        top3_daily = []   # equal-weight portfolio of up to 3 picks per day
        top3_all = []     # all individual picks (rank 1..3)
        by_year_t1 = defaultdict(list)
        by_year_t3 = defaultdict(list)

        for d in all_dates:
            ro = ihsg_reg.get(d, True)
            if is_gated and not ro:
                continue
            # Selection strictly uses day d features ONLY
            hits = [x for x in by_date[d] if ffn(x[1], ro)]
            if not hits:
                continue
            hits.sort(key=lambda x: rfn(x[1]), reverse=True)
            chosen = hits[:3]

            # Reveal next-day Open T+1 result strictly AFTER selection
            yr = d[:4]
            tk1, f1 = chosen[0]
            rec1 = {"date": d, "next_date": f1["_next_date"], "ticker": tk1, "gross": f1["_gross_t1"], "net": f1["_net_t1"]}
            top1_trades.append(rec1)
            by_year_t1[yr].append(rec1)

            avg_g = sum(x[1]["_gross_t1"] for x in chosen) / len(chosen)
            avg_n = sum(x[1]["_net_t1"] for x in chosen) / len(chosen)
            rec_port = {"date": d, "n_picks": len(chosen), "gross": avg_g, "net": avg_n}
            top3_daily.append(rec_port)
            by_year_t3[yr].append(rec_port)

            for tkx, fx in chosen:
                top3_all.append({"date": d, "ticker": tkx, "gross": fx["_gross_t1"], "net": fx["_net_t1"]})

        results[name] = {
            "friendly": bs.FRIENDLY_STRATEGY_NAMES.get(name, name),
            "top1": compute_metrics(top1_trades),
            "top3_port": compute_metrics(top3_daily),
            "top3_all": compute_metrics(top3_all),
            "years_t1": {yr: compute_metrics(by_year_t1[yr]) for yr in ("2023", "2024", "2025", "2026")},
            "years_t3": {yr: compute_metrics(by_year_t3[yr]) for yr in ("2023", "2024", "2025", "2026")},
        }

    # Method #10: KSEI Institutional Swing
    ksei_res = run_ksei_swing_backtest(stocks)

    # Sort BSJP methods by Top-3 Portfolio WR Net descending
    sorted_bsjp = sorted(results.items(), key=lambda kv: (kv[1]["top1"]["wr_net"], kv[1]["top1"]["pf"]), reverse=True)

    # Print summary table to stdout
    print("\n=== HASIL BACKTEST ZERO-LOOKAHEAD 2023-2026 (9 METODE BSJP + 1 SWING KSEI) ===")
    print(f"{'Metode':28s} | {'T1 Tr':>5s} {'T1 WR%':>7s} {'T1 PF':>6s} {'T1 Cum%':>8s} | {'T3 Hari':>7s} {'T3 WR%':>7s} {'T3 PF':>6s} | {'2023':>6s} {'2024':>6s} {'2025':>6s} {'2026':>6s}")
    print("-" * 125)
    for name, r in sorted_bsjp:
        t1, t3 = r["top1"], r["top3_port"]
        y = r["years_t1"]
        y_str = " ".join(f"{y[yr]['wr_net']:5.1f}%" if y[yr]["n"] > 0 else "   -  " for yr in ("2023", "2024", "2025", "2026"))
        print(f"{name:28s} | {t1['n']:5d} {t1['wr_net']:6.1f}% {t1['pf']:6.2f} {t1['cum_net']:+7.1f}% | {t3['n']:7d} {t3['wr_net']:6.1f}% {t3['pf']:6.2f} | {y_str}")
    print(f"{'KSEI_Swing_TP8_SL8 (2026)':28s} | {ksei_res['n']:5d} {ksei_res['wr_net']:6.1f}% {ksei_res['pf']:6.2f} {ksei_res['cum_net']:+7.1f}% | (Non-BSJP 2-4 Minggu, maks 3 saham/rilis)")

    # Build Markdown report
    now_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M WITA")
    lines = [
        "# Backtest Zero-Lookahead 2023–2026: Seluruh 10 Metode Akurasi ≥ 65%",
        "",
        f"- **Tanggal Uji:** `{now_str}`",
        f"- **Rentang Uji BSJP:** `{all_dates[0]}` s/d `{all_dates[-1]}` (`{len(all_dates)}` hari bursa, **4 tahun penuh**: 2023, 2024, 2025, 2026)",
        f"- **Semesta Saham:** `{len(stocks)}` emiten BEI (`backtest_ohlcv_cache_5y.json`)",
        f"- **Protokol Zero-Lookahead:** Saringan & ranking pada hari `T` **100% hanya memakai data `<= T`** (Close, Gap, IBS, RVOL20, CMF20, IHSG vs SMA20). Hasil baru dilihat pada **Open hari berikutnya (`T+1`)** dengan potongan biaya transaksi + slippage **`0,60%` round-trip**.",
        "",
        "## 1. Ringkasan 9 Metode BSJP (2023–2026, Exit Open T+1, Fee 0,60%)",
        "",
        "| # | Strategi (Nama Email) | Kode | Trade (Top-1) | **WR Net Top-1** | WR Gross | Avg Net | Cum Net | PF | Max DD | **WR Net Top-3 (Email)** | PF Top-3 |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for idx, (name, r) in enumerate(sorted_bsjp, 1):
        t1, t3 = r["top1"], r["top3_port"]
        lines.append(
            f"| {idx} | **{r['friendly']}** | `{name}` | {t1['n']} | **{t1['wr_net']:.1f}%** | {t1['wr_gross']:.1f}% | "
            f"{t1['avg_net']:+.2f}% | {t1['cum_net']:+.1f}% | {t1['pf']:.2f} | {t1['max_dd']:.1f}% | **{t3['wr_net']:.1f}%** | {t3['pf']:.2f} |"
        )

    lines += [
        "",
        "## 2. Konsistensi Win Rate Net per Tahun (2023 vs 2024 vs 2025 vs 2026 — Top-1)",
        "",
        "| Strategi | 2023 (WR / Tr) | 2024 (WR / Tr) | 2025 (WR / Tr) | 2026 Bear (WR / Tr) | Status 4 Tahun |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for name, r in sorted_bsjp:
        y = r["years_t1"]
        cols = [f"{y[yr]['wr_net']:.1f}% ({y[yr]['n']}tr)" if y[yr]["n"] > 0 else "-" for yr in ("2023", "2024", "2025", "2026")]
        status = "LOLOS >= 65% (4Y)" if r["top1"]["wr_net"] >= 65.0 else (
            "LOLOS >= 65% (Top-3)" if r["top3_port"]["wr_net"] >= 65.0 else "Di bawah 65% di 4Y (kuat di 2026)"
        )
        lines.append(f"| **{r['friendly']}** (`{name}`) | {cols[0]} | {cols[1]} | {cols[2]} | {cols[3]} | {status} |")

    lines += [
        "",
        "## 3. Metode #10 — Pilihan Swing Institusi KSEI (Non-BSJP • TP +8% / SL -8%)",
        "",
        f"- **Periode Data Resmi KSEI (`>1%`):** `{ksei_res['period']}` *(data resmi KSEI tersedia mulai Feb 2026; belum ada arsip 2023–2025 di snapshot gratis)*.",
        f"- **Aturan Zero-Lookahead:** Hanya masuk **T+3 hari bursa setelah tanggal rilis akhir bulan**, maks **3 saham teratas** per rilis (`Δ Institusi >= +0,3%`, `Harga > MA20`, `Likuiditas >= Rp 10M`), `TP +8% / SL -8%`, maks 25 hari bursa, fee `0,60%`.",
        f"- **Hasil Aktual 2026:** `{ksei_res['n']}` trade | **WR Net `{ksei_res['wr_net']:.1f}%`** (WR Gross `{ksei_res['wr_gross']:.1f}%`) | Avg `{ksei_res['avg_net']:+.2f}%` | Cum **`{ksei_res['cum_net']:+.1f}%`** | PF **`{ksei_res['pf']:.2f}`** | Max DD `{ksei_res['max_dd']:.1f}%`.",
        "",
    ]

    md_path = os.path.join(REPORTS_DIR, "backtest_10_metode_65plus_2023_2026.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # Save to quant_100.db
    con = db.get_conn()
    con.execute("""
        CREATE TABLE IF NOT EXISTS backtest_experiments (
            exp_id TEXT PRIMARY KEY,
            title TEXT,
            created_at TEXT,
            summary_json TEXT,
            md_path TEXT
        )
    """)
    payload = {
        "period": f"{all_dates[0]}..{all_dates[-1]}",
        "trading_days": len(all_dates),
        "stocks": len(stocks),
        "fee_pct": FEE_PCT,
        "bsjp_methods": results,
        "ksei_swing": ksei_res,
    }
    con.execute("""
        INSERT OR REPLACE INTO backtest_experiments (exp_id, title, created_at, summary_json, md_path)
        VALUES (?, ?, ?, ?, ?)
    """, (
        "backtest_10_metode_65plus_2023_2026",
        "Zero-Lookahead 2023-2026 Backtest: 10 Metode >=65% WR",
        now_str,
        json.dumps(payload),
        md_path,
    ))
    con.commit()
    con.close()
    print(f"\nSaved to quant_100.db (exp_id=backtest_10_metode_65plus_2023_2026) & {md_path}")


if __name__ == "__main__":
    main()
