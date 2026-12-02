#!/usr/bin/env python3
"""
quant_engine/ksei_inst_backtest.py
Uji Zero-Lookahead 10 Strategi Institusi berbasis Register Resmi KSEI (>1%)
pada 9 bulan data resmi KSEI (Feb - Nov 2026) + 626 saham BEI likuid.
Entry dilakukan ketat T+3 hari bursa SETELAH tanggal as_of KSEI (mengakomodasi lag publikasi BEI).
Menguji 3 mode keluar: Hold 10H, Hold 20H (~1 Bulan), dan SL -8% / Trail 12% (25H), semua potong biaya 0.60%.
Juga menampilkan kandidat LIVE Desember 2026 dari rilis KSEI terbaru (30 Okt -> 30 Nov 2026).
"""

import json
import os
import sqlite3
import sys
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_2Y = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_2y.json")
KSEI_DB = "/root/.local/share/idx/ownership.sqlite"
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db

WITA = timezone(timedelta(hours=8))
FEE_PCT = 0.60

INST_TYPES = {
    "MUTUAL FUNDS", "PENSION FUNDS", "INSURANCE", "SOVEREIGN WEALTH FUND",
    "HEDGE FUND", "INVESTMENT ADVISORS", "INVESTMENT MANAGER", "PRIVATE BANK",
    "BANK", "TRUSTEE BANK", "FINANCIAL INSTITUTIONAL", "EXCHANGE TRADED FUNDS",
    "PRIVATE EQUITY", "VENTURE CAPITAL", "SECURITIES COMPANY", "BROKERAGE FIRMS",
}


def load_prices():
    cache = json.load(open(CACHE_2Y, encoding="utf-8"))
    stocks = {}
    all_dates = set()
    for tk, info in cache.get("stocks", {}).items():
        bars = info.get("bars", [])
        if len(bars) < 60:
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
    return stocks, sorted(all_dates)


def load_ksei_snapshots():
    con = sqlite3.connect(KSEI_DB)
    rels = con.execute("SELECT id, as_of FROM releases ORDER BY as_of ASC").fetchall()
    # per release_id -> symbol -> metrics
    snaps = {}
    for rid, as_of in rels:
        rows = con.execute("""
            SELECT symbol, entity_id, investor_type, local_foreign, pct
            FROM holdings WHERE release_id = ?
        """, (rid,)).fetchall()
        by_sym = {}
        for sym, eid, itype, lf, pct in rows:
            s = by_sym.setdefault(sym, {
                "total_pct": 0.0, "inst_pct": 0.0, "foreign_pct": 0.0,
                "inst_eids": set(), "foreign_eids": set(), "all_eids": set(),
            })
            p = float(pct or 0.0)
            s["total_pct"] += p
            s["all_eids"].add(eid)
            if (itype or "").upper() in INST_TYPES:
                s["inst_pct"] += p
                s["inst_eids"].add(eid)
            if (lf or "").upper() == "A":
                s["foreign_pct"] += p
                s["foreign_eids"].add(eid)
        snaps[as_of] = by_sym
    con.close()
    return [as_of for _, as_of in rels], snaps


def get_stock_state_on_date(bars: list, target_date: str):
    """Return index & technical snapshot strictly on or before target_date (exact match preferred)."""
    idx = None
    for i, b in enumerate(bars):
        if b["date"] >= target_date:
            idx = i
            break
    if idx is None or idx < 50:
        return None
    c = bars[idx]["c"]
    if c < 50.0:
        return None
    w20 = bars[idx - 19:idx + 1]
    w50 = bars[idx - 49:idx + 1]
    sma20 = sum(b["c"] for b in w20) / 20.0
    sma50 = sum(b["c"] for b in w50) / 50.0
    avg_tb20 = sum(b["c"] * b["v"] for b in w20) / 20.0 / 1e9
    # CMF20
    mfv_sum = 0.0
    v_sum = 0.0
    for b in w20:
        mfm = ((b["c"] - b["l"]) - (b["h"] - b["c"])) / max(1e-6, b["h"] - b["l"])
        mfv_sum += mfm * b["v"]
        v_sum += b["v"]
    cmf20 = mfv_sum / max(1.0, v_sum)
    ret20 = (c - bars[idx - 20]["c"]) / max(1e-6, bars[idx - 20]["c"]) * 100.0
    return {
        "idx": idx, "date": bars[idx]["date"], "c": c,
        "sma20": sma20, "sma50": sma50, "avg_tb20": avg_tb20,
        "cmf20": cmf20, "ret20": ret20,
    }


def sim_exits(bars: list, idx: int):
    """Compute realistic net returns for 10D, 20D, and SL -8% / Trail 12% (max 25D)."""
    n = len(bars)
    entry = bars[idx]["c"]
    r10 = ((bars[idx + 10]["c"] - entry) / entry * 100.0 - FEE_PCT) if idx + 10 < n else None
    r20 = ((bars[idx + 20]["c"] - entry) / entry * 100.0 - FEE_PCT) if idx + 20 < n else None
    # Trailing stop / SL simulation
    r_tr = None
    if idx + 1 < n:
        sl_p = entry * 0.92
        peak = entry
        last_j = min(n - 1, idx + 25)
        for j in range(idx + 1, last_j + 1):
            b = bars[j]
            if b["o"] <= sl_p:
                r_tr = (b["o"] - entry) / entry * 100.0 - FEE_PCT
                break
            if b["l"] <= sl_p:
                r_tr = -8.0 - FEE_PCT
                break
            if peak > entry:
                tr_p = peak * 0.88
                if b["o"] <= tr_p:
                    r_tr = (b["o"] - entry) / entry * 100.0 - FEE_PCT
                    break
                if b["l"] <= tr_p:
                    r_tr = (tr_p - entry) / entry * 100.0 - FEE_PCT
                    break
            if b["h"] > peak:
                peak = b["h"]
        if r_tr is None:
            r_tr = (bars[last_j]["c"] - entry) / entry * 100.0 - FEE_PCT
    return r10, r20, r_tr


def stats(vals: list):
    if not vals:
        return {"n": 0, "wr": 0.0, "avg": 0.0, "cum": 0.0, "pf": 0.0}
    n = len(vals)
    wins = [v for v in vals if v > 0]
    losses = [v for v in vals if v <= 0]
    gp = sum(wins)
    gl = abs(sum(losses))
    pf = (gp / gl) if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
    return {
        "n": n, "wr": round(len(wins) / n * 100.0, 1),
        "avg": round(sum(vals) / n, 2), "cum": round(sum(vals), 2),
        "pf": round(min(pf, 99.0), 2),
    }


def main():
    stocks, all_dates = load_prices()
    rel_dates, snaps = load_ksei_snapshots()

    # Build monthly feature records for release index k >= 1 (comparing k vs k-1, and k-1 vs k-2 for 2M streak)
    monthly_cands = {}
    for k in range(1, len(rel_dates)):
        cur_d = rel_dates[k]
        prev_d = rel_dates[k - 1]
        prev2_d = rel_dates[k - 2] if k >= 2 else None

        # Entry date: strictly 3 trading days AFTER cur_d (realistic KSEI publication lag)
        after = [d for d in all_dates if d > cur_d]
        entry_d = after[2] if len(after) >= 3 else (after[-1] if after else all_dates[-1])

        cands = []
        for tk, bars in stocks.items():
            st = get_stock_state_on_date(bars, entry_d)
            if not st or st["avg_tb20"] < 5.0:
                continue
            cur = snaps[cur_d].get(tk)
            prv = snaps[prev_d].get(tk)
            if not cur or not prv:
                continue
            d_inst = cur["inst_pct"] - prv["inst_pct"]
            d_for = cur["foreign_pct"] - prv["foreign_pct"]
            d_tot = cur["total_pct"] - prv["total_pct"]
            new_inst = len(cur["inst_eids"] - prv["inst_eids"])
            new_for = len(cur["foreign_eids"] - prv["foreign_eids"])

            d_inst_prev = 0.0
            d_for_prev = 0.0
            if prev2_d and snaps[prev2_d].get(tk):
                p2 = snaps[prev2_d][tk]
                d_inst_prev = prv["inst_pct"] - p2["inst_pct"]
                d_for_prev = prv["foreign_pct"] - p2["foreign_pct"]

            r10, r20, r_tr = sim_exits(bars, st["idx"])
            cands.append({
                "tk": tk, "rel_date": cur_d, "entry_date": st["date"], "c": st["c"],
                "avg_tb20": st["avg_tb20"], "cmf20": st["cmf20"], "ret20": st["ret20"],
                "above_ma20": st["c"] > st["sma20"], "above_ma50": st["c"] > st["sma50"],
                "inst_pct": cur["inst_pct"], "foreign_pct": cur["foreign_pct"], "total_pct": cur["total_pct"],
                "d_inst": d_inst, "d_for": d_for, "d_tot": d_tot,
                "d_inst_2m": (d_inst >= 0.2 and d_inst_prev >= 0.2),
                "d_for_2m": (d_for >= 0.2 and d_for_prev >= 0.2),
                "new_inst": new_inst, "new_for": new_for,
                "r10": r10, "r20": r20, "r_tr": r_tr,
            })
        monthly_cands[cur_d] = cands

    strategies = [
        ("K01_Inst_Inflow_Pure", "Porsi Institusi KSEI naik >= +0.5% (murni KSEI)",
         lambda f: f["d_inst"] >= 0.5, lambda f: f["d_inst"]),
        ("K02_Foreign_Inflow_Pure", "Porsi Asing KSEI naik >= +0.5% (murni KSEI)",
         lambda f: f["d_for"] >= 0.5, lambda f: f["d_for"]),
        ("K03_New_Inst_Entry", "Ada >=1 Institusi BARU masuk >1% + total inst naik",
         lambda f: f["new_inst"] >= 1 and f["d_inst"] > 0.2, lambda f: f["new_inst"] * 5 + f["d_inst"]),
        ("K04_Inst_Plus_Uptrend", "Institusi KSEI naik >= +0.3% + Harga > MA20",
         lambda f: f["d_inst"] >= 0.3 and f["above_ma20"], lambda f: f["d_inst"] * 2 + f["ret20"] * 0.2),
        ("K05_Foreign_Plus_Uptrend", "Asing KSEI naik >= +0.3% + Harga > MA20",
         lambda f: f["d_for"] >= 0.3 and f["above_ma20"], lambda f: f["d_for"] * 2 + f["ret20"] * 0.2),
        ("K06_Inst_CMF_Uptrend", "Institusi KSEI naik >= +0.2% + CMF20 > 0 + Harga > MA20",
         lambda f: f["d_inst"] >= 0.2 and f["cmf20"] > 0.0 and f["above_ma20"], lambda f: f["d_inst"] * 2 + f["cmf20"] * 10),
        ("K07_Inst_2M_Streak", "Institusi KSEI akumulasi 2 bulan BERTURUT-TURUT",
         lambda f: f["d_inst_2m"], lambda f: f["d_inst"]),
        ("K08_Foreign_2M_Streak", "Asing KSEI akumulasi 2 bulan BERTURUT-TURUT + Harga > MA20",
         lambda f: f["d_for_2m"] and f["above_ma20"], lambda f: f["d_for"]),
        ("K09_NewInst_MA50_CMF", "Institusi Baru >1% + Harga > MA50 + CMF20 > 0",
         lambda f: f["new_inst"] >= 1 and f["d_inst"] > 0 and f["above_ma50"] and f["cmf20"] > 0, lambda f: f["d_inst"] * 2 + f["cmf20"] * 10),
        ("K10_Whale_Absorb_Retail", "Total Pemegang >1% naik >= +1.0% (serap ritel <1%) + Harga > MA20 + CMF20 > 0",
         lambda f: f["d_tot"] >= 1.0 and f["above_ma20"] and f["cmf20"] > 0.0, lambda f: f["d_tot"] + f["cmf20"] * 10),
    ]

    # Backtest releases Mar..Oct 2026 (where forward returns exist); Nov 2026 is LIVE for Dec!
    bt_rels = [d for d in rel_dates[1:] if d < "2026-11-30"]
    live_rel = rel_dates[-1]  # 2026-11-30

    results = []
    live_picks = {}
    for name, desc, flt, rnk in strategies:
        v10, v20, vtr = [], [], []
        trade_log = []
        for rd in bt_rels:
            cands = [f for f in monthly_cands[rd] if flt(f)]
            cands.sort(key=rnk, reverse=True)
            for pick in cands[:3]:  # Top-3 equal weight per monthly release
                if pick["r10"] is not None:
                    v10.append(pick["r10"])
                if pick["r20"] is not None:
                    v20.append(pick["r20"])
                if pick["r_tr"] is not None:
                    vtr.append(pick["r_tr"])
                trade_log.append(pick)
        results.append({
            "name": name, "desc": desc,
            "s10": stats(v10), "s20": stats(v20), "str": stats(vtr),
            "sample": trade_log[-5:],
        })
        # Live Dec 2026 picks from 2026-11-30 release
        lc = [f for f in monthly_cands.get(live_rel, []) if flt(f)]
        lc.sort(key=rnk, reverse=True)
        live_picks[name] = lc[:5]

    results.sort(key=lambda x: (x["s20"]["wr"], x["s20"]["pf"], x["s20"]["cum"]), reverse=True)

    ts_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA")
    lines = [
        "# Backtest 10 Strategi Institusi Resmi KSEI (Mar – Nov 2026, Zero-Lookahead)",
        "",
        f"- **Waktu Analisis:** `{ts_str}`",
        f"- **Sumber Data Resmi:** Register KSEI `>1%` (`10` bulan: `2026-02-27` s/d `2026-11-30`, `943` emiten)",
        f"- **Periode Backtest:** `8` rilis bulanan (`Mar – Okt 2026`), Top-3 saham/bulan, entry ketat **T+3 hari bursa setelah tanggal rilis** (mengakomodasi lag publikasi), potong biaya `0.60%` round-trip.",
        f"- **Kandidat Live Desember 2026:** Dihitung dari rilis terbaru `2026-10-30 -> 2026-11-30`.",
        "",
        "## 1. Perbandingan 10 Strategi Institusi KSEI (Diurutkan berdasarkan Win Rate 20 Hari / 1 Bulan)",
        "",
        "| Strategi | Deskripsi | **Hold 10H (2 Mgg)** | **Hold 20H (1 Bln)** | **SL -8% / Trail 12%** |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        s10, s20, str_ = r["s10"], r["s20"], r["str"]
        lines.append(
            f"| `{r['name']}` | {r['desc']} | "
            f"{s10['wr']:.1f}% WR / {s10['avg']:+.2f}% / PF {s10['pf']:.2f} ({s10['n']}tr) | "
            f"**{s20['wr']:.1f}% WR / {s20['avg']:+.2f}% / Cum {s20['cum']:+.1f}% / PF {s20['pf']:.2f}** ({s20['n']}tr) | "
            f"{str_['wr']:.1f}% WR / {str_['avg']:+.2f}% / PF {str_['pf']:.2f} |"
        )

    lines += ["", f"## 2. Kandidat LIVE Desember 2026 (Rilis KSEI `30 Okt -> 30 Nov 2026`, Top 3 Metode Terbaik)", ""]
    for r in results[:3]:
        nm = r["name"]
        lines.append(f"### `{nm}` (Backtest 20H: {r['s20']['wr']:.1f}% WR, Avg {r['s20']['avg']:+.2f}%, PF {r['s20']['pf']:.2f})")
        lines.append("| Saham | Harga | Δ Institusi | Δ Asing | Δ Total >1% | Inst Baru | CMF20 |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for p in live_picks[nm]:
            lines.append(
                f"| **`{p['tk']}`** | Rp {p['c']:,.0f} | {p['d_inst']:+.2f}% | {p['d_for']:+.2f}% | {p['d_tot']:+.2f}% | {p['new_inst']} | {p['cmf20']:+.2f} |"
            )
        lines.append("")

    md_path = os.path.join(REPORTS_DIR, "ksei_inst_2026_backtest.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    con = db.get_conn()
    con.execute("""
        INSERT OR REPLACE INTO backtest_experiments (exp_id, created_at, title, summary_json, md_path)
        VALUES (?, ?, ?, ?, ?)
    """, ("ksei_inst_2026_backtest", ts_str, "Backtest 10 Strategi Institusi KSEI (Mar-Nov 2026)", json.dumps(results, default=str), md_path))
    con.commit()
    con.close()

    print("=== BACKTEST 10 STRATEGI INSTITUSI KSEI (MAR-NOV 2026, TOP-3/BULAN, NET -0.6%) ===")
    for r in results:
        s10, s20, str_ = r["s10"], r["s20"], r["str"]
        print(
            f"{r['name']:26s} | 10H: {s10['wr']:4.1f}% avg {s10['avg']:+5.2f}% PF {s10['pf']:4.2f} "
            f"| 20H: {s20['wr']:4.1f}% avg {s20['avg']:+6.2f}% cum {s20['cum']:+6.1f}% PF {s20['pf']:5.2f} ({s20['n']:2d}tr) "
            f"| TR: {str_['wr']:4.1f}% avg {str_['avg']:+5.2f}% PF {str_['pf']:4.2f}"
        )
    print("\n=== LIVE TOP PICKS DESEMBER 2026 (TOP 2 METODE) ===")
    for r in results[:2]:
        nm = r["name"]
        pstr = ", ".join(f"{p['tk']}@{p['c']:.0f}(dInst {p['d_inst']:+.2f}%, dFor {p['d_for']:+.2f}%, CMF {p['cmf20']:+.2f})" for p in live_picks[nm][:5])
        print(f"  {nm}: {pstr}")
    print(f"SAVED: {md_path} + quant_100.db")


if __name__ == "__main__":
    main()
