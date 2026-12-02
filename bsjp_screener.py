#!/usr/bin/env python3
"""
quant_engine/bsjp_screener.py — Live BSJP Screener (16:00 WITA, Sen-Jum)
Menjalankan 3 strategi pemenang Stress Test Net-of-Fee (9 bulan, 919 saham BEI):
  1. S07_HighATR_Momentum_Top2_TP1.5 (75.8% WR, Net PF 6.59, Max DD -6.1%)
  2. S02_GapUpHold_Regime_Top2_TP1.5 (75.9% WR, Peak 91.7% Q2, Max DD -5.8%, Regime-Gated)
  3. S01_GapUpHold_Top2_TP1          (76.2% WR, Net PF 4.33, Max DD -5.5%)
Menyimpan hasil harian ke quant_100.db (tabel bsjp_scans) & reports/bsjp_YYYY-MM-DD.md.
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_976.json")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import macro as macro_mod
import methods_100 as m100
import lab_runner as lr

WITA = timezone(timedelta(hours=8))


def init_bsjp_table():
    con = db.get_conn()
    con.execute("""
        CREATE TABLE IF NOT EXISTS bsjp_scans (
            scan_date TEXT PRIMARY KEY,
            captured_at TEXT NOT NULL,
            ihsg_price REAL,
            ihsg_sma20 REAL,
            global_risk_on REAL,
            regime_open INTEGER,
            picks_json TEXT,
            md_path TEXT
        )
    """)
    con.commit()
    con.close()


def get_liquid_universe(limit: int = 120) -> list:
    """Ambil Top N saham BEI paling likuid dari cache atau daftar emitens."""
    if os.path.exists(CACHE_PATH):
        try:
            cache = json.load(open(CACHE_PATH, encoding="utf-8"))
            liq = []
            for tk, info in cache.get("stocks", {}).items():
                bars = info.get("bars", [])
                if bars:
                    b = bars[-1]
                    liq.append((tk, b["c"] * b["v"]))
            liq.sort(key=lambda x: x[1], reverse=True)
            return [x[0] for x in liq[:limit]]
        except Exception:
            pass
    emitens = json.load(open(m100.EMITENS_PATH, encoding="utf-8"))
    return [e["ticker"].upper().strip() for e in emitens[:limit]]


def fetch_stock_bars(tk: str):
    time.sleep(0.12)
    res = m100.fetch_yahoo(f"{tk}.JK", "3mo", "1d")
    bars, _ = m100.parse_bars(res)
    if len(bars) < 25:
        return None
    return tk, bars


def run_screener(max_stocks: int = 120):
    init_bsjp_table()
    now_dt = datetime.now(WITA)
    scan_date = now_dt.strftime("%Y-%m-%d")
    ts_str = now_dt.strftime("%Y-%m-%d %H:%M:%S WITA")

    # 1. Live Macro & IHSG Regime Gate
    m_snap = macro_mod.collect_macro_sentiment()
    scores = m_snap.get("scores", {})
    global_risk_on = float(scores.get("global_risk_on", 0.0))

    ihsg_res = m100.fetch_yahoo("^JKSE", "2mo", "1d")
    ihsg_bars, _ = m100.parse_bars(ihsg_res)
    ih_closes = [b["c"] for b in ihsg_bars[-20:]] if ihsg_bars else [0.0]
    ihsg_now = ih_closes[-1]
    ihsg_sma20 = sum(ih_closes) / max(1, len(ih_closes))
    regime_open = (ihsg_now >= ihsg_sma20 * 0.995) and (global_risk_on >= -10.0)

    # 2. Scan Top Liquid BEI Universe
    tickers = get_liquid_universe(max_stocks)
    cands = []
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(fetch_stock_bars, tk) for tk in tickers]
        for f in as_completed(futs):
            r = f.result()
            if not r:
                continue
            tk, bars = r
            feat = lr.compute_fast_features(bars)
            if feat:
                cands.append((tk, feat))

    strats = lr.build_highwr_strategies()
    target_strats = [
        ("S07_HighATR_Momentum_Top2_TP1.5", 1.5, -4.0),
        ("S02_GapUpHold_Regime_Top2_TP1.5", 1.5, -4.0),
        ("S01_GapUpHold_Top2_TP1", 1.0, -4.0),
    ]

    picks_out = {}
    for sname, tp_pct, sl_pct in target_strats:
        cfg = strats[sname]
        if cfg.get("regime_gate") and not regime_open:
            picks_out[sname] = {"status": "CASH (Regime Gate CLOSED)", "picks": []}
            continue
        hits = [x for x in cands if cfg["filter_fn"](x[1], scores)]
        hits.sort(key=lambda x: cfg["rank_fn"](x[1], scores), reverse=True)
        top = []
        for tk, f in hits[:3]:
            ent = round(f["c"], 2)
            top.append({
                "ticker": tk,
                "entry": ent,
                "tp_price": round(ent * (1 + tp_pct / 100.0), 1),
                "sl_price": round(ent * (1 + sl_pct / 100.0), 1),
                "gap_pct": round(f["gap_pct"], 2),
                "chg_pct": round(f["chg"], 2),
                "rvol": round(f["rvol"], 2),
                "turnover_b": round(f["turnover_b"], 1),
            })
        picks_out[sname] = {"status": f"ACTIVE ({len(hits)} lolos, ambil Top 2)", "picks": top}

    # 3. Save Markdown Report
    gate_label = "OPEN (RISK-ON)" if regime_open else "CLOSED (RISK-OFF -> S02 CASH)"
    lines = [
        f"# BSJP Screener Live — {scan_date} (16:00 WITA)",
        "",
        f"- **Waktu Scan:** `{ts_str}` | **Saham Dianalisis:** `{len(cands)}/{len(tickers)}`",
        f"- **Gerbang Kondisi Pasar:** **{gate_label}** (`IHSG {ihsg_now:.1f}` vs `SMA20 {ihsg_sma20:.1f}`, `Global Risk-On {global_risk_on:+.1f}`)",
        f"- **Macro:** {m_snap.get('summary', '-')}",
        "",
    ]
    for sname, tp_pct, sl_pct in target_strats:
        info = picks_out[sname]
        lines.append(f"## `{sname}` — {info['status']}")
        if not info["picks"]:
            lines.append("- *Tidak ada kandidat hari ini (CASH).*")
        else:
            lines += [
                "",
                "| Rank | Saham | Harga | Target TP | Batas SL | Gap % | Chg % | RVOL | Turnover |",
                "|---:|---|---:|---:|---:|---:|---:|---:|---:|",
            ]
            for i, p in enumerate(info["picks"], 1):
                tag = " **(TOP 2)**" if i <= 2 else " *(cadangan)*"
                lines.append(
                    f"| {i} | **`{p['ticker']}`**{tag} | {p['entry']:.0f} | {p['tp_price']:.0f} (+{tp_pct}%) | {p['sl_price']:.0f} ({sl_pct}%) | "
                    f"{p['gap_pct']:+.2f}% | {p['chg_pct']:+.2f}% | {p['rvol']:.2f}x | Rp {p['turnover_b']:.1f}M |"
                )
        lines.append("")

    md_path = os.path.join(REPORTS_DIR, f"bsjp_{scan_date}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # 4. Save to SQLite DB
    con = db.get_conn()
    con.execute(
        """
        INSERT OR REPLACE INTO bsjp_scans
        (scan_date, captured_at, ihsg_price, ihsg_sma20, global_risk_on, regime_open, picks_json, md_path)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (scan_date, ts_str, ihsg_now, ihsg_sma20, global_risk_on, int(regime_open), json.dumps(picks_out), md_path),
    )
    con.commit()
    con.close()

    # 5. Concise stdout summary for automation announce
    print(f"=== BSJP SCREENER {scan_date} (16:00 WITA) | GATE: {gate_label} ===")
    print(f"IHSG={ihsg_now:.1f} vs SMA20={ihsg_sma20:.1f} | Global={global_risk_on:+.1f} | Analyzed={len(cands)}")
    for sname, _, _ in target_strats:
        info = picks_out[sname]
        pstr = ", ".join(f"{p['ticker']}@{p['entry']:.0f} (TP {p['tp_price']:.0f}, RVOL {p['rvol']}x)" for p in info["picks"][:2]) or "CASH"
        print(f"  - {sname}: {pstr}")
    print(f"Saved DB: quant_100.db (bsjp_scans) | MD: {md_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-stocks", type=int, default=120)
    args = ap.parse_args()
    run_screener(args.max_stocks)
