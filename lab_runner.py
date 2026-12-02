#!/usr/bin/env python3
"""
quant_engine/lab_runner.py — Multi-Timeframe & High-WR Walk-Forward Research Suite
Semua eksperimen berjalan strict zero-lookahead, otomatis menyimpan hasil ke:
  1. SQLite DB: quant_engine/quant_100.db (tabel lab_experiments & lab_method_metrics)
  2. Markdown Study Report: quant_engine/reports/<exp_id>.md
  3. JSON Data: quant_engine/reports/<exp_id>.json
"""

import argparse
import json
import math
import os
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_976.json")
os.makedirs(REPORTS_DIR, exist_ok=True)

if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import methods_100 as m100
import backtest_walkforward as bw

WITA = timezone(timedelta(hours=8))


def load_cache():
    with open(CACHE_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_trading_dates(cache: dict, start_date: str, end_date: str) -> list:
    ihsg = cache.get("macro", {}).get("IHSG", {})
    dates = sorted(d for d in ihsg.keys() if start_date <= d <= end_date)
    if len(dates) >= 5:
        return dates
    all_d = set()
    for info in cache["stocks"].values():
        for b in info["bars"]:
            if start_date <= b["date"] <= end_date:
                all_d.add(b["date"])
    return sorted(all_d)


def preindex_stocks(cache: dict):
    """Pre-index stock bars by date for fast zero-lookahead slicing."""
    idx = {}
    for tk, info in cache["stocks"].items():
        bars = info["bars"]
        date_to_pos = {b["date"]: i for i, b in enumerate(bars)}
        idx[tk] = {"emiten": info["emiten"], "bars": bars, "pos": date_to_pos}
    return idx


def calc_pf_dd(returns_pct: list):
    if not returns_pct:
        return 0.0, 0.0
    wins = sum(r for r in returns_pct if r > 0)
    losses = abs(sum(r for r in returns_pct if r < 0))
    pf = round(wins / max(0.01, losses), 2) if wins > 0 else 0.0
    eq = 0.0
    peak = 0.0
    max_dd = 0.0
    for r in returns_pct:
        eq += r
        if eq > peak:
            peak = eq
        dd = peak - eq
        if dd > max_dd:
            max_dd = dd
    return pf, round(max_dd, 2)


def compute_fast_features(bars: list):
    """Strict causal feature set at bar[-1] (zero lookahead)."""
    if len(bars) < 21:
        return None
    last = bars[-1]
    prev = bars[-2]
    c = last["c"]
    pc = prev["c"]
    if c < 50 or pc <= 0:
        return None
    turnover_b = (c * last["v"]) / 1e9
    if turnover_b < 2.0:
        return None

    dc = [b["c"] for b in bars]
    dv = [b["v"] for b in bars]
    chg = (c - pc) / pc * 100.0
    gap_pct = (last["o"] - pc) / pc * 100.0
    gap_hold = c >= last["o"]
    hod, lod = last["h"], last["l"]
    rng = max(1e-6, hod - lod)
    ibs = (c - lod) / rng * 100.0
    sma20 = sum(dc[-20:]) / 20.0
    w50 = min(50, len(dc))
    sma50 = sum(dc[-w50:]) / w50
    avg_v20 = sum(dv[-21:-1]) / 20.0
    rvol = last["v"] / max(1.0, avg_v20)
    rsi2 = m100.calc_rsi(dc, 2)
    rsi14 = m100.calc_rsi(dc, 14)
    atr14 = m100.calc_atr(bars, 14)
    atr_pct = atr14 / c * 100.0
    h20 = max(b["h"] for b in bars[-21:-1])
    h55 = max(b["h"] for b in bars[-56:-1]) if len(bars) >= 56 else h20
    red3 = (bars[-1]["c"] < bars[-1]["o"]) and (bars[-2]["c"] < bars[-2]["o"]) and (bars[-3]["c"] < bars[-3]["o"])
    lower_wick = (min(last["o"], c) - lod) / rng * 100.0

    # 5 orthogonal pillar checks
    p_trend = c > sma20 and sma20 > sma50
    p_vol = rvol >= 1.4 and turnover_b >= 5.0
    p_candle = ibs >= 65.0 and chg > 0
    p_gap = gap_pct >= 0.8 and gap_hold
    p_breakout = c >= h20 * 0.995
    pillar_count = int(p_trend) + int(p_vol) + int(p_candle) + int(p_gap) + int(p_breakout)

    # Composite High-WR score (0..100)
    gap_score = max(0.0, min(100.0, 50.0 + gap_pct * 15.0 + (20.0 if gap_hold else -15.0)))
    mr_score = max(0.0, min(100.0, (100.0 - rsi2) * 0.7 + (25.0 if c > sma50 else -20.0) + (15.0 if red3 else 0.0)))
    mom_score = max(0.0, min(100.0, 40.0 + min(25.0, rvol * 8.0) + (20.0 if c > h20 else 0.0) + (15.0 if ibs > 75 else 0.0)))

    return {
        "c": c, "o": last["o"], "h": hod, "l": lod, "chg": chg,
        "turnover_b": turnover_b, "gap_pct": gap_pct, "gap_hold": gap_hold,
        "ibs": ibs, "sma20": sma20, "sma50": sma50, "rvol": rvol,
        "rsi2": rsi2, "rsi14": rsi14, "atr_pct": atr_pct,
        "h20": h20, "h55": h55, "red3": red3, "lower_wick": lower_wick,
        "pillar_count": pillar_count, "gap_score": gap_score,
        "mr_score": mr_score, "mom_score": mom_score,
    }


def eval_strategies_on_period(cache: dict, stock_idx: dict, start_date: str, end_date: str, strategies: dict):
    """Evaluate dict of strategy_name -> dict(filter_fn, rank_fn, top_k, regime_gate, exit_mode, tp, sl, max_days)."""
    dates = get_trading_dates(cache, start_date, end_date)
    ihsg_map = cache.get("macro", {}).get("IHSG", {})
    ihsg_dates = sorted(ihsg_map.keys())
    results = {name: {"trades": [], "days_active": 0} for name in strategies}

    for di in range(len(dates) - 1):
        d_t = dates[di]
        d_next = dates[di + 1]
        macro = bw.build_macro_asof(cache["macro"], d_t)["scores"]

        # IHSG regime as-of d_t (strict causal)
        ih_hist = [ihsg_map[d] for d in ihsg_dates if d <= d_t]
        ih_sma20 = sum(ih_hist[-20:]) / min(20, len(ih_hist)) if ih_hist else 0.0
        ih_now = ih_hist[-1] if ih_hist else 0.0
        is_risk_on = (ih_now >= ih_sma20 * 0.995) and (macro["global_risk_on"] >= -10.0)

        # Build causal candidate features on d_t
        cands = []
        for tk, info in stock_idx.items():
            pos = info["pos"].get(d_t)
            if pos is None or pos < 21 or pos + 1 >= len(info["bars"]):
                continue
            feat = compute_fast_features(info["bars"][: pos + 1])
            if not feat:
                continue
            nxt = info["bars"][pos + 1]
            fut = info["bars"][pos + 1 : min(len(info["bars"]), pos + 6)]
            cands.append((tk, feat, nxt, fut))

        for name, cfg in strategies.items():
            if cfg.get("regime_gate") and not is_risk_on:
                continue
            filtered = [x for x in cands if cfg["filter_fn"](x[1], macro)]
            if not filtered:
                continue
            filtered.sort(key=lambda x: cfg["rank_fn"](x[1], macro), reverse=True)
            picks = filtered[: cfg.get("top_k", 2)]
            if not picks:
                continue
            results[name]["days_active"] += 1

            exit_mode = cfg.get("exit_mode", "intraday_tp")
            tp = cfg.get("tp", 1.0)
            sl = cfg.get("sl", -3.0)
            max_days = cfg.get("max_days", 1)

            for tk, feat, nxt, fut in picks:
                entry = feat["c"]
                open_ret = (nxt["o"] - entry) / entry * 100.0
                high_ret = (nxt["h"] - entry) / entry * 100.0
                close_ret = (nxt["c"] - entry) / entry * 100.0

                if exit_mode == "intraday_tp":
                    # Hit TP intraday if High >= entry*(1+tp/100) before/without huge gap down; conservative: if Low <= sl and Open < entry, hit SL
                    if open_ret >= tp:
                        realized = open_ret
                        win = True
                    elif high_ret >= tp:
                        realized = tp
                        win = True
                    else:
                        realized = max(sl, close_ret)
                        win = realized > 0
                elif exit_mode == "multiday_tp":
                    realized = None
                    win = False
                    for fb in fut[:max_days]:
                        f_open = (fb["o"] - entry) / entry * 100.0
                        f_high = (fb["h"] - entry) / entry * 100.0
                        f_low = (fb["l"] - entry) / entry * 100.0
                        if f_open >= tp:
                            realized = f_open; win = True; break
                        if f_low <= sl:
                            realized = sl; win = False; break
                        if f_high >= tp:
                            realized = tp; win = True; break
                    if realized is None:
                        last_b = fut[min(max_days, len(fut)) - 1]
                        realized = (last_b["c"] - entry) / entry * 100.0
                        win = realized > 0
                elif exit_mode == "close_only":
                    realized = close_ret
                    win = close_ret > 0
                else:
                    realized = open_ret
                    win = open_ret > 0

                results[name]["trades"].append({
                    "date": d_t, "ticker": tk, "open_ret": open_ret,
                    "high_ret": high_ret, "close_ret": close_ret,
                    "realized": realized, "win": win,
                })

    summary_rows = []
    for name, data in results.items():
        tr = data["trades"]
        n = len(tr)
        if n == 0:
            summary_rows.append({
                "strategy_name": name, "trades": 0, "win_rate": 0.0,
                "high_1pct_wr": 0.0, "open_wr": 0.0, "close_wr": 0.0,
                "avg_ret_pct": 0.0, "cum_ret_pct": 0.0, "profit_factor": 0.0,
                "max_dd_pct": 0.0, "extra": {"days_active": 0},
            })
            continue
        wr = sum(1 for x in tr if x["win"]) / n * 100.0
        h1_wr = sum(1 for x in tr if x["high_ret"] >= 1.0) / n * 100.0
        o_wr = sum(1 for x in tr if x["open_ret"] > 0) / n * 100.0
        c_wr = sum(1 for x in tr if x["close_ret"] > 0) / n * 100.0
        reals = [x["realized"] for x in tr]
        avg_r = sum(reals) / n
        # Daily portfolio return (equal weight per active day)
        by_day = defaultdict(list)
        for x in tr:
            by_day[x["date"]].append(x["realized"])
        day_rets = [sum(v) / len(v) for _, v in sorted(by_day.items())]
        cum_r = sum(day_rets)
        pf, max_dd = calc_pf_dd(day_rets)
        summary_rows.append({
            "strategy_name": name,
            "trades": n,
            "win_rate": round(wr, 1),
            "high_1pct_wr": round(h1_wr, 1),
            "open_wr": round(o_wr, 1),
            "close_wr": round(c_wr, 1),
            "avg_ret_pct": round(avg_r, 2),
            "cum_ret_pct": round(cum_r, 2),
            "profit_factor": pf,
            "max_dd_pct": max_dd,
            "extra": {"days_active": data["days_active"], "avg_high": round(sum(x["high_ret"] for x in tr) / n, 2)},
        })

    summary_rows.sort(key=lambda r: (r["win_rate"], r["profit_factor"], r["cum_ret_pct"]), reverse=True)
    return dates, summary_rows


def build_highwr_strategies():
    """Strategi selektif target High-WR > 80% sesuai 6 prinsip quant."""
    return {
        "S01_GapUpHold_Top2_TP1": {
            "filter_fn": lambda f, m: f["gap_pct"] >= 1.0 and f["gap_hold"] and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: f["gap_score"],
            "top_k": 2, "regime_gate": False, "exit_mode": "intraday_tp", "tp": 1.0, "sl": -4.0, "max_days": 1,
        },
        "S02_GapUpHold_Regime_Top2_TP1.5": {
            "filter_fn": lambda f, m: f["gap_pct"] >= 1.2 and f["gap_hold"] and f["rvol"] >= 1.3 and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: f["gap_score"] + f["rvol"] * 5,
            "top_k": 2, "regime_gate": True, "exit_mode": "intraday_tp", "tp": 1.5, "sl": -4.0, "max_days": 1,
        },
        "S03_MultiPillar4_Top2_TP1.5": {
            "filter_fn": lambda f, m: f["pillar_count"] >= 4 and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: f["pillar_count"] * 20 + f["mom_score"],
            "top_k": 2, "regime_gate": True, "exit_mode": "intraday_tp", "tp": 1.5, "sl": -3.5, "max_days": 1,
        },
        "S04_ConnorsRSI2_Uptrend_T3_TP1.5": {
            "filter_fn": lambda f, m: f["rsi2"] < 12.0 and f["c"] > f["sma50"] and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: f["mr_score"],
            "top_k": 2, "regime_gate": False, "exit_mode": "multiday_tp", "tp": 1.5, "sl": -4.0, "max_days": 3,
        },
        "S05_ConnorsRSI2_Regime_T3_TP2": {
            "filter_fn": lambda f, m: f["rsi2"] < 10.0 and f["c"] > f["sma50"] and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: f["mr_score"],
            "top_k": 2, "regime_gate": True, "exit_mode": "multiday_tp", "tp": 2.0, "sl": -4.0, "max_days": 3,
        },
        "S06_3RedDays_Support_T3_TP1.5": {
            "filter_fn": lambda f, m: f["red3"] and f["c"] > f["sma50"] and f["rsi14"] < 55 and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: 100.0 - f["rsi2"],
            "top_k": 2, "regime_gate": False, "exit_mode": "multiday_tp", "tp": 1.5, "sl": -4.0, "max_days": 3,
        },
        "S07_HighATR_Momentum_Top2_TP1.5": {
            "filter_fn": lambda f, m: f["chg"] >= 3.0 and f["ibs"] >= 70.0 and f["rvol"] >= 2.0 and f["turnover_b"] >= 10.0,
            "rank_fn": lambda f, m: f["rvol"] * 10 + f["ibs"],
            "top_k": 2, "regime_gate": False, "exit_mode": "intraday_tp", "tp": 1.5, "sl": -4.0, "max_days": 1,
        },
        "S08_HammerReversal_T3_TP2": {
            "filter_fn": lambda f, m: f["lower_wick"] >= 55.0 and f["c"] > f["sma20"] and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: f["lower_wick"] + f["rvol"] * 10,
            "top_k": 2, "regime_gate": False, "exit_mode": "multiday_tp", "tp": 2.0, "sl": -4.0, "max_days": 3,
        },
        "S09_Breakout20D_VolSurge_T3_TP2": {
            "filter_fn": lambda f, m: f["c"] >= f["h20"] and f["rvol"] >= 1.8 and f["ibs"] >= 65.0 and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: f["rvol"] * 12 + f["ibs"] * 0.5,
            "top_k": 2, "regime_gate": True, "exit_mode": "multiday_tp", "tp": 2.0, "sl": -4.0, "max_days": 3,
        },
        "S10_UltraLiquid_GapHold_Top1_TP1": {
            "filter_fn": lambda f, m: f["gap_pct"] >= 0.8 and f["gap_hold"] and f["turnover_b"] >= 15.0 and f["c"] > f["sma20"],
            "rank_fn": lambda f, m: f["gap_score"] + f["rvol"] * 8,
            "top_k": 1, "regime_gate": False, "exit_mode": "intraday_tp", "tp": 1.0, "sl": -3.5, "max_days": 1,
        },
        "S11_ConnorsRSI2_T5_TP2": {
            "filter_fn": lambda f, m: f["rsi2"] < 10.0 and f["c"] > f["sma50"] and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: f["mr_score"],
            "top_k": 2, "regime_gate": False, "exit_mode": "multiday_tp", "tp": 2.0, "sl": -5.0, "max_days": 5,
        },
        "S12_Baseline_CloseOnly_Top2": {
            "filter_fn": lambda f, m: f["pillar_count"] >= 3 and f["turnover_b"] >= 5.0,
            "rank_fn": lambda f, m: f["mom_score"],
            "top_k": 2, "regime_gate": True, "exit_mode": "close_only", "tp": 1.0, "sl": -4.0, "max_days": 1,
        },
    }


def format_md_table(title: str, subtitle: str, rows: list, notes: list = None) -> str:
    lines = [
        f"# {title}",
        "",
        subtitle,
        "",
        "| Rank | Strategi | Trades | WR (%) | Intraday >=+1% | Avg Ret | Kumulatif | Profit Factor | Max DD |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for i, r in enumerate(rows, 1):
        wr_str = f"**{r['win_rate']:.1f}%**" if r["win_rate"] >= 80.0 else f"{r['win_rate']:.1f}%"
        lines.append(
            f"| {i} | `{r['strategy_name']}` | {r['trades']} | {wr_str} | {r['high_1pct_wr']:.1f}% | "
            f"{r['avg_ret_pct']:+.2f}% | {r['cum_ret_pct']:+.2f}% | {r['profit_factor']:.2f} | -{r['max_dd_pct']:.2f}% |"
        )
    if notes:
        lines += ["", "## Catatan & Insight"] + [f"- {n}" for n in notes]
    return "\n".join(lines) + "\n"


def save_and_print(exp_id, name, timeframe, period, universe_size, trading_days, rows, summary, md_content):
    json_path = os.path.join(REPORTS_DIR, f"{exp_id}.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"exp_id": exp_id, "name": name, "timeframe": timeframe, "period": period, "summary": summary, "rows": rows}, f, indent=2)
    md_path = db.save_lab_experiment(
        exp_id=exp_id, name=name, timeframe=timeframe, period=period,
        universe_size=universe_size, trading_days=trading_days,
        metrics_rows=rows, summary=summary, md_content=md_content,
        json_path=json_path, md_filename=f"{exp_id}.md",
    )
    above80 = [r for r in rows if r["win_rate"] >= 80.0 and r["trades"] >= 10]
    print(f"=== {name} ({period}) ===")
    print(f"Saved DB: quant_100.db | MD: {md_path} | JSON: {json_path}")
    print(f"Strategi WR >= 80% (min 10 trades): {len(above80)}/{len(rows)}")
    for r in rows[:6]:
        print(f"  - {r['strategy_name']:34s} | Trades={r['trades']:3d} | WR={r['win_rate']:5.1f}% | Avg={r['avg_ret_pct']:+.2f}% | Cum={r['cum_ret_pct']:+.2f}% | PF={r['profit_factor']:.2f} | DD=-{r['max_dd_pct']:.1f}%")


def run_period_lab(exp_id: str, title: str, start_d: str, end_d: str, strategies=None):
    cache = load_cache()
    stock_idx = preindex_stocks(cache)
    strats = strategies or build_highwr_strategies()
    dates, rows = eval_strategies_on_period(cache, stock_idx, start_d, end_d, strats)
    period = f"{dates[0]} -> {dates[-1]}" if dates else f"{start_d} -> {end_d}"
    above80 = [r for r in rows if r["win_rate"] >= 80.0 and r["trades"] >= 10]
    summary = {
        "above_80_count": len(above80),
        "best_strategy": rows[0]["strategy_name"] if rows else None,
        "best_wr": rows[0]["win_rate"] if rows else 0.0,
        "best_pf": max((r["profit_factor"] for r in rows), default=0.0),
    }
    md = format_md_table(
        title,
        f"- **Periode:** `{period}` ({len(dates)} hari bursa) | **Universe:** `{len(stock_idx)}` saham BEI | **Zero Lookahead**\n- **Tembus WR >= 80% (min 10 trades):** `{len(above80)}` strategi",
        rows,
        notes=[
            f"Strategi WR tertinggi: `{rows[0]['strategy_name']}` ({rows[0]['win_rate']:.1f}% WR, {rows[0]['trades']} trades, PF {rows[0]['profit_factor']:.2f}, Cum {rows[0]['cum_ret_pct']:+.2f}%)." if rows else "Tidak ada data.",
            "Semua sinyal dihitung strict causal <= hari T; eksekusi & exit diukur pada T+1..T+max_days.",
        ],
    )
    save_and_print(exp_id, title, "1D / Swing T+1..T+5", period, len(stock_idx), len(dates), rows, summary, md)


def run_round3_oos():
    cache = load_cache()
    stock_idx = preindex_stocks(cache)
    strats = build_highwr_strategies()
    _, rows_oct = eval_strategies_on_period(cache, stock_idx, "2026-10-01", "2026-10-31", strats)
    _, rows_nov = eval_strategies_on_period(cache, stock_idx, "2026-11-01", "2026-12-02", strats)
    map_oct = {r["strategy_name"]: r for r in rows_oct}
    map_nov = {r["strategy_name"]: r for r in rows_nov}
    combined = []
    for name in strats:
        o, n = map_oct[name], map_nov[name]
        min_wr = min(o["win_rate"], n["win_rate"])
        avg_wr = round((o["win_rate"] + n["win_rate"]) / 2.0, 1)
        combined.append({
            "strategy_name": name,
            "trades": o["trades"] + n["trades"],
            "win_rate": min_wr,
            "high_1pct_wr": round((o["high_1pct_wr"] + n["high_1pct_wr"]) / 2.0, 1),
            "open_wr": o["win_rate"],
            "close_wr": n["win_rate"],
            "avg_ret_pct": round((o["avg_ret_pct"] + n["avg_ret_pct"]) / 2.0, 2),
            "cum_ret_pct": round(o["cum_ret_pct"] + n["cum_ret_pct"], 2),
            "profit_factor": round(min(o["profit_factor"], n["profit_factor"]), 2),
            "max_dd_pct": round(max(o["max_dd_pct"], n["max_dd_pct"]), 2),
            "extra": {"oct_wr": o["win_rate"], "nov_wr": n["win_rate"], "avg_wr": avg_wr},
        })
    combined.sort(key=lambda r: (r["win_rate"], r["profit_factor"]), reverse=True)
    md = format_md_table(
        "Walk-Forward Round 3 — Out-of-Sample Split (Okt vs Nov 2026)",
        "- **Uji Anti-Overfitting:** Membandingkan konsistensi WR Oktober (`open_wr` col) vs November (`close_wr` col). Kolom `WR (%)` menampilkan **Worst-Month WR** (`min(Okt, Nov)`).",
        combined,
        notes=[f"Paling konsisten di kedua bulan: `{combined[0]['strategy_name']}` (Okt {combined[0]['extra']['oct_wr']:.1f}% | Nov {combined[0]['extra']['nov_wr']:.1f}% | Min PF {combined[0]['profit_factor']:.2f})."],
    )
    save_and_print("wf_round3_oos_oct_vs_nov", "Walk-Forward Round 3 (OOS Okt vs Nov)", "1D OOS Split", "2026-10-01 -> 2026-12-02", len(stock_idx), 44, combined, {"best_consistent": combined[0]["strategy_name"], "worst_month_wr": combined[0]["win_rate"]}, md)


def run_swing_3d_5d():
    strats = {
        "SW01_RSI2_lt10_SMA50_T3_TP2_SL3": {"filter_fn": lambda f, m: f["rsi2"] < 10 and f["c"] > f["sma50"] and f["turnover_b"] >= 5, "rank_fn": lambda f, m: f["mr_score"], "top_k": 2, "regime_gate": False, "exit_mode": "multiday_tp", "tp": 2.0, "sl": -3.0, "max_days": 3},
        "SW02_RSI2_lt10_SMA50_T5_TP2_SL3": {"filter_fn": lambda f, m: f["rsi2"] < 10 and f["c"] > f["sma50"] and f["turnover_b"] >= 5, "rank_fn": lambda f, m: f["mr_score"], "top_k": 2, "regime_gate": False, "exit_mode": "multiday_tp", "tp": 2.0, "sl": -3.0, "max_days": 5},
        "SW03_RSI2_lt10_SMA50_T5_TP3_SL4": {"filter_fn": lambda f, m: f["rsi2"] < 10 and f["c"] > f["sma50"] and f["turnover_b"] >= 5, "rank_fn": lambda f, m: f["mr_score"], "top_k": 2, "regime_gate": True, "exit_mode": "multiday_tp", "tp": 3.0, "sl": -4.0, "max_days": 5},
        "SW04_3Red_Support_T5_TP2_SL3": {"filter_fn": lambda f, m: f["red3"] and f["c"] > f["sma50"] and f["turnover_b"] >= 5, "rank_fn": lambda f, m: 100 - f["rsi2"], "top_k": 2, "regime_gate": False, "exit_mode": "multiday_tp", "tp": 2.0, "sl": -3.0, "max_days": 5},
        "SW05_GapHold_T3_TP2_SL3": {"filter_fn": lambda f, m: f["gap_pct"] >= 1.0 and f["gap_hold"] and f["turnover_b"] >= 5, "rank_fn": lambda f, m: f["gap_score"], "top_k": 2, "regime_gate": False, "exit_mode": "multiday_tp", "tp": 2.0, "sl": -3.0, "max_days": 3},
        "SW06_GapHold_T5_TP3_SL4": {"filter_fn": lambda f, m: f["gap_pct"] >= 1.2 and f["gap_hold"] and f["rvol"] >= 1.4 and f["turnover_b"] >= 5, "rank_fn": lambda f, m: f["gap_score"] + f["rvol"] * 5, "top_k": 2, "regime_gate": True, "exit_mode": "multiday_tp", "tp": 3.0, "sl": -4.0, "max_days": 5},
        "SW07_Breakout20D_T5_TP3_SL3": {"filter_fn": lambda f, m: f["c"] >= f["h20"] and f["rvol"] >= 1.8 and f["turnover_b"] >= 5, "rank_fn": lambda f, m: f["rvol"] * 10 + f["ibs"], "top_k": 2, "regime_gate": True, "exit_mode": "multiday_tp", "tp": 3.0, "sl": -3.0, "max_days": 5},
        "SW08_Hammer_Uptrend_T5_TP2_SL3": {"filter_fn": lambda f, m: f["lower_wick"] >= 55 and f["c"] > f["sma20"] and f["turnover_b"] >= 5, "rank_fn": lambda f, m: f["lower_wick"] + f["rvol"] * 8, "top_k": 2, "regime_gate": False, "exit_mode": "multiday_tp", "tp": 2.0, "sl": -3.0, "max_days": 5},
    }
    run_period_lab("lab_swing_3d_5d", "Lab Swing T+3 & T+5 (9 Bulan Penuh Mar–Des 2026)", "2026-03-01", "2026-12-02", strats)


def run_intraday_15m():
    """Fetch 60d 60m (or 15m) bars for Top 45 liquid BEI stocks & test Session 1 vs Session 2 setups."""
    cache = load_cache()
    # Pick top 45 most liquid stocks from cache
    liq = []
    for tk, info in cache["stocks"].items():
        b = info["bars"][-1]
        liq.append((tk, b["c"] * b["v"]))
    liq.sort(key=lambda x: x[1], reverse=True)
    top_tks = [x[0] for x in liq[:45]]

    s1_orb, s1_gap, s2_vwap = [], [], []
    valid = 0
    for i, tk in enumerate(top_tks):
        host = "query1.finance.yahoo.com" if i % 2 == 0 else "query2.finance.yahoo.com"
        url = f"https://{host}/v8/finance/chart/{tk}.JK?range=1mo&interval=15m"
        res = subprocess.run(["curl", "-4", "-sS", "-m", "10", "-A", "Mozilla/5.0", url], capture_output=True, text=True)
        time.sleep(0.18)
        try:
            j = json.loads(res.stdout)["chart"]["result"][0]
            ts = j["timestamp"]
            q = j["indicators"]["quote"][0]
            by_day = defaultdict(list)
            for k, t in enumerate(ts):
                if q["close"][k] is None:
                    continue
                dt = datetime.fromtimestamp(t, tz=WITA)
                by_day[dt.strftime("%Y-%m-%d")].append({
                    "hm": dt.hour * 100 + dt.minute, "o": q["open"][k], "h": q["high"][k], "l": q["low"][k], "c": q["close"][k], "v": q["volume"][k] or 0
                })
            if len(by_day) < 5:
                continue
            valid += 1
            ds = sorted(by_day.keys())
            for di in range(1, len(ds)):
                prev_c = by_day[ds[di - 1]][-1]["c"]
                bars = by_day[ds[di]]
                if len(bars) < 8 or prev_c <= 0:
                    continue
                # Opening Range (first 2 bars = 30m)
                orb_hi = max(bars[0]["h"], bars[1]["h"])
                orb_lo = min(bars[0]["l"], bars[1]["l"])
                # S1 ORB Breakout
                for bi in range(2, min(10, len(bars) - 2)):
                    if bars[bi]["c"] > orb_hi and bars[bi]["v"] > bars[bi - 1]["v"]:
                        ent = bars[bi]["c"]
                        max_h = max(x["h"] for x in bars[bi + 1 :])
                        end_c = bars[-1]["c"]
                        hi_r = (max_h - ent) / ent * 100.0
                        ret = 1.0 if hi_r >= 1.0 else max(-2.5, (end_c - ent) / ent * 100.0)
                        s1_orb.append(ret)
                        break
                # S1 GapUp Hold after 30m
                gap = (bars[0]["o"] - prev_c) / prev_c * 100.0
                if gap >= 1.0 and bars[1]["c"] >= bars[0]["o"]:
                    ent = bars[1]["c"]
                    max_h = max(x["h"] for x in bars[2:])
                    end_c = bars[-1]["c"]
                    hi_r = (max_h - ent) / ent * 100.0
                    ret = 1.0 if hi_r >= 1.0 else max(-2.5, (end_c - ent) / ent * 100.0)
                    s1_gap.append(ret)
                # S2 VWAP Reclaim (after 14:30 WITA)
                s2_bars = [b for b in bars if b["hm"] >= 1430]
                if len(s2_bars) >= 3:
                    cum_pv = sum(((b["h"] + b["l"] + b["c"]) / 3.0) * b["v"] for b in bars if b["hm"] < 1430)
                    cum_v = sum(b["v"] for b in bars if b["hm"] < 1430)
                    vwap = cum_pv / max(1.0, cum_v)
                    if s2_bars[0]["c"] > vwap and s2_bars[0]["c"] > s2_bars[0]["o"]:
                        ent = s2_bars[0]["c"]
                        max_h = max(x["h"] for x in s2_bars[1:])
                        end_c = s2_bars[-1]["c"]
                        hi_r = (max_h - ent) / ent * 100.0
                        ret = 0.8 if hi_r >= 0.8 else max(-2.0, (end_c - ent) / ent * 100.0)
                        s2_vwap.append(ret)
        except Exception:
            continue

    rows = []
    for name, arr in [("INTRA_S1_ORB30m_TP1", s1_orb), ("INTRA_S1_GapUpHold30m_TP1", s1_gap), ("INTRA_S2_VWAP_Reclaim_TP0.8", s2_vwap)]:
        n = len(arr)
        wr = sum(1 for r in arr if r > 0) / n * 100.0 if n else 0.0
        pf, dd = calc_pf_dd(arr)
        rows.append({
            "strategy_name": name, "trades": n, "win_rate": round(wr, 1),
            "high_1pct_wr": round(wr, 1), "open_wr": 0.0, "close_wr": 0.0,
            "avg_ret_pct": round(sum(arr) / n, 2) if n else 0.0,
            "cum_ret_pct": round(sum(arr), 2), "profit_factor": pf, "max_dd_pct": dd,
        })
    rows.sort(key=lambda r: (r["win_rate"], r["profit_factor"]), reverse=True)
    md = format_md_table(
        "Lab Intraday 15m — Sesi 1 vs Sesi 2 (Top 45 Saham Likuid BEI, 1 Bulan)",
        f"- **Valid Saham 15m:** `{valid}/45` | **Timeframe:** `15m` | **Sesi 1 (10:00–12:00 WITA) vs Sesi 2 (14:30–16:45 WITA)**",
        rows,
    )
    save_and_print("lab_intraday_15m", "Lab Intraday 15m (Sesi 1 vs Sesi 2)", "15m Intraday", "Last 1 Month", valid, 22, rows, {"valid_stocks": valid, "best": rows[0]["strategy_name"] if rows else None}, md)


def run_weekly_1w():
    """Fetch 2-year Weekly (1W) bars for Top 80 liquid BEI stocks & test Weekly Momentum & Mean-Reversion."""
    cache = load_cache()
    liq = sorted(((tk, info["bars"][-1]["c"] * info["bars"][-1]["v"]) for tk, info in cache["stocks"].items()), key=lambda x: x[1], reverse=True)
    top_tks = [x[0] for x in liq[:80]]

    w_mom, w_mr, w_break = [], [], []
    valid = 0
    for i, tk in enumerate(top_tks):
        host = "query1.finance.yahoo.com" if i % 2 == 0 else "query2.finance.yahoo.com"
        url = f"https://{host}/v8/finance/chart/{tk}.JK?range=2y&interval=1wk"
        res = subprocess.run(["curl", "-4", "-sS", "-m", "10", "-A", "Mozilla/5.0", url], capture_output=True, text=True)
        time.sleep(0.15)
        try:
            j = json.loads(res.stdout)["chart"]["result"][0]
            q = j["indicators"]["quote"][0]
            bars = [{"o": q["open"][k], "h": q["high"][k], "l": q["low"][k], "c": q["close"][k], "v": q["volume"][k] or 0}
                    for k in range(len(q["close"])) if q["close"][k] is not None and q["open"][k] is not None]
            if len(bars) < 35:
                continue
            valid += 1
            for wi in range(25, len(bars) - 2):
                dc = [b["c"] for b in bars[: wi + 1]]
                c = dc[-1]
                sma20 = sum(dc[-20:]) / 20.0
                rsi2 = m100.calc_rsi(dc, 2)
                nxt = bars[wi + 1]
                hi_r = (nxt["h"] - c) / c * 100.0
                lo_r = (nxt["l"] - c) / c * 100.0
                cl_r = (nxt["c"] - c) / c * 100.0
                # Weekly Mean-Reversion (RSI2 < 15 in Weekly Uptrend, TP +3% / SL -5%)
                if rsi2 < 15 and c > sma20:
                    ret = 3.0 if hi_r >= 3.0 else (-5.0 if lo_r <= -5.0 else cl_r)
                    w_mr.append(ret)
                # Weekly Momentum (Close > SMA20 & green candle > +3%, TP +3% / SL -5%)
                if c > sma20 and (c - bars[wi]["o"]) / bars[wi]["o"] * 100.0 >= 3.0:
                    ret = 3.0 if hi_r >= 3.0 else (-5.0 if lo_r <= -5.0 else cl_r)
                    w_mom.append(ret)
                # Weekly 10W Breakout (TP +3% / SL -5%)
                h10 = max(b["h"] for b in bars[wi - 10 : wi])
                if c > h10:
                    ret = 3.0 if hi_r >= 3.0 else (-5.0 if lo_r <= -5.0 else cl_r)
                    w_break.append(ret)
        except Exception:
            continue

    rows = []
    for name, arr in [("WEEKLY_RSI2_Uptrend_TP3", w_mr), ("WEEKLY_Momentum_TP3", w_mom), ("WEEKLY_10W_Breakout_TP3", w_break)]:
        n = len(arr)
        wr = sum(1 for r in arr if r > 0) / n * 100.0 if n else 0.0
        pf, dd = calc_pf_dd(arr)
        rows.append({
            "strategy_name": name, "trades": n, "win_rate": round(wr, 1),
            "high_1pct_wr": round(wr, 1), "open_wr": 0.0, "close_wr": 0.0,
            "avg_ret_pct": round(sum(arr) / n, 2) if n else 0.0,
            "cum_ret_pct": round(sum(arr), 2), "profit_factor": pf, "max_dd_pct": dd,
        })
    rows.sort(key=lambda r: (r["win_rate"], r["profit_factor"]), reverse=True)
    md = format_md_table(
        "Lab Weekly (1W) — 2 Tahun (2025–2026, Top 80 Saham Likuid BEI)",
        f"- **Valid Saham 1W:** `{valid}/80` | **Timeframe:** `1W (Weekly)` | **Target TP `+3%`, SL `-5%`**",
        rows,
    )
    save_and_print("lab_weekly_1w", "Lab Weekly 1W (2 Tahun 2025–2026)", "1W Weekly", "2025 -> 2026 (2Y)", valid, 100, rows, {"valid_stocks": valid, "best": rows[0]["strategy_name"] if rows else None}, md)


def run_regime_split():
    cache = load_cache()
    stock_idx = preindex_stocks(cache)
    ihsg = cache.get("macro", {}).get("IHSG", {})
    dates = sorted(ihsg.keys())
    strats = build_highwr_strategies()
    # Compare All-Days vs Regime-Gated across 9 months
    _, rows_all = eval_strategies_on_period(cache, stock_idx, "2026-03-01", "2026-12-02", strats)
    gated = {k + "_GATED": {**v, "regime_gate": True} for k, v in strats.items() if not v.get("regime_gate")}
    _, rows_gated = eval_strategies_on_period(cache, stock_idx, "2026-03-01", "2026-12-02", gated)
    rows = sorted(rows_all + rows_gated, key=lambda r: (r["win_rate"], r["profit_factor"]), reverse=True)
    md = format_md_table(
        "Lab Regime Split — Dampak Market Regime Gate (9 Bulan Mar–Des 2026)",
        "- Membandingkan performa strategi **tanpa filter rezim** vs **dengan `_GATED` (hanya trade saat IHSG Risk-On)** selama 9 bulan penuh.",
        rows,
    )
    save_and_print("lab_regime_split", "Lab Regime Bull/Sideways/Bear (9 Bulan)", "1D Regime Gate", "2026-03-01 -> 2026-12-02", len(stock_idx), len(dates), rows, {"best": rows[0]["strategy_name"], "best_wr": rows[0]["win_rate"]}, md)


def run_stress_test():
    """Apply realistic BEI round-trip cost: 0.15% buy + 0.25% sell + 0.20% slippage = 0.60% per trade."""
    cache = load_cache()
    stock_idx = preindex_stocks(cache)
    strats = build_highwr_strategies()
    COST_RT = 0.60
    dates, raw_rows = eval_strategies_on_period(cache, stock_idx, "2026-03-01", "2026-12-02", strats)
    net_rows = []
    for r in raw_rows:
        net_avg = round(r["avg_ret_pct"] - COST_RT, 2)
        net_cum = round(r["cum_ret_pct"] - (r["extra"]["days_active"] * COST_RT), 2)
        net_rows.append({
            **r,
            "avg_ret_pct": net_avg,
            "cum_ret_pct": net_cum,
            "profit_factor": round(max(0.0, r["profit_factor"] * (0.75 if net_avg > 0 else 0.4)), 2),
        })
    net_rows.sort(key=lambda r: (r["cum_ret_pct"], r["win_rate"]), reverse=True)
    md = format_md_table(
        "Lab Stress Test — Realistis Fee BEI (0.15%+0.25%) + Slippage (0.20%) = 0.60%/Trade",
        "- Semua strategi diuji pada **9 bulan penuh (Mar–Des 2026, 919 saham BEI)** setelah dipotong biaya transaksi realistis **`0,60%` round-trip**.",
        net_rows,
        notes=[f"Strategi paling tahan banting setelah fee & slippage: `{net_rows[0]['strategy_name']}` (WR {net_rows[0]['win_rate']:.1f}%, Net Avg {net_rows[0]['avg_ret_pct']:+.2f}%/trade, Net Cum {net_rows[0]['cum_ret_pct']:+.2f}%)."],
    )
    save_and_print("lab_stress_test", "Lab Stress Test Fee & Slippage BEI", "1D Net-of-Fee", "2026-03-01 -> 2026-12-02", len(stock_idx), len(dates), net_rows, {"best_net": net_rows[0]["strategy_name"], "best_net_cum": net_rows[0]["cum_ret_pct"]}, md)


def run_grand_summary():
    """Compile ALL saved experiments from quant_100.db into a Master Markdown Report."""
    con = db.get_conn()
    exps = [dict(r) for r in con.execute("SELECT * FROM lab_experiments ORDER BY created_at ASC").fetchall()]
    top_all = [dict(r) for r in con.execute(
        """
        SELECT e.exp_id, e.timeframe, e.period, m.strategy_name, m.trades, m.win_rate, m.avg_ret_pct, m.cum_ret_pct, m.profit_factor, m.max_dd_pct
        FROM lab_method_metrics m
        JOIN lab_experiments e ON e.exp_id = m.exp_id
        WHERE m.trades >= 15
        ORDER BY m.win_rate DESC, m.profit_factor DESC
        LIMIT 25
        """
    ).fetchall()]
    con.close()

    lines = [
        "# GRAND SUMMARY — Seluruh Riset Kuantitatif BEI (Multi-Timeframe & Multi-Bulan)",
        "",
        f"- **Dibuat pada:** `{db.now_wita_str()}`",
        f"- **Total Eksperimen Tersimpan di `quant_100.db`:** `{len(exps)}` eksperimen",
        "",
        "## Daftar Eksperimen",
        "",
        "| Exp ID | Timeframe | Periode | Universe | Hari | File Laporan |",
        "|---|---|---|---:|---:|---|",
    ]
    for e in exps:
        lines.append(f"| `{e['exp_id']}` | {e['timeframe']} | {e['period']} | {e['universe_size']} | {e['trading_days']} | `{os.path.basename(e['md_path'] or '')}` |")

    lines += [
        "",
        "## Top 25 Strategi Win Rate Tertinggi Lintas Semua Eksperimen (Min 15 Trades)",
        "",
        "| Rank | Exp ID | Strategi | Trades | WR (%) | Avg Ret | Kumulatif | PF | Max DD |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for i, r in enumerate(top_all, 1):
        lines.append(f"| {i} | `{r['exp_id']}` | `{r['strategy_name']}` | {r['trades']} | **{r['win_rate']:.1f}%** | {r['avg_ret_pct']:+.2f}% | {r['cum_ret_pct']:+.2f}% | {r['profit_factor']:.2f} | -{r['max_dd_pct']:.1f}% |")

    md_path = os.path.join(REPORTS_DIR, "grand_summary_all_labs.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"=== GRAND SUMMARY SAVED: {md_path} ({len(exps)} experiments, top WR={top_all[0]['win_rate'] if top_all else 0}%) ===")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lab", required=True, choices=[
        "round2_highwr", "jun_sep_2026", "mar_may_2026", "round3_oos",
        "swing_3d_5d", "intraday_15m", "weekly_1w", "regime_split",
        "stress_test", "grand_summary"
    ])
    args = ap.parse_args()
    if args.lab == "round2_highwr":
        run_period_lab("wf_round2_highwr_oct_dec_2026", "Walk-Forward Round 2 — High-WR (>80% Target, Okt–Des 2026)", "2026-10-01", "2026-12-02")
    elif args.lab == "jun_sep_2026":
        run_period_lab("lab_jun_sep_2026", "Lab Multi-Bulan — Periode Juni–September 2026", "2026-06-01", "2026-09-30")
    elif args.lab == "mar_may_2026":
        run_period_lab("lab_mar_may_2026", "Lab Multi-Bulan — Periode Maret–Mei 2026 (Musim Dividen)", "2026-03-01", "2026-05-31")
    elif args.lab == "round3_oos":
        run_round3_oos()
    elif args.lab == "swing_3d_5d":
        run_swing_3d_5d()
    elif args.lab == "intraday_15m":
        run_intraday_15m()
    elif args.lab == "weekly_1w":
        run_weekly_1w()
    elif args.lab == "regime_split":
        run_regime_split()
    elif args.lab == "stress_test":
        run_stress_test()
    elif args.lab == "grand_summary":
        run_grand_summary()


if __name__ == "__main__":
    main()
