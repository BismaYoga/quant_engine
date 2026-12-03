#!/usr/bin/env python3
"""
quant_engine/bsjp_screener.py — Live BSJP & Multi-Method Screener (16:30 WITA) + Auto-Evaluator (10:05 WITA)
Menjalankan:
  - GRUP A (Semua Metode Akurasi >= 65%, Mode Jual di Open 09:00 WIB / 10:00 WITA — tampil di Email, maks 3 saham/metode):
      1. W1_BSJP_FILL_190          (75.0% WR Net OOS 2026 | PF 22.28 | 100% Non-ARA + CMF20)
      2. W7_BSJP_T1_090            (74.1% WR Net 2Y | PF 8.21 | 301tr | Gap+1.5% Hold IBS90 RVOL3)
      3. SN04_ARA_Lock             (72.7% WR Net 3Y | PF 6.66 | ARA Hunter)
      4. W1_BSJP_FILL_094          (71.4% WR Net OOS 2026 | PF 12.16 | +134% Cum | 100% Non-ARA + CMF20)
      5. SN03_ARA_Chg20            (70.8% WR Net 3Y | PF 5.92 | Strong ARA Momentum)
      6. SN05_Gap3_Hold_IBS85      (69.9% WR Net 3Y | PF 7.48 | Gap+3% Hold Strong Close)
      7. SN06_Gap2_Regime_IBS90    (69.3% WR Net 3Y | PF 5.11 | Regime-Gated)
      8. F03_Fill_Gap2_Regime_IBS85(68.2% WR Net 2026 | 100% Non-ARA, Regime-Gated)
      9. W1_BSJP_FILL_282          (65.3% WR Net OOS 2026 | PF 11.55 | 100% Non-ARA Rp 5M+ + CMF20)
    + Non-BSJP di Email: Swing Institusi KSEI (66.7% WR Net | TP +8% / SL -8%, maks 3 saham)
  - GRUP B (Pendamping & Metode Lain — Tetap Dicatat & Dievaluasi Besoknya, tidak masuk email utama):
     10. F01_Fill_Gap3_Hold_RVOL3_IBS85 (60.0% WR Net 2026 | 100% Non-ARA | PF 1.81 3Y)
     11. F09_Fill_S02_Regime_NoARA      (Juara Cuan Bersih Non-ARA 2026: +80.6%, PF 2.89, Regime-Gated)
     12. S07_HighATR_Momentum           (53.8% Top-1 / 62.0% Top-2 daily WR, Open-Only)
     13. S01_GapUpHold                  (Baseline Gap Hold)
     14. POS20_52W_High_Leader          (Non-BSJP 1-Bulan Trend Leader, Avg +9.20%, PF 1.90)

Semua prediksi dicatat ke quant_100.db (bsjp_method_picks) dan dievaluasi otomatis keesokan paginya
(--evaluate, 10:05 WITA) untuk memperbarui akurasi live (bsjp_method_live_stats).
"""

import argparse
import imaplib
import json
import os
import smtplib
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, make_msgid

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_5Y_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_5y.json")
CACHE_9M_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_976.json")
KEYS_PATH = "/root/.openclaw/halodev_keys.json"
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import macro as macro_mod
import methods_100 as m100
import antigorengan as ag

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


def is_fca_call_auction(tk: str) -> bool:
    """Auto-deteksi saham Papan Pemantauan Khusus ([X] / Full Call Auction BEI) via bar 5-menit hari bursa PENUH terakhir."""
    try:
        wib = timezone(timedelta(hours=7))
        res = m100.fetch_yahoo(f"{tk}.JK", "5d", "5m")
        bars, _ = m100.parse_bars(res)
        if not bars:
            return False
        by_day = {}
        for b in bars:
            dt = datetime.fromtimestamp(b["t"], wib)
            by_day.setdefault(dt.strftime("%Y-%m-%d"), []).append((dt.strftime("%H:%M"), float(b["v"])))
        days = sorted(by_day.keys())
        target_day = days[-1]
        if max(t for t, _ in by_day[target_day]) < "15:00" and len(days) >= 2:
            target_day = days[-2]
        times = [t for t, v in by_day[target_day] if v > 0]
        if not times:
            return True
        has_early_cont = any(t in times for t in ("09:05", "09:10", "09:15", "09:20", "09:25"))
        return (len(times) <= 10) or (not has_early_cont)
    except Exception:
        return False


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
        # --- GRUP A: SEMUA METODE AKURASI >= 65% (TAMPIL DI EMAIL, MAKS 3 SAHAM/METODE) ---
        ("W1_BSJP_FILL_190", "A_65PLUS", 75.0, "OOS 2026 WR 75.0% | PF 22.28 | 100% Non-ARA + CMF20", False, "OPEN_T1",
         lambda f, ro: f["fill"] and f["gap"] >= 1.5 and f["hold"] and f["ibs"] >= 90 and f["rvol"] >= 3.5 and f["tb"] >= 15 and f["cmf20"] >= 0.05,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 1.5 + f["cmf20"] * 30),
        ("W7_BSJP_T1_090", "A_65PLUS", 74.1, "2Y WR 74.1% (301tr) | PF 8.21 | Gap+1.5% Hold IBS90", False, "OPEN_T1",
         lambda f, ro: f["gap"] >= 1.5 and f["hold"] and f["ibs"] >= 90 and f["rvol"] >= 3.0 and f["tb"] >= 5,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 1.5 + f["cmf20"] * 20),
        ("SN04_ARA_Lock", "A_65PLUS", 72.7, "3Y WR 72.7% | PF 6.66 (ARA Hunter)", False, "OPEN_T1",
         lambda f, ro: f["ibs"] >= 99 and f["chg"] >= 24 and f["rvol"] >= 2 and f["tb"] >= 5,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2),
        ("W1_BSJP_FILL_094", "A_65PLUS", 71.4, "OOS 2026 WR 71.4% | PF 12.16 | +134% Cum | 100% Non-ARA", False, "OPEN_T1",
         lambda f, ro: f["fill"] and f["gap"] >= 1.0 and f["hold"] and f["ibs"] >= 90 and f["rvol"] >= 3.5 and f["tb"] >= 15 and f["cmf20"] >= 0.05,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 1.5 + f["cmf20"] * 30),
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
        ("W1_BSJP_FILL_282", "A_65PLUS", 65.3, "OOS 2026 WR 65.3% | PF 11.55 | +113.8% | 100% Non-ARA Rp 5M+", False, "OPEN_T1",
         lambda f, ro: f["fill"] and f["gap"] >= 2.0 and f["hold"] and f["ibs"] >= 90 and f["rvol"] >= 3.5 and f["tb"] >= 5 and f["cmf20"] >= 0.05,
         lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 1.5 + f["cmf20"] * 30),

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
    sma20 = sum(closes[-20:]) / min(20, len(closes))
    prev_sma20 = sum(closes[-21:-1]) / min(20, max(1, len(closes) - 1))
    sma50 = sum(closes[-50:]) / 50.0
    sma200 = sum(closes[-200:]) / min(200, len(closes))
    h200 = max(float(b["h"]) for b in bars[-min(201, len(bars)):-1])
    ret20 = (c - closes[-21]) / max(1e-6, closes[-21]) * 100.0
    ret20_prev = (pc - closes[-22]) / max(1e-6, closes[-22]) * 100.0 if len(closes) >= 22 else ret20
    mfv_sum = 0.0
    vol_sum = 0.0
    for b in bars[-20:]:
        bh, bl, bc, bv = float(b["h"]), float(b["l"]), float(b["c"]), float(b["v"])
        mfm = ((bc - bl) - (bh - bc)) / max(1e-6, bh - bl)
        mfv_sum += mfm * bv
        vol_sum += bv
    cmf20 = mfv_sum / max(1.0, vol_sum)
    bar_date = last.get("date") or datetime.fromtimestamp(last["t"], WITA).strftime("%Y-%m-%d")
    return tk, {
        "c": c, "prev_c": pc, "o": o, "h": h, "l": l, "chg": chg, "gap": gap, "hold": hold,
        "ibs": ibs, "rvol": rvol, "tb": tb, "fill": is_fillable_non_ara(c, chg),
        "cmf20": cmf20, "sma20": sma20, "prev_sma20": prev_sma20, "sma50": sma50, "sma200": sma200,
        "h200": h200, "ret20": ret20, "ret20_prev": ret20_prev,
        "bar_date": bar_date,
    }


def should_send_email(regime_open: bool, picks_out: dict) -> tuple:
    """
    Anti-Spam Email Gate (hanya kirim ke Primary Inbox jika high-conviction):
      1. Regime Gate wajib OPEN (Risk-On).
      2. Minimal salah satu metode Non-ARA / Gap utama TIDAK CASH (ada kandidat).
      3. Minimal >= 2 metode di Grup A (>=65% WR) aktif.
    """
    if not regime_open:
        return False, "Regime Gate CLOSED"
    sniper_non_ara_or_gap = any(
        bool(picks_out.get(m, {}).get("picks"))
        for m in (
            "W1_BSJP_FILL_190", "W1_BSJP_FILL_094", "W1_BSJP_FILL_282",
            "W7_BSJP_T1_090", "SN05_Gap3_Hold_IBS85", "SN06_Gap2_Regime_IBS90", "F03_Fill_Gap2_Regime_IBS85",
        )
    )
    if not sniper_non_ara_or_gap:
        return False, "Metode Non-ARA & Gap utama semuanya CASH"
    active_group_a = sum(
        1 for m, info in picks_out.items()
        if info.get("tier") == "A_65PLUS" and info.get("picks")
    )
    if active_group_a < 2:
        return False, f"Hanya {active_group_a} metode Grup A aktif (<2)"
    return True, f"HIGH-CONVICTION ({active_group_a} metode Grup A aktif)"


FRIENDLY_STRATEGY_NAMES = {
    "W1_BSJP_FILL_190": "Arus Dana Kuat & Volume Ekstrem (Non-ARA)",
    "W7_BSJP_T1_090": "Gap-Up Penutupan Kuat (Volume 3x)",
    "SN04_ARA_Lock": "Momentum Penutupan Kuat (ARA)",
    "W1_BSJP_FILL_094": "Akumulasi Arus Dana Likuid (Non-ARA)",
    "SN03_ARA_Chg20": "Breakout Momentum Harian (ARA)",
    "SN05_Gap3_Hold_IBS85": "Gap-Up +3% & Lonjakan Volume",
    "SN06_Gap2_Regime_IBS90": "Gap-Up Terkonfirmasi Pasar",
    "F03_Fill_Gap2_Regime_IBS85": "Gap-Up Likuid Terkonfirmasi (Non-ARA)",
    "W1_BSJP_FILL_282": "Arus Dana & Gap-Up Menengah (Non-ARA)",
    "F01_Fill_Gap3_Hold_RVOL3_IBS85": "Momentum Gap Likuid (Non-ARA)",
    "F09_Fill_S02_Regime_NoARA": "Seleksi Likuid Terkonfirmasi",
    "S07_HighATR_Momentum": "Momentum Volatilitas Tinggi",
    "S01_GapUpHold": "Gap-Up Bertahan",
    "POS20_52W_High_Leader": "Tren 52-Minggu (Posisi 20 Hari)",
}


def load_latest_evaluated_recap() -> dict | None:
    """Ambil hasil evaluasi hari terakhir yang sudah selesai (Exit Open) untuk ditampilkan di email."""
    con = db.get_conn()
    latest = con.execute("""
        SELECT scan_date, MAX(eval_date)
        FROM bsjp_method_picks
        WHERE status = 'EVALUATED' AND exit_price IS NOT NULL AND net_ret_pct IS NOT NULL
        GROUP BY scan_date
        ORDER BY scan_date DESC
        LIMIT 1
    """).fetchone()
    if not latest:
        con.close()
        return None
    last_scan, last_eval = latest[0], latest[1]
    rows = con.execute("""
        SELECT method_name, tier, ticker, entry_close, exit_price, gross_ret_pct, net_ret_pct
        FROM bsjp_method_picks
        WHERE scan_date = ? AND status = 'EVALUATED' AND rank = 1 AND exit_price IS NOT NULL
        ORDER BY CASE WHEN tier = 'A_65PLUS' THEN 0 ELSE 1 END, id ASC
    """, (last_scan,)).fetchall()
    con.close()
    if not rows:
        return None
    dedup = []
    seen_tk = set()
    for mname, tier, tk, ent, ex, gross, net in rows:
        if tk in seen_tk:
            continue
        seen_tk.add(tk)
        dedup.append({
            "ticker": tk,
            "strategy": FRIENDLY_STRATEGY_NAMES.get(mname, mname),
            "entry": float(ent),
            "exit_open": float(ex),
            "gross_pct": float(gross),
            "net_pct": float(net),
        })
        if len(dedup) >= 5:
            break
    if not dedup:
        return None
    wins = sum(1 for r in dedup if r["net_pct"] > 0)
    avg_net = sum(r["net_pct"] for r in dedup) / len(dedup)
    return {
        "scan_date": last_scan,
        "eval_date": last_eval or "",
        "rows": dedup,
        "wins": wins,
        "total": len(dedup),
        "avg_net": round(avg_net, 2),
    }


KSEI_DB_PATH = "/root/.local/share/idx/ownership.sqlite"
KSEI_INST_TYPES = {
    "MUTUAL FUNDS", "PENSION FUNDS", "INSURANCE", "SOVEREIGN WEALTH FUND",
    "HEDGE FUND", "INVESTMENT ADVISORS", "INVESTMENT MANAGER", "PRIVATE BANK",
    "BANK", "TRUSTEE BANK", "FINANCIAL INSTITUTIONAL", "EXCHANGE TRADED FUNDS",
    "PRIVATE EQUITY", "VENTURE CAPITAL", "SECURITIES COMPANY", "BROKERAGE FIRMS",
}


def load_ksei_inst_delta() -> tuple:
    """Baca perubahan porsi Institusi & Asing KSEI (>1%) dari 2 rilis bulanan terbaru."""
    if not os.path.exists(KSEI_DB_PATH):
        return "", {}
    try:
        con = sqlite3.connect(KSEI_DB_PATH)
        rels = con.execute("SELECT id, as_of FROM releases ORDER BY as_of DESC LIMIT 2").fetchall()
        if len(rels) < 2:
            con.close()
            return "", {}
        cur_id, cur_asof = rels[0]
        prv_id, _ = rels[1]
        snap = {}
        for rid, key in ((cur_id, "cur"), (prv_id, "prv")):
            for sym, itype, lf, pct in con.execute(
                "SELECT symbol, investor_type, local_foreign, pct FROM holdings WHERE release_id=?", (rid,)
            ):
                d = snap.setdefault(sym, {"cur_i": 0.0, "prv_i": 0.0, "cur_f": 0.0, "prv_f": 0.0})
                p = float(pct or 0.0)
                if (itype or "").upper() in KSEI_INST_TYPES:
                    d[f"{key}_i"] += p
                if (lf or "").upper() == "A":
                    d[f"{key}_f"] += p
        con.close()
        out = {}
        for sym, d in snap.items():
            out[sym] = {
                "d_inst": round(d["cur_i"] - d["prv_i"], 2),
                "d_for": round(d["cur_f"] - d["prv_f"], 2),
                "inst_pct": round(d["cur_i"], 2),
            }
        return cur_asof, out
    except Exception:
        return "", {}


def build_ksei_swing_picks(cands: list, ksei_map: dict, limit: int = 4) -> list:
    """Strategi Juara Non-BSJP (66.7% WR Net): Institusi KSEI naik >= +0.3% + Harga > MA20 + Likuid >= Rp 10M."""
    hits = []
    for tk, f in cands:
        km = ksei_map.get(tk)
        if not km or km["d_inst"] < 0.3:
            continue
        if f["c"] <= f.get("sma20", 0.0) or f["tb"] < 10.0:
            continue
        hits.append({
            "ticker": tk,
            "price": round(f["c"], 2),
            "tp8": round(f["c"] * 1.08),
            "sl8": round(f["c"] * 0.92),
            "d_inst": km["d_inst"],
            "d_for": km["d_for"],
            "tb": round(f["tb"], 1),
        })
    hits.sort(key=lambda x: x["d_inst"], reverse=True)
    return hits[:limit]


def build_consensus_picks(methods: list, picks_out: dict, limit: int = 3) -> list:
    """Konsensus lintas strategi Grup A (>=65% WR): saham yang paling banyak muncul di beberapa metode."""
    agg = {}
    for name, tier, bt_wr, *_ in methods:
        if tier != "A_65PLUS":
            continue
        pks = picks_out.get(name, {}).get("picks", [])[:3]
        friendly = FRIENDLY_STRATEGY_NAMES.get(name, name)
        for p in pks:
            tk = p["ticker"]
            rec = agg.setdefault(tk, {
                "ticker": tk, "entry": p["entry"], "chg_pct": p["chg_pct"],
                "rvol": p["rvol"], "turnover_b": p["turnover_b"], "fillable": p["fillable"],
                "count": 0, "score": 0.0, "strategies": [],
            })
            rec["count"] += 1
            rank_bonus = 1.2 if p["rank"] == 1 else (1.0 if p["rank"] == 2 else 0.8)
            rec["score"] += (bt_wr / 100.0) * rank_bonus + (0.25 if p["fillable"] else 0.0)
            rec["strategies"].append(friendly)
    out = sorted(agg.values(), key=lambda x: (x["count"], x["score"]), reverse=True)
    return out[:limit]


def build_email_html(
    scan_date: str,
    regime_badge: str,
    ihsg_now: float,
    ihsg_sma20: float,
    gro: float,
    methods: list,
    picks_out: dict,
    live_stats: dict,
    is_primary: bool = True,
    recent_recap: dict | None = None,
    ksei_asof: str = "",
    ksei_map: dict | None = None,
    ksei_swing: list | None = None,
) -> str:
    ksei_map = ksei_map or {}
    ihsg_vs_ma = (ihsg_now - ihsg_sma20) / max(1e-6, ihsg_sma20) * 100.0
    ihsg_delta_color = "#0D6E4C" if ihsg_vs_ma >= 0 else "#A61C1C"
    gro_label = "Positif" if gro >= 5 else ("Netral" if gro >= -10 else "Negatif")
    gro_color = "#0D6E4C" if gro >= 5 else ("#525252" if gro >= -10 else "#A61C1C")

    font_display = "'Space Grotesk','Helvetica Neue',Arial,sans-serif"
    font_body = "'IBM Plex Sans','Helvetica Neue',Arial,sans-serif"
    font_mono = "'IBM Plex Mono',ui-monospace,Menlo,Consolas,monospace"

    # 1. Consensus Top Picks (Flat Swiss Editorial Table — zero pills, zero nested cards)
    consensus = build_consensus_picks(methods, picks_out, limit=3)
    consensus_section = ""
    if consensus:
        c_rows = []
        for idx_c, c_item in enumerate(consensus, 1):
            km = ksei_map.get(c_item["ticker"])
            ksei_note = f" / Inst +{km['d_inst']:.1f}%" if (km and km["d_inst"] >= 0.3) else ""
            if c_item["fillable"]:
                liq_txt = "<span style='color:#0D6E4C;font-weight:600;'>Non-ARA</span>"
            else:
                liq_txt = "<span style='color:#9A5B13;font-weight:600;'>ARA</span>"
            c_rows.append(
                "<tr>"
                f"<td style='padding:12px 0;border-bottom:1px solid #E5E5E5;vertical-align:baseline;width:28px;font-family:{font_mono};font-size:12px;color:#8A8A8A;'>0{idx_c}</td>"
                f"<td style='padding:12px 8px 12px 0;border-bottom:1px solid #E5E5E5;vertical-align:baseline;'>"
                f"<span style='font-family:{font_display};font-size:16px;font-weight:700;color:#0A0A0A;letter-spacing:-0.01em;'>{c_item['ticker']}</span>"
                f"<div style='font-size:12px;color:#666666;margin-top:2px;'>{c_item['count']} strategi &middot; Vol {c_item['rvol']:.1f}x &middot; Rp {c_item['turnover_b']:.1f}M{ksei_note}</div></td>"
                f"<td style='padding:12px 12px;border-bottom:1px solid #E5E5E5;text-align:right;vertical-align:baseline;font-family:{font_mono};font-variant-numeric:tabular-nums;'>"
                f"<div style='font-size:14px;font-weight:600;color:#0A0A0A;'>{c_item['entry']:,.0f}</div>"
                f"<div style='font-size:11px;color:#0D6E4C;margin-top:2px;'>{c_item['chg_pct']:+.1f}%</div></td>"
                f"<td style='padding:12px 0;border-bottom:1px solid #E5E5E5;text-align:right;vertical-align:baseline;font-family:{font_mono};font-size:11px;white-space:nowrap;'>{liq_txt}</td>"
                "</tr>"
            )
        consensus_section = f"""
        <div style="padding:28px 0 0 0;">
          <table style="width:100%;border-collapse:collapse;border-bottom:2px solid #0A0A0A;">
            <tr>
              <td style="padding-bottom:8px;font-family:{font_mono};font-size:11px;font-weight:600;letter-spacing:0.1em;color:#0A0A0A;text-transform:uppercase;">01 &mdash; Konsensus Utama</td>
              <td style="padding-bottom:8px;text-align:right;font-size:11px;color:#737373;">Lintas strategi &ge; 65%</td>
            </tr>
          </table>
          <table style="width:100%;border-collapse:collapse;">
            <tbody>{"".join(c_rows)}</tbody>
          </table>
        </div>
        """

    # 2. Per-Strategy Breakdown (Sharp typographic rows, no boxes-in-boxes)
    active_blocks = []
    cash_names = []
    for name, tier, bt_wr, bt_note, is_gated, horizon, _, _ in methods:
        if tier != "A_65PLUS":
            continue
        info = picks_out.get(name, {"picks": [], "status": "CASH (0 lolos)"})
        pks = info.get("picks", [])[:3]
        friendly = FRIENDLY_STRATEGY_NAMES.get(name, name)
        ls = live_stats.get(name)
        acc_str = f"{ls['wr_net']:.0f}%" if (ls and ls["tr"] >= 5) else f"{bt_wr:.1f}%"

        if not pks:
            cash_names.append(f"{friendly} ({acc_str})")
            continue

        pick_rows = []
        for idx_p, p in enumerate(pks, 1):
            km = ksei_map.get(p["ticker"])
            ksei_txt = f" &middot; Inst +{km['d_inst']:.1f}%" if (km and km["d_inst"] >= 0.3) else ""
            liq_txt = "<span style='color:#0D6E4C;'>Non-ARA</span>" if p["fillable"] else "<span style='color:#9A5B13;'>ARA</span>"
            pick_rows.append(
                "<tr>"
                f"<td style='padding:8px 0;border-bottom:1px solid #F0F0F0;width:24px;font-family:{font_mono};font-size:11px;color:#8A8A8A;'>{idx_p}.</td>"
                f"<td style='padding:8px 8px 8px 0;border-bottom:1px solid #F0F0F0;'>"
                f"<span style='font-family:{font_display};font-size:14px;font-weight:700;color:#0A0A0A;'>{p['ticker']}</span>"
                f"<span style='font-size:12px;color:#737373;margin-left:8px;'>Vol {p['rvol']:.1f}x &middot; Rp {p['turnover_b']:.1f}M{ksei_txt}</span></td>"
                f"<td style='padding:8px 10px;border-bottom:1px solid #F0F0F0;text-align:right;font-family:{font_mono};font-size:13px;color:#0A0A0A;white-space:nowrap;'>{p['entry']:,.0f} <span style='color:#0D6E4C;font-size:11px;'>({p['chg_pct']:+.1f}%)</span></td>"
                f"<td style='padding:8px 0;border-bottom:1px solid #F0F0F0;text-align:right;font-family:{font_mono};font-size:11px;white-space:nowrap;'>{liq_txt}</td>"
                "</tr>"
            )

        active_blocks.append(f"""
        <div style="padding-top:16px;">
          <table style="width:100%;border-collapse:collapse;border-bottom:1px solid #0A0A0A;">
            <tr>
              <td style="padding-bottom:5px;font-size:13px;font-weight:600;color:#0A0A0A;">{friendly}</td>
              <td style="padding-bottom:5px;text-align:right;font-family:{font_mono};font-size:11px;color:#666666;">WR {acc_str}</td>
            </tr>
          </table>
          <table style="width:100%;border-collapse:collapse;">
            <tbody>{"".join(pick_rows)}</tbody>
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
          <td style="padding-bottom:8px;font-family:{font_mono};font-size:11px;font-weight:600;letter-spacing:0.1em;color:#0A0A0A;text-transform:uppercase;">02 &mdash; Rincian per Strategi</td>
          <td style="padding-bottom:8px;text-align:right;font-size:11px;color:#737373;">Maks. 3 emiten / strategi</td>
        </tr>
      </table>
      {"".join(active_blocks)}
      {cash_line}
    </div>
    """

    # 3. KSEI Institutional Swing (Non-BSJP)
    ksei_section = ""
    if ksei_swing:
        k_rows = []
        for p in ksei_swing:
            k_rows.append(
                "<tr>"
                f"<td style='padding:10px 0;border-bottom:1px solid #E5E5E5;font-family:{font_display};font-size:14px;font-weight:700;color:#0A0A0A;'>{p['ticker']}</td>"
                f"<td style='padding:10px 8px;border-bottom:1px solid #E5E5E5;text-align:right;font-family:{font_mono};font-size:12px;color:#0D6E4C;font-weight:600;'>+{p['d_inst']:.1f}%</td>"
                f"<td style='padding:10px 8px;border-bottom:1px solid #E5E5E5;text-align:right;font-family:{font_mono};font-size:12px;color:#0A0A0A;'>{p['price']:,.0f}</td>"
                f"<td style='padding:10px 8px;border-bottom:1px solid #E5E5E5;text-align:right;font-family:{font_mono};font-size:12px;color:#0D6E4C;'>{p['tp8']:,.0f}</td>"
                f"<td style='padding:10px 0;border-bottom:1px solid #E5E5E5;text-align:right;font-family:{font_mono};font-size:12px;color:#A61C1C;'>{p['sl8']:,.0f}</td>"
                "</tr>"
            )
        ksei_section = f"""
        <div style="padding:32px 0 0 0;">
          <table style="width:100%;border-collapse:collapse;border-bottom:2px solid #0A0A0A;">
            <tr>
              <td style="padding-bottom:8px;font-family:{font_mono};font-size:11px;font-weight:600;letter-spacing:0.1em;color:#0A0A0A;text-transform:uppercase;">03 &mdash; Swing Institusi KSEI (Non-BSJP)</td>
              <td style="padding-bottom:8px;text-align:right;font-family:{font_mono};font-size:11px;color:#737373;">{ksei_asof} &middot; TP +8% / SL -8%</td>
            </tr>
          </table>
          <table style="width:100%;border-collapse:collapse;">
            <thead>
              <tr style="border-bottom:1px solid #D4D4D4;">
                <th style="padding:8px 0;text-align:left;font-family:{font_mono};font-size:10px;font-weight:500;color:#737373;text-transform:uppercase;">Emiten</th>
                <th style="padding:8px 8px;text-align:right;font-family:{font_mono};font-size:10px;font-weight:500;color:#737373;text-transform:uppercase;">&Delta; Inst</th>
                <th style="padding:8px 8px;text-align:right;font-family:{font_mono};font-size:10px;font-weight:500;color:#737373;text-transform:uppercase;">Harga</th>
                <th style="padding:8px 8px;text-align:right;font-family:{font_mono};font-size:10px;font-weight:500;color:#737373;text-transform:uppercase;">Target</th>
                <th style="padding:8px 0;text-align:right;font-family:{font_mono};font-size:10px;font-weight:500;color:#737373;text-transform:uppercase;">Batas</th>
              </tr>
            </thead>
            <tbody>{"".join(k_rows)}</tbody>
          </table>
        </div>
        """

    # 4. Latest Evaluated Recap
    recap_section = ""
    if recent_recap and recent_recap.get("rows"):
        recap_rows_html = []
        for r in recent_recap["rows"]:
            net_v = r["net_pct"]
            ret_color = "#0D6E4C" if net_v > 0 else ("#A61C1C" if net_v < 0 else "#525252")
            recap_rows_html.append(
                "<tr>"
                f"<td style='padding:9px 0;border-bottom:1px solid #E5E5E5;'>"
                f"<span style='font-family:{font_display};font-size:13px;font-weight:700;color:#0A0A0A;'>{r['ticker']}</span>"
                f"<div style='font-size:11px;color:#737373;'>{r['strategy']}</div></td>"
                f"<td style='padding:9px 8px;border-bottom:1px solid #E5E5E5;text-align:right;font-family:{font_mono};font-size:12px;color:#666666;'>{r['entry']:,.0f}</td>"
                f"<td style='padding:9px 8px;border-bottom:1px solid #E5E5E5;text-align:right;font-family:{font_mono};font-size:12px;color:#0A0A0A;'>{r['exit_open']:,.0f}</td>"
                f"<td style='padding:9px 0;border-bottom:1px solid #E5E5E5;text-align:right;font-family:{font_mono};font-size:12px;font-weight:600;color:{ret_color};'>{net_v:+.2f}%</td>"
                "</tr>"
            )
        avg_n = recent_recap["avg_net"]
        avg_color = "#0D6E4C" if avg_n >= 0 else "#A61C1C"
        recap_section = f"""
        <div style="padding:32px 0 0 0;">
          <table style="width:100%;border-collapse:collapse;border-bottom:2px solid #0A0A0A;">
            <tr>
              <td style="padding-bottom:8px;font-family:{font_mono};font-size:11px;font-weight:600;letter-spacing:0.1em;color:#0A0A0A;text-transform:uppercase;">04 &mdash; Realisasi Terakhir</td>
              <td style="padding-bottom:8px;text-align:right;font-family:{font_mono};font-size:11px;color:{avg_color};font-weight:600;">{recent_recap['wins']}/{recent_recap['total']} Profit &middot; {avg_n:+.2f}% bersih</td>
            </tr>
          </table>
          <table style="width:100%;border-collapse:collapse;">
            <thead>
              <tr style="border-bottom:1px solid #D4D4D4;">
                <th style="padding:8px 0;text-align:left;font-family:{font_mono};font-size:10px;font-weight:500;color:#737373;text-transform:uppercase;">Emiten</th>
                <th style="padding:8px 8px;text-align:right;font-family:{font_mono};font-size:10px;font-weight:500;color:#737373;text-transform:uppercase;">Close</th>
                <th style="padding:8px 8px;text-align:right;font-family:{font_mono};font-size:10px;font-weight:500;color:#737373;text-transform:uppercase;">Open</th>
                <th style="padding:8px 0;text-align:right;font-family:{font_mono};font-size:10px;font-weight:500;color:#737373;text-transform:uppercase;">Net (-0,6%)</th>
              </tr>
            </thead>
            <tbody>{"".join(recap_rows_html)}</tbody>
          </table>
        </div>
        """

    if is_primary:
        status_txt, status_col = "KONDUSIF", "#0D6E4C"
        title_txt = "Sinyal Penutupan Bursa"
        footer_note = "Dikirim ke Kotak Masuk Utama karena kondisi pasar kondusif dan sinyal terkonfirmasi lintas strategi. Bukan nasihat keuangan."
    else:
        status_txt, status_col = "KONSERVATIF / ARSIP", "#666666"
        title_txt = "Ringkasan Penutupan"
        footer_note = "Disimpan otomatis ke folder IDX Arsip tanpa notifikasi karena kondisi pasar konservatif atau kandidat utama terbatas."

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
              <div style="font-family:{font_mono};font-size:10px;letter-spacing:0.14em;color:#737373;text-transform:uppercase;">IDX Overnight Desk Brief</div>
              <div style="font-family:{font_display};font-size:28px;font-weight:700;color:#0A0A0A;letter-spacing:-0.03em;line-height:1.15;margin-top:6px;">{title_txt}</div>
            </td>
            <td style="text-align:right;vertical-align:top;white-space:nowrap;">
              <div style="font-family:{font_mono};font-size:11px;font-weight:600;letter-spacing:0.08em;color:{status_col};">{status_txt}</div>
              <div style="font-family:{font_mono};font-size:11px;color:#8A8A8A;margin-top:4px;">{scan_date} &middot; 16:30 WITA</div>
            </td>
          </tr>
        </table>

        <!-- Flat Horizontal Metric Rule -->
        <table style="width:100%;border-collapse:collapse;margin-top:22px;border-top:1px solid #0A0A0A;border-bottom:1px solid #E5E5E5;">
          <tr>
            <td style="padding:12px 0;width:36%;">
              <div style="font-family:{font_mono};font-size:10px;color:#737373;text-transform:uppercase;letter-spacing:0.08em;">IHSG</div>
              <div style="font-family:{font_mono};font-size:15px;font-weight:600;color:#0A0A0A;margin-top:3px;">{ihsg_now:,.1f} <span style="font-size:11px;color:{ihsg_delta_color};">{ihsg_vs_ma:+.1f}%</span></div>
            </td>
            <td style="padding:12px 0;width:32%;">
              <div style="font-family:{font_mono};font-size:10px;color:#737373;text-transform:uppercase;letter-spacing:0.08em;">Global</div>
              <div style="font-family:{font_mono};font-size:15px;font-weight:600;color:{gro_color};margin-top:3px;">{gro_label} <span style="font-size:11px;color:#737373;">({gro:+.1f})</span></div>
            </td>
            <td style="padding:12px 0;width:32%;text-align:right;">
              <div style="font-family:{font_mono};font-size:10px;color:#737373;text-transform:uppercase;letter-spacing:0.08em;">Exit BSJP</div>
              <div style="font-family:{font_mono};font-size:15px;font-weight:600;color:#0A0A0A;margin-top:3px;">Open 09:00 WIB</div>
            </td>
          </tr>
        </table>

        <!-- 01 Consensus -->
        {consensus_section}

        <!-- 02 Per-Strategy -->
        {picks_section}

        <!-- 03 KSEI Swing -->
        {ksei_section}

        <!-- 04 Latest Recap -->
        {recap_section}

        <!-- Plain Editorial Execution Note & Footer -->
        <div style="margin-top:32px;padding-top:16px;border-top:2px solid #0A0A0A;font-size:12px;color:#404040;line-height:1.65;">
          <strong style="color:#0A0A0A;">Eksekusi:</strong> Akumulasi menjelang penutupan sesi II (15:50&ndash;16:00 WIB), pasang jual di pre-opening esok pagi untuk keluar tepat di pembukaan 09:00 WIB. Utamakan emiten <strong>Non-ARA</strong> bila antrean ARA terlalu padat.
        </div>
        <div style="margin-top:14px;font-size:11px;color:#8A8A8A;line-height:1.5;">
          {footer_note}
        </div>

      </div>
    </div>
    """


def send_alert_email(subject: str, html_body: str, text_body: str, route: str = "PRIMARY", archive_folder: str = "IDX Arsip") -> str:
    """
    2-Tier Delivery:
      - route='PRIMARY': kirim via SMTP ke Kotak Masuk Utama (notifikasi HP aktif).
      - route='ARCHIVE': simpan langsung via IMAP ke label/folder 'IDX Arsip' (bukan Spam, 0 notifikasi HP).
    """
    if not os.path.exists(KEYS_PATH):
        return "SKIP (keys file not found)"
    try:
        keys = json.load(open(KEYS_PATH, encoding="utf-8"))
        ecfg = keys.get("email")
        if not ecfg or not ecfg.get("smtp_user") or not ecfg.get("smtp_pass") or not ecfg.get("to_email"):
            return "SKIP (email belum dikonfigurasi di halodev_keys.json)"
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = ecfg.get("from_email") or ecfg["smtp_user"]
        msg["To"] = ecfg["to_email"]
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(domain="idx-overnight.local")
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        if route.upper() == "ARCHIVE":
            imap_host = ecfg.get("imap_host", "imap.gmail.com")
            imap_port = int(ecfg.get("imap_port", 993))
            folder = ecfg.get("archive_folder", archive_folder)
            mailbox = f'"{folder}"'
            with imaplib.IMAP4_SSL(imap_host, imap_port, timeout=20) as imap:
                imap.login(ecfg["smtp_user"], ecfg["smtp_pass"])
                # Buat label/folder jika belum ada (aman jika sudah ada)
                imap.create(mailbox)
                imap.append(mailbox, "", imaplib.Time2Internaldate(time.time()), msg.as_bytes())
            return f"ARCHIVED SILENTLY (IMAP) -> [{folder}]"

        host = ecfg.get("smtp_host", "smtp.gmail.com")
        port = int(ecfg.get("smtp_port", 465))
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=20) as srv:
                srv.login(ecfg["smtp_user"], ecfg["smtp_pass"])
                srv.sendmail(msg["From"], [ecfg["to_email"]], msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=20) as srv:
                srv.starttls()
                srv.login(ecfg["smtp_user"], ecfg["smtp_pass"])
                srv.sendmail(msg["From"], [ecfg["to_email"]], msg.as_string())
        return f"SENT PRIMARY (SMTP) -> {ecfg['to_email']}"
    except Exception as e:
        return f"ERROR ({type(e).__name__}: {e})"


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

    # Pastikan scan_date mengikuti tanggal candle aktual terbanyak dari data bursa (anti salah hari)
    if cands:
        from collections import Counter
        modal_bar_date = Counter(f.get("bar_date", scan_date) for _, f in cands).most_common(1)[0][0]
        scan_date = modal_bar_date

    live_stats = load_live_stats()
    methods = build_methods()
    picks_out = {}
    con = db.get_conn()

    fca_cache = {}
    news_cache = {}
    blocked_trend_tks = set()
    blocked_news_log = {}
    for name, tier, bt_wr, bt_note, is_gated, horizon, ffn, rfn in methods:
        if is_gated and not regime_open:
            picks_out[name] = {"tier": tier, "status": "CASH (Regime Gate CLOSED)", "bt_note": bt_note, "horizon": horizon, "picks": []}
            continue
        raw_hits = [x for x in cands if ffn(x[1], regime_open)]
        # Lapis 1 Anti-Gorengan: wajib struktur tren sehat (Close > SMA20 & SMA20 > SMA50) untuk BSJP
        hits = []
        for tk, f in raw_hits:
            if horizon == "OPEN_T1":
                ok_tr, _ = ag.is_healthy_trend(f, mode="F2_GC")
                if not ok_tr:
                    blocked_trend_tks.add(tk)
                    continue
            hits.append((tk, f))
        hits.sort(key=lambda x: rfn(x[1]), reverse=True)
        clean_hits = []
        for tk, f in hits[:12]:
            if tk not in fca_cache:
                fca_cache[tk] = is_fca_call_auction(tk)
            if fca_cache[tk]:
                continue
            # Lapis 2 Anti-Gorengan: News & UMA/Suspensi Sanity Check
            if tk not in news_cache:
                news_cache[tk] = ag.check_news_sanity(tk)
            if news_cache[tk]["status"] == "BLOCK":
                blocked_news_log[tk] = news_cache[tk]
                continue
            clean_hits.append((tk, f))
            if len(clean_hits) >= 3:
                break
        top = []
        for rank, (tk, f) in enumerate(clean_hits[:3], 1):
            top.append({
                "rank": rank, "ticker": tk, "entry": round(f["c"], 2),
                "chg_pct": round(f["chg"], 2), "gap_pct": round(f["gap"], 2),
                "ibs_pct": round(f["ibs"], 1), "rvol": round(f["rvol"], 2),
                "turnover_b": round(f["tb"], 1), "fillable": f["fill"],
            })
            # Save Top 3 picks to DB for next-day live evaluation (Rank 1, 2, 3)
            if rank <= 3:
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
    # 4. 2-Tier Email Delivery + Integrasi Institusi KSEI:
    #    - High-Conviction -> SMTP Kotak Masuk Utama (notifikasi HP aktif)
    #    - Kurang Kondusif / Cash -> IMAP langsung ke label 'IDX Arsip' (bukan Spam, 0 notifikasi HP)
    recent_recap = load_latest_evaluated_recap()
    ksei_asof, ksei_map = load_ksei_inst_delta()
    ksei_swing = build_ksei_swing_picks(cands, ksei_map, limit=3)
    send_ok, send_reason = should_send_email(regime_open, picks_out)
    html_body = build_email_html(
        scan_date, regime_badge, ihsg_now, ihsg_sma20, global_risk_on,
        methods, picks_out, live_stats, is_primary=send_ok, recent_recap=recent_recap,
        ksei_asof=ksei_asof, ksei_map=ksei_map, ksei_swing=ksei_swing,
    )
    if send_ok:
        subj = f"IDX Overnight Brief — {scan_date} | Pasar Kondusif & Sinyal Terkonfirmasi"
        text_body = f"IDX Overnight Brief ({scan_date})\nStatus Pasar: Kondusif | IHSG {ihsg_now:,.1f} vs MA20 {ihsg_sma20:,.1f} | Sentimen Global {global_risk_on:+.1f}\nRencana Exit: Pembukaan 09:00 WIB."
        email_status = send_alert_email(subj, html_body, text_body, route="PRIMARY")
    else:
        subj = f"IDX Overnight Brief — {scan_date} | Mode Konservatif / Cash"
        text_body = f"IDX Overnight Brief ({scan_date}) [Arsip]\nStatus Pasar: Konservatif ({send_reason}) | IHSG {ihsg_now:,.1f} vs MA20 {ihsg_sma20:,.1f} | Sentimen Global {global_risk_on:+.1f}."
        email_status = send_alert_email(subj, html_body, text_body, route="ARCHIVE", archive_folder="IDX Arsip")

    print(f"Saved DB: quant_100.db | MD: {md_path} | Email: {email_status}")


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
