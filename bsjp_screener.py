#!/usr/bin/env python3
"""
quant_engine/bsjp_screener.py — Live BSJP & Multi-Method Screener (16:30 WITA) + Auto-Evaluator (10:05 WITA)
Menjalankan:
  - GRUP A (Top Rekomendasi Akurasi >= 65%, Mode Jual di Open 09:00 WIB / 10:00 WITA):
      1. SN04_ARA_Lock              (72.7% WR Net 3Y | PF 6.66 | ARA Hunter)
      2. SN03_ARA_Chg20             (70.8% WR Net 3Y | PF 5.92 | Strong ARA Momentum)
      3. SN05_Gap3_Hold_IBS85       (69.9% WR Net 3Y | PF 7.48 | Gap+3% Hold Strong Close)
      4. SN06_Gap2_Regime_IBS90     (69.3% WR Net 3Y | PF 5.11 | Regime-Gated)
      5. F03_Fill_Gap2_Regime_IBS85 (68.2% WR Net 2026 | 100% Non-ARA / Fillable, Regime-Gated)
  - GRUP B (Pendamping Non-ARA Cuan Tertinggi & Metode Lain — Tetap Dicatat & Dievaluasi Besoknya):
      6. F01_Fill_Gap3_Hold_RVOL3_IBS85 (60.0% WR Net 2026 | 100% Non-ARA | PF 1.81 3Y)
      7. F09_Fill_S02_Regime_NoARA      (Juara Cuan Bersih Non-ARA 2026: +80.6%, PF 2.89, Regime-Gated)
      8. S07_HighATR_Momentum           (53.8% Top-1 / 62.0% Top-2 daily WR, Open-Only)
      9. S01_GapUpHold                  (Baseline Gap Hold)
     10. POS20_52W_High_Leader          (Non-BSJP 1-Bulan Trend Leader, Avg +9.20%, PF 1.90)

Semua prediksi dicatat ke quant_100.db (bsjp_method_picks) dan dievaluasi otomatis keesokan paginya
(--evaluate, 10:05 WITA) untuk memperbarui akurasi live (bsjp_method_live_stats).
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
CACHE_5Y_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_5y.json")
CACHE_9M_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_976.json")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import macro as macro_mod
import methods_100 as m100

WITA = timezone(timedelta(hours=8))
FEE_PCT = 0.60


def init_tables():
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
    con.execute("""
        CREATE TABLE IF NOT EXISTS bsjp_method_picks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_date TEXT NOT NULL,
            method_name TEXT NOT NULL,
            tier TEXT NOT NULL,
            rank INTEGER NOT NULL,
            ticker TEXT NOT NULL,
            entry_close REAL NOT NULL,
            chg_pct REAL,
            gap_pct REAL,
            ibs_pct REAL,
            rvol REAL,
            turnover_b REAL,
            regime_open INTEGER,
            exit_horizon TEXT DEFAULT 'OPEN_T1',
            eval_date TEXT,
            exit_price REAL,
            gross_ret_pct REAL,
            net_ret_pct REAL,
            is_win_gross INTEGER,
            is_win_net INTEGER,
            status TEXT DEFAULT 'PENDING',
            UNIQUE(scan_date, method_name, rank)
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS bsjp_method_live_stats (
            method_name TEXT PRIMARY KEY,
            tier TEXT NOT NULL,
            backtest_wr_net REAL,
            live_trades INTEGER DEFAULT 0,
            live_wins_gross INTEGER DEFAULT 0,
            live_wins_net INTEGER DEFAULT 0,
            live_wr_gross REAL DEFAULT 0.0,
            live_wr_net REAL DEFAULT 0.0,
            live_avg_net_pct REAL DEFAULT 0.0,
            live_cum_net_pct REAL DEFAULT 0.0,
            updated_at TEXT
        )
    """)
    con.commit()
    con.close()


def is_fillable_non_ara(c: float, chg: float) -> bool:
    """Anti-ARA ketat: buffer 5-10% di bawah ARA BEI agar 100% bisa dibeli jam 15:50-16:30."""
    if c <= 200.0:
        return chg <= 25.0
    if c <= 5000.0:
        return chg <= 18.0
    return chg <= 15.0


def build_methods():
    """Return ordered list of (name, tier, bt_wr_net, bt_note, regime_gated, exit_horizon, filter_fn, rank_fn)."""
    return [
        # --- GRUP A: AKURASI >= 65% (TOP REKOMENDASI UTAMA) ---
        ("SN04_ARA_Lock", "A_65PLUS", 72.7, "3Y WR 72.7% | PF 6.66 (ARA Hunter)", False, "OPEN_T1",
         lambda f, ro: f["ibs"] >= 99 and f["chg"] >= 24 and f["rvol"] >= 2 and f["tb"] >= 5,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2),
        ("SN03_ARA_Chg20", "A_65PLUS", 70.8, "3Y WR 70.8% | PF 5.92 (Strong ARA)", False, "OPEN_T1",
         lambda f, ro: f["ibs"] >= 98 and f["chg"] >= 20 and f["rvol"] >= 3 and f["tb"] >= 10,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2),
        ("SN05_Gap3_Hold_IBS85", "A_65PLUS", 69.9, "3Y WR 69.9% | PF 7.48 (Gap+3% Hold)", False, "OPEN_T1",
         lambda f, ro: f["gap"] >= 3.0 and f["hold"] and f["rvol"] >= 3 and f["ibs"] >= 85 and f["tb"] >= 5,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2),
        ("SN06_Gap2_Regime_IBS90", "A_65PLUS", 69.3, "3Y WR 69.3% | PF 5.11 (Regime-Gated)", True, "OPEN_T1",
         lambda f, ro: ro and f["gap"] >= 2.0 and f["hold"] and f["rvol"] >= 2 and f["ibs"] >= 90 and f["tb"] >= 5,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2),
        ("F03_Fill_Gap2_Regime_IBS85", "A_65PLUS", 68.2, "2026 WR 68.2% | 100% Non-ARA, Regime-Gated", True, "OPEN_T1",
         lambda f, ro: f["fill"] and ro and f["gap"] >= 2.0 and f["hold"] and f["rvol"] >= 2 and f["ibs"] >= 85 and f["tb"] >= 5,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2),

        # --- GRUP B: PENDAMPING NON-ARA & METODE LAIN (DICATAT & DIEVALUASI HARIAN) ---
        ("F01_Fill_Gap3_Hold_RVOL3_IBS85", "B_TRACKED", 60.0, "3Y WR 59.3% | PF 1.81 | 100% Non-ARA", False, "OPEN_T1",
         lambda f, ro: f["fill"] and f["gap"] >= 3.0 and f["hold"] and f["rvol"] >= 3 and f["ibs"] >= 85 and f["tb"] >= 5,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2),
        ("F09_Fill_S02_Regime_NoARA", "B_TRACKED", 53.8, "2026 +80.6% PF 2.89 | 100% Non-ARA, Regime-Gated", True, "OPEN_T1",
         lambda f, ro: f["fill"] and ro and f["gap"] >= 1.2 and f["hold"] and f["rvol"] >= 1.3 and f["tb"] >= 5,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2),
        ("S07_HighATR_Momentum", "B_TRACKED", 53.8, "3Y WR 53.8% | PF 2.58 | Open-Only", False, "OPEN_T1",
         lambda f, ro: f["chg"] >= 3.0 and f["ibs"] >= 70 and f["rvol"] >= 2.0 and f["tb"] >= 10,
         lambda f: f["rvol"] * 10 + f["ibs"]),
        ("S01_GapUpHold", "B_TRACKED", 49.1, "3Y PF 2.68 | Baseline Gap Hold", False, "OPEN_T1",
         lambda f, ro: f["gap"] >= 1.0 and f["hold"] and f["tb"] >= 5,
         lambda f: min(100.0, 50.0 + f["gap"] * 15.0 + 20.0)),
        ("POS20_52W_High_Leader", "B_TRACKED", 49.5, "Non-BSJP 20D Trend | Avg +9.20% | PF 1.90", False, "CLOSE_T20",
         lambda f, ro: f["c"] >= 0.98 * f["h200"] and f["sma50"] > f["sma200"] and f["tb"] >= 10,
         lambda f: f["ret20"] + f["rvol"] * 5),
    ]


def get_liquid_universe(limit: int = 160) -> list:
    for path in (CACHE_5Y_PATH, CACHE_9M_PATH):
        if os.path.exists(path):
            try:
                cache = json.load(open(path, encoding="utf-8"))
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


def fetch_stock_features(tk: str):
    time.sleep(0.10)
    res = m100.fetch_yahoo(f"{tk}.JK", "1y", "1d")
    bars, _ = m100.parse_bars(res)
    if len(bars) < 55:
        return None
    last = bars[-1]
    prev = bars[-2]
    c = float(last["c"])
    pc = float(prev["c"])
    if c < 50.0 or pc <= 0:
        return None
    tb = c * float(last["v"]) / 1e9
    if tb < 5.0:
        return None
    o = float(last["o"])
    h = float(last["h"])
    l = float(last["l"])
    chg = (c - pc) / pc * 100.0
    gap = (o - pc) / pc * 100.0
    hold = c >= o
    ibs = (c - l) / max(1e-6, h - l) * 100.0
    avg_v20 = sum(float(b["v"]) for b in bars[-21:-1]) / 20.0
    rvol = float(last["v"]) / max(1.0, avg_v20)
    closes = [float(b["c"]) for b in bars]
    sma50 = sum(closes[-50:]) / 50.0
    sma200 = sum(closes[-200:]) / min(200, len(closes))
    h200 = max(float(b["h"]) for b in bars[-min(201, len(bars)):-1])
    ret20 = (c - closes[-21]) / max(1e-6, closes[-21]) * 100.0
    return tk, {
        "c": c, "o": o, "h": h, "l": l, "chg": chg, "gap": gap, "hold": hold,
        "ibs": ibs, "rvol": rvol, "tb": tb, "fill": is_fillable_non_ara(c, chg),
        "sma50": sma50, "sma200": sma200, "h200": h200, "ret20": ret20,
    }


def load_live_stats() -> dict:
    con = db.get_conn()
    rows = con.execute("SELECT method_name, live_trades, live_wr_net, live_avg_net_pct, live_cum_net_pct FROM bsjp_method_live_stats").fetchall()
    con.close()
    return {r[0]: {"tr": r[1], "wr_net": r[2], "avg_net": r[3], "cum_net": r[4]} for r in rows}


def run_screener(max_stocks: int = 160):
    init_tables()
    now_dt = datetime.now(WITA)
    scan_date = now_dt.strftime("%Y-%m-%d")
    ts_str = now_dt.strftime("%Y-%m-%d %H:%M:%S WITA")

    # 1. Live Macro & IHSG Regime Gate
    m_snap = macro_mod.collect_macro_sentiment()
    scores = m_snap.get("scores", {})
    global_risk_on = float(scores.get("global_risk_on", 0.0))

    ihsg_res = m100.fetch_yahoo("^JKSE", "2mo", "1d")
    ihsg_bars, _ = m100.parse_bars(ihsg_res)
    ih_closes = [float(b["c"]) for b in ihsg_bars[-20:]] if ihsg_bars else [0.0]
    ihsg_now = ih_closes[-1]
    ihsg_sma20 = sum(ih_closes) / max(1, len(ih_closes))
    ihsg_thresh = ihsg_sma20 * 0.995
    regime_open = (ihsg_now >= ihsg_thresh) and (global_risk_on >= -10.0)

    # Special prominent Regime OPEN badge
    if regime_open:
        regime_badge = "🟢 [REGIME OPEN — SIAP TRADE]"
    else:
        regime_badge = "🔴 [REGIME CLOSED — MODE DEFENSIF / CASH]"

    # 2. Fetch live liquid universe
    tickers = get_liquid_universe(max_stocks)
    cands = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(fetch_stock_features, tk) for tk in tickers]
        for f in as_completed(futs):
            r = f.result()
            if r:
                cands.append(r)

    live_stats = load_live_stats()
    methods = build_methods()
    picks_out = {}
    con = db.get_conn()

    for name, tier, bt_wr, bt_note, is_gated, horizon, ffn, rfn in methods:
        if is_gated and not regime_open:
            picks_out[name] = {"tier": tier, "status": "CASH (Regime Gate CLOSED)", "bt_note": bt_note, "horizon": horizon, "picks": []}
            continue
        hits = [x for x in cands if ffn(x[1], regime_open)]
        hits.sort(key=lambda x: rfn(x[1]), reverse=True)
        top = []
        for rank, (tk, f) in enumerate(hits[:3], 1):
            top.append({
                "rank": rank, "ticker": tk, "entry": round(f["c"], 2),
                "chg_pct": round(f["chg"], 2), "gap_pct": round(f["gap"], 2),
                "ibs_pct": round(f["ibs"], 1), "rvol": round(f["rvol"], 2),
                "turnover_b": round(f["tb"], 1), "fillable": f["fill"],
            })
            # Save Top 2 picks to DB for next-day live evaluation (Rank 1 & 2)
            if rank <= 2:
                con.execute("""
                    INSERT OR REPLACE INTO bsjp_method_picks
                    (scan_date, method_name, tier, rank, ticker, entry_close, chg_pct, gap_pct, ibs_pct, rvol, turnover_b, regime_open, exit_horizon, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')
                """, (scan_date, name, tier, rank, tk, round(f["c"], 2), round(f["chg"], 2), round(f["gap"], 2), round(f["ibs"], 1), round(f["rvol"], 2), round(f["tb"], 1), int(regime_open), horizon))
        picks_out[name] = {
            "tier": tier, "bt_note": bt_note, "horizon": horizon,
            "status": f"ACTIVE ({len(hits)} lolos)" if hits else "CASH (0 lolos)",
            "picks": top,
        }

    # 3. Build Markdown Report
    lines = [
        f"# {regime_badge}",
        f"# BSJP & Multi-Method Screener — {scan_date} (16:30 WITA)",
        "",
        f"- **Status Pasar:** **{regime_badge}**",
        f"- **IHSG:** `{ihsg_now:.1f}` vs `SMA20 {ihsg_sma20:.1f}` (batas minimal `99,5%`: `{ihsg_thresh:.1f}`) | **Global Risk-On:** `{global_risk_on:+.1f}` (min `-10,0`)",
        f"- **Waktu Scan:** `{ts_str}` | **Saham Likuid Dianalisis (`Val >= Rp 5M`):** `{len(cands)}/{len(tickers)}`",
        f"- **Aturan Exit BSJP:** **Langsung Jual di Open Besok Pagi (`09:00 WIB / 10:00 WITA`)** *(dievaluasi otomatis pukul `10:05 WITA`)*.",
        f"- **Ringkasan Makro:** {m_snap.get('summary', '-')}",
        "",
        "## GRUP A — Top Rekomendasi Metode Akurasi >= 65%",
        "",
    ]

    def append_method_block(name, tier, bt_wr, bt_note, horizon):
        info = picks_out[name]
        ls = live_stats.get(name)
        live_tag = f" | Live: **{ls['wr_net']:.1f}%** ({ls['tr']}tr, Cum `{ls['cum_net']:+.1f}%`)" if (ls and ls["tr"] > 0) else " | Live: *tracking baru*"
        lines.append(f"### `{name}` — {info['status']}")
        lines.append(f"- *Backtest:* {bt_note}{live_tag} | Exit: `{horizon}`")
        if not info["picks"]:
            lines.append("- *Tidak ada kandidat hari ini (CASH).*")
        else:
            lines.extend([
                "",
                "| Rank | Saham | Harga | Chg % | Gap % | IBS % | RVOL | Turnover | Status ARA |",
                "|---:|---|---:|---:|---:|---:|---:|---:|---|",
            ])
            for p in info["picks"]:
                tag = " **(TOP 1)**" if p["rank"] == 1 else (" *(Top 2)*" if p["rank"] == 2 else " *(alt)*")
                ara_tag = "Non-ARA (Bisa Beli)" if p["fillable"] else "Mendekati/Lock ARA"
                lines.append(
                    f"| {p['rank']} | **`{p['ticker']}`**{tag} | {p['entry']:.0f} | {p['chg_pct']:+.2f}% | {p['gap_pct']:+.2f}% | "
                    f"{p['ibs_pct']:.1f}% | {p['rvol']:.2f}x | Rp {p['turnover_b']:.1f}M | {ara_tag} |"
                )
        lines.append("")

    for name, tier, bt_wr, bt_note, _, horizon, _, _ in methods:
        if tier == "A_65PLUS":
            append_method_block(name, tier, bt_wr, bt_note, horizon)

    lines += ["## GRUP B — Pendamping Non-ARA & Metode Lain (Dicatat & Dievaluasi Besoknya)", ""]
    for name, tier, bt_wr, bt_note, _, horizon, _, _ in methods:
        if tier == "B_TRACKED":
            append_method_block(name, tier, bt_wr, bt_note, horizon)

    md_path = os.path.join(REPORTS_DIR, f"bsjp_{scan_date}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    con.execute("""
        INSERT OR REPLACE INTO bsjp_scans
        (scan_date, captured_at, ihsg_price, ihsg_sma20, global_risk_on, regime_open, picks_json, md_path)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (scan_date, ts_str, ihsg_now, ihsg_sma20, global_risk_on, int(regime_open), json.dumps(picks_out), md_path))
    con.commit()
    con.close()

    # Concise stdout announce
    print(f"=== {regime_badge} | BSJP SCREENER {scan_date} (16:30 WITA) ===")
    print(f"IHSG={ihsg_now:.1f} vs SMA20={ihsg_sma20:.1f} | Global={global_risk_on:+.1f} | Analyzed={len(cands)}")
    print("--- GRUP A (Akurasi >= 65%) ---")
    for name, tier, _, _, _, _, _, _ in methods:
        if tier != "A_65PLUS":
            continue
        pks = picks_out[name]["picks"]
        pstr = ", ".join(f"{p['ticker']}@{p['entry']:.0f} ({p['chg_pct']:+.1f}%, IBS {p['ibs_pct']:.0f}%)" for p in pks[:2]) or picks_out[name]["status"]
        print(f"  - {name}: {pstr}")
    print("--- GRUP B (Tracked & Auto-Evaluated) ---")
    for name, tier, _, _, _, _, _, _ in methods:
        if tier != "B_TRACKED":
            continue
        pks = picks_out[name]["picks"]
        pstr = ", ".join(f"{p['ticker']}@{p['entry']:.0f} ({p['chg_pct']:+.1f}%)" for p in pks[:2]) or picks_out[name]["status"]
        print(f"  - {name}: {pstr}")
    print(f"Saved DB: quant_100.db | MD: {md_path}")


def run_evaluate():
    """Evaluasi otomatis semua pick PENDING dari hari sebelumnya terhadap harga Open aktual hari ini (10:05 WITA)."""
    init_tables()
    now_dt = datetime.now(WITA)
    today_str = now_dt.strftime("%Y-%m-%d")
    ts_str = now_dt.strftime("%Y-%m-%d %H:%M:%S WITA")

    con = db.get_conn()
    pending = con.execute("""
        SELECT id, scan_date, method_name, tier, rank, ticker, entry_close, exit_horizon
        FROM bsjp_method_picks
        WHERE status = 'PENDING' AND scan_date < ? AND exit_horizon = 'OPEN_T1'
        ORDER BY scan_date, method_name, rank
    """, (today_str,)).fetchall()

    if not pending:
        print(f"=== BSJP LIVE EVALUATOR ({ts_str}) ===\nTidak ada pick PENDING (scan_date < {today_str}) untuk dievaluasi.")
        con.close()
        return

    # Fetch live Open price for unique tickers
    unique_tks = sorted({r[5] for r in pending})
    open_map = {}
    for tk in unique_tks:
        time.sleep(0.12)
        res = m100.fetch_yahoo(f"{tk}.JK", "5d", "1d")
        bars, _ = m100.parse_bars(res)
        for b in bars:
            d_str = b.get("date") or datetime.fromtimestamp(b["t"], WITA).strftime("%Y-%m-%d")
            open_map[(tk, d_str)] = float(b["o"])
        if bars:
            latest = bars[-1]
            d_lat = latest.get("date") or datetime.fromtimestamp(latest["t"], WITA).strftime("%Y-%m-%d")
            open_map[(tk, "LATEST")] = (d_lat, float(latest["o"]))

    eval_rows = []
    for row in pending:
        pid, scan_date, mname, tier, rank, tk, entry_close, horizon = row
        # Prefer today's Open bar; if not available yet, check latest bar strictly > scan_date
        exit_price = open_map.get((tk, today_str))
        eval_date = today_str
        if exit_price is None:
            lat = open_map.get((tk, "LATEST"))
            if lat and lat[0] > scan_date:
                eval_date, exit_price = lat
        if exit_price is None or entry_close <= 0:
            continue
        gross = (exit_price - entry_close) / entry_close * 100.0
        net = gross - FEE_PCT
        wg = 1 if gross > 0 else 0
        wn = 1 if net > 0 else 0
        con.execute("""
            UPDATE bsjp_method_picks
            SET eval_date=?, exit_price=?, gross_ret_pct=?, net_ret_pct=?, is_win_gross=?, is_win_net=?, status='EVALUATED'
            WHERE id=?
        """, (eval_date, round(exit_price, 2), round(gross, 2), round(net, 2), wg, wn, pid))
        eval_rows.append((scan_date, eval_date, mname, tier, rank, tk, entry_close, exit_price, gross, net))

    # Recompute cumulative live accuracy for every method (Rank 1 primary tracker)
    bt_map = {m[0]: (m[1], m[2]) for m in build_methods()}
    all_methods = con.execute("SELECT DISTINCT method_name FROM bsjp_method_picks WHERE status='EVALUATED'").fetchall()
    stats_out = []
    for (mname,) in all_methods:
        tier, bt_wr = bt_map.get(mname, ("B_TRACKED", 0.0))
        r1 = con.execute("""
            SELECT gross_ret_pct, net_ret_pct, is_win_gross, is_win_net
            FROM bsjp_method_picks
            WHERE method_name=? AND status='EVALUATED' AND rank=1
        """, (mname,)).fetchall()
        n = len(r1)
        if n == 0:
            continue
        wg = sum(x[2] for x in r1)
        wn = sum(x[3] for x in r1)
        wr_g = wg / n * 100.0
        wr_n = wn / n * 100.0
        avg_n = sum(x[1] for x in r1) / n
        cum_n = sum(x[1] for x in r1)
        con.execute("""
            INSERT OR REPLACE INTO bsjp_method_live_stats
            (method_name, tier, backtest_wr_net, live_trades, live_wins_gross, live_wins_net, live_wr_gross, live_wr_net, live_avg_net_pct, live_cum_net_pct, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (mname, tier, bt_wr, n, wg, wn, round(wr_g, 2), round(wr_n, 2), round(avg_n, 2), round(cum_n, 2), ts_str))
        stats_out.append((mname, tier, bt_wr, n, wr_g, wr_n, avg_n, cum_n))

    con.commit()
    con.close()

    # Save Evaluation Markdown Report
    lines = [
        f"# Evaluasi Live BSJP Open — {today_str} (10:05 WITA)",
        "",
        f"- **Waktu Evaluasi:** `{ts_str}` | **Pick Dievaluasi:** `{len(eval_rows)}`",
        "",
        "## 1. Hasil Aktual Open Pagi Ini",
        "",
        "| Tgl Scan | Metode | Rank | Saham | Entry Close | Open Aktual | Gross % | **Net % (-0,6%)** |",
        "|---|---|---:|---|---:|---:|---:|---:|",
    ]
    for sd, ed, mname, tier, rank, tk, ent, ex, g, ne in eval_rows:
        lines.append(f"| {sd} | `{mname}` | #{rank} | **`{tk}`** | {ent:.0f} | {ex:.0f} | {g:+.2f}% | **{ne:+.2f}%** |")

    lines += [
        "",
        "## 2. Update Akurasi Live vs Backtest (Rank #1)",
        "",
        "| Metode | Backtest WR Net | Live Trade | **Live WR Net** | Live WR Gross | Avg Net | Cum Net | Tren |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for mname, tier, bt_wr, n, wr_g, wr_n, avg_n, cum_n in sorted(stats_out, key=lambda x: x[5], reverse=True):
        trend = "MEMBAIK" if wr_n >= bt_wr else "DI BAWAH BT"
        lines.append(f"| `{mname}` | {bt_wr:.1f}% | {n} | **{wr_n:.1f}%** | {wr_g:.1f}% | {avg_n:+.2f}% | **{cum_n:+.2f}%** | {trend} |")

    md_path = os.path.join(REPORTS_DIR, f"bsjp_eval_{today_str}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"=== BSJP LIVE EVALUATOR {today_str} (10:05 WITA) | {len(eval_rows)} picks evaluated ===")
    for mname, tier, bt_wr, n, wr_g, wr_n, avg_n, cum_n in sorted(stats_out, key=lambda x: x[5], reverse=True):
        print(f"  - {mname:30s}: Live WR_Net={wr_n:5.1f}% ({n}tr) vs BT {bt_wr:.1f}% | Cum={cum_n:+.2f}%")
    print(f"Saved DB: quant_100.db (bsjp_method_live_stats) | MD: {md_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-stocks", type=int, default=160)
    ap.add_argument("--evaluate", action="store_true", help="Evaluasi pick PENDING terhadap Open aktual pagi ini")
    args = ap.parse_args()
    if args.evaluate:
        run_evaluate()
    else:
        run_screener(args.max_stocks)
