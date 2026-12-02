#!/usr/bin/env python3
"""
quant_engine/db.py — Dedicated SQLite Database (quant_100.db)
Terpisah total dari PS_AI/data/pintarsaham.db.
Menyimpan histori prediksi 100 metode, hasil evaluasi 3 slot harian
(SLOT_PREOPEN, SLOT_MIDDAY, SLOT_CLOSING), serta leaderboard adaptif.
"""

import json
import os
import sqlite3
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(ENGINE_DIR, "quant_100.db")
WITA = timezone(timedelta(hours=8))


def get_conn() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=15000")
    return con


def init_db():
    con = get_conn()
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            trade_date TEXT NOT NULL,
            slot TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT DEFAULT 'pending_eval',
            macro_json TEXT,
            champion_methods_json TEXT,
            recommended_top5_json TEXT,
            evaluated_at TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            trade_date TEXT NOT NULL,
            slot TEXT NOT NULL,
            method_id TEXT NOT NULL,
            rank INTEGER NOT NULL,
            ticker TEXT NOT NULL,
            entry_price REAL NOT NULL,
            method_score REAL DEFAULT 0,
            meta_json TEXT
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_pred_run ON predictions(run_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_pred_slot_date ON predictions(slot, trade_date)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            trade_date TEXT NOT NULL,
            slot TEXT NOT NULL,
            method_id TEXT NOT NULL,
            evaluated_at TEXT NOT NULL,
            total_picks INTEGER NOT NULL,
            win_count INTEGER NOT NULL,
            win_rate REAL NOT NULL,
            avg_return_pct REAL NOT NULL,
            best_ticker TEXT,
            best_return_pct REAL DEFAULT 0,
            details_json TEXT,
            UNIQUE(run_id, method_id)
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_eval_slot_method ON evaluations(slot, method_id)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS macro_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            captured_at TEXT NOT NULL,
            trade_date TEXT NOT NULL,
            slot TEXT NOT NULL,
            data_json TEXT NOT NULL,
            summary_text TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS lab_experiments (
            exp_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            period TEXT NOT NULL,
            universe_size INTEGER DEFAULT 0,
            trading_days INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            summary_json TEXT,
            md_path TEXT,
            json_path TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS lab_method_metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exp_id TEXT NOT NULL,
            strategy_name TEXT NOT NULL,
            trades INTEGER DEFAULT 0,
            win_rate REAL DEFAULT 0,
            high_1pct_wr REAL DEFAULT 0,
            open_wr REAL DEFAULT 0,
            close_wr REAL DEFAULT 0,
            avg_ret_pct REAL DEFAULT 0,
            cum_ret_pct REAL DEFAULT 0,
            profit_factor REAL DEFAULT 0,
            max_dd_pct REAL DEFAULT 0,
            extra_json TEXT,
            UNIQUE(exp_id, strategy_name)
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_lab_metrics_exp ON lab_method_metrics(exp_id)")
    con.commit()
    con.close()


def now_wita_str() -> str:
    return datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA")


def save_macro_snapshot(trade_date: str, slot: str, data: dict, summary: str):
    con = get_conn()
    con.execute(
        "INSERT INTO macro_snapshots (captured_at, trade_date, slot, data_json, summary_text) VALUES (?, ?, ?, ?, ?)",
        (now_wita_str(), trade_date, slot, json.dumps(data, ensure_ascii=False), summary),
    )
    con.commit()
    con.close()


def save_run_and_predictions(
    run_id: str,
    trade_date: str,
    slot: str,
    macro_data: dict,
    champion_methods: list,
    recommended_top5: list,
    method_picks: dict,
):
    con = get_conn()
    cur = con.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO runs
        (run_id, trade_date, slot, created_at, status, macro_json, champion_methods_json, recommended_top5_json)
        VALUES (?, ?, ?, ?, 'pending_eval', ?, ?, ?)
        """,
        (
            run_id,
            trade_date,
            slot,
            now_wita_str(),
            json.dumps(macro_data, ensure_ascii=False),
            json.dumps(champion_methods, ensure_ascii=False),
            json.dumps(recommended_top5, ensure_ascii=False),
        ),
    )
    cur.execute("DELETE FROM predictions WHERE run_id=?", (run_id,))
    rows = []
    for method_id, picks in method_picks.items():
        for rank, p in enumerate(picks, 1):
            rows.append((
                run_id,
                trade_date,
                slot,
                method_id,
                rank,
                p["ticker"],
                float(p["entry_price"]),
                float(p.get("score", 0.0)),
                json.dumps(p.get("meta", {}), ensure_ascii=False),
            ))
    cur.executemany(
        """
        INSERT INTO predictions
        (run_id, trade_date, slot, method_id, rank, ticker, entry_price, method_score, meta_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    con.commit()
    con.close()


def get_latest_pending_run(slot: str):
    con = get_conn()
    row = con.execute(
        "SELECT * FROM runs WHERE slot=? AND status='pending_eval' ORDER BY created_at DESC LIMIT 1",
        (slot,),
    ).fetchone()
    con.close()
    return dict(row) if row else None


def get_predictions_for_run(run_id: str) -> dict:
    con = get_conn()
    rows = con.execute(
        "SELECT * FROM predictions WHERE run_id=? ORDER BY method_id, rank",
        (run_id,),
    ).fetchall()
    con.close()
    out = {}
    for r in rows:
        out.setdefault(r["method_id"], []).append(dict(r))
    return out


def save_evaluations(run_id: str, trade_date: str, slot: str, eval_rows: list):
    con = get_conn()
    cur = con.cursor()
    ts = now_wita_str()
    cur.executemany(
        """
        INSERT OR REPLACE INTO evaluations
        (run_id, trade_date, slot, method_id, evaluated_at, total_picks, win_count, win_rate, avg_return_pct, best_ticker, best_return_pct, details_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                run_id,
                trade_date,
                slot,
                e["method_id"],
                ts,
                e["total_picks"],
                e["win_count"],
                e["win_rate"],
                e["avg_return_pct"],
                e["best_ticker"],
                e["best_return_pct"],
                json.dumps(e["details"], ensure_ascii=False),
            )
            for e in eval_rows
        ],
    )
    cur.execute("UPDATE runs SET status='evaluated', evaluated_at=? WHERE run_id=?", (ts, run_id))
    con.commit()
    con.close()


def get_slot_leaderboard(slot: str, limit: int = 15, lookback_runs: int = 30) -> list:
    """Ambil peringkat historis metode terbaik khusus untuk slot tertentu (PREOPEN / MIDDAY / CLOSING)."""
    con = get_conn()
    rows = con.execute(
        """
        WITH recent_runs AS (
            SELECT run_id FROM runs WHERE slot=? AND status='evaluated'
            ORDER BY created_at DESC LIMIT ?
        )
        SELECT
            e.method_id,
            COUNT(*) AS runs_tested,
            ROUND(AVG(e.win_rate), 2) AS avg_win_rate,
            ROUND(AVG(e.avg_return_pct), 3) AS avg_return_pct,
            ROUND(AVG(e.win_rate) * 0.4 + AVG(e.avg_return_pct) * 15.0, 3) AS composite_rank
        FROM evaluations e
        JOIN recent_runs rr ON e.run_id = rr.run_id
        WHERE e.slot=?
        GROUP BY e.method_id
        ORDER BY composite_rank DESC, avg_return_pct DESC
        LIMIT ?
        """,
        (slot, lookback_runs, slot, limit),
    ).fetchall()
    con.close()
    return [dict(r) for r in rows]


def get_adaptive_weights(slot: str) -> dict:
    """Kembalikan bobot adaptif per metode dari histori evaluasi slot (default 1.0 jika belum ada histori)."""
    lb = get_slot_leaderboard(slot, limit=100, lookback_runs=20)
    if not lb:
        return {}
    weights = {}
    for idx, row in enumerate(lb):
        # Top 10 champion methods get strong boost (2.5x -> 1.5x); lagging methods stay at 0.5x-1.0x
        if idx < 10 and row["avg_return_pct"] > 0:
            weights[row["method_id"]] = round(2.5 - idx * 0.1, 2)
        elif row["avg_win_rate"] >= 50:
            weights[row["method_id"]] = 1.1
        else:
            weights[row["method_id"]] = 0.6
    return weights


def save_lab_experiment(
    exp_id: str,
    name: str,
    timeframe: str,
    period: str,
    universe_size: int,
    trading_days: int,
    metrics_rows: list,
    summary: dict,
    md_content: str,
    json_path: str = "",
    md_filename: str = "",
) -> str:
    """Simpan hasil eksperimen/backtest ke SQLite (quant_100.db) sekaligus ke file .md di reports/."""
    reports_dir = os.path.join(ENGINE_DIR, "reports")
    os.makedirs(reports_dir, exist_ok=True)
    if not md_filename:
        md_filename = f"{exp_id}.md"
    md_path = os.path.join(reports_dir, md_filename)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)

    con = get_conn()
    cur = con.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO lab_experiments
        (exp_id, name, timeframe, period, universe_size, trading_days, created_at, summary_json, md_path, json_path)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            exp_id,
            name,
            timeframe,
            period,
            int(universe_size),
            int(trading_days),
            now_wita_str(),
            json.dumps(summary, ensure_ascii=False),
            md_path,
            json_path or "",
        ),
    )
    cur.execute("DELETE FROM lab_method_metrics WHERE exp_id=?", (exp_id,))
    cur.executemany(
        """
        INSERT INTO lab_method_metrics
        (exp_id, strategy_name, trades, win_rate, high_1pct_wr, open_wr, close_wr, avg_ret_pct, cum_ret_pct, profit_factor, max_dd_pct, extra_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                exp_id,
                m["strategy_name"],
                int(m.get("trades", 0)),
                float(m.get("win_rate", 0.0)),
                float(m.get("high_1pct_wr", 0.0)),
                float(m.get("open_wr", 0.0)),
                float(m.get("close_wr", 0.0)),
                float(m.get("avg_ret_pct", 0.0)),
                float(m.get("cum_ret_pct", 0.0)),
                float(m.get("profit_factor", 0.0)),
                float(m.get("max_dd_pct", 0.0)),
                json.dumps(m.get("extra", {}), ensure_ascii=False),
            )
            for m in metrics_rows
        ],
    )
    con.commit()
    con.close()
    return md_path


init_db()
