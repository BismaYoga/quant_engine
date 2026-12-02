#!/usr/bin/env python3
"""
quant_engine/runner.py — Daily 3-Slot 100-Method Quant Orchestrator
Mendukung 4 jadwal otomatis (Senin-Jumat, WITA):
  1. 09:30 WITA -> morning_refresh  (Update makro global semalam & refresh SLOT_PREOPEN)
  2. 10:15 WITA -> eval_preopen     (Evaluasi 100 metode SLOT_PREOPEN)
  3. 12:00 WITA -> midday_cycle     (Evaluasi SLOT_MIDDAY + Prediksi SLOT_CLOSING)
  4. 17:05 WITA -> closing_cycle    (Evaluasi SLOT_CLOSING + Prediksi SLOT_PREOPEN & SLOT_MIDDAY besok)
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
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import macro as macro_mod
import methods_100 as m100

WITA = timezone(timedelta(hours=8))

# Core liquid IDX watchlist + dynamic expansion from PS_AI/data/emitens.json
CORE_LIQUID_SEEDS = [
    "BBCA", "BBRI", "BMRI", "BBNI", "BBTN", "BRIS", "BDMN", "BNGA", "NISP", "BTPS", "ARTO",
    "TLKM", "ISAT", "EXCL", "MTEL", "TOWR", "TBIG", "JSMR", "GOTO", "EMTK", "WIFI",
    "PTBA", "ADRO", "AADI", "ADMR", "ITMG", "INDY", "HRUM", "DOID", "MEDC", "ENRG", "AKRA", "PGAS", "PGEO", "BREN", "RAJA",
    "AMMN", "ANTM", "INCO", "MDKA", "MBMA", "NCKL", "TINS", "BRMS", "BRPT", "TPIA", "INKP", "TKIM", "SMGR", "INTP",
    "INDF", "ICBP", "MYOR", "UNVR", "AMRT", "CPIN", "JPFA", "SIDO", "CMRY", "ACES", "MAPI", "KLBF", "MIKA", "HEAL",
    "ASII", "UNTR", "BSDE", "CTRA", "PWON", "SMRA", "PANI", "SSMS", "AALI", "LSIP", "DSNG", "TAPG",
    "FPNI", "BACH", "SEMA", "PRDL", "RANS", "KRAS", "KOTA", "BSSR",
]


def next_trade_date_str(from_dt: datetime) -> str:
    d = from_dt + timedelta(days=1)
    while d.weekday() >= 5:  # skip Sat/Sun
        d += timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def load_universe(max_candidates: int = 60) -> tuple[list, dict]:
    emitens = json.load(open(m100.EMITENS_PATH, encoding="utf-8"))
    pe_pbv = json.load(open(m100.PE_PBV_PATH, encoding="utf-8"))
    by_t = {e["ticker"].upper().strip(): e for e in emitens}

    # Include core liquid + any top movers from previous full-976 cache if present
    picked = []
    seen = set()
    for t in CORE_LIQUID_SEEDS:
        if t in by_t and t not in seen:
            picked.append(by_t[t])
            seen.add(t)

    # Also add top momentum tickers from PS_AI market_data.json if available
    md_path = "/root/.openclaw/workspace/PS_AI/data/market_data.json"
    if os.path.exists(md_path):
        try:
            md = json.load(open(md_path, encoding="utf-8"))
            mkt = md.get("market", md) if isinstance(md, dict) else {}
            extras = []
            for tk, info in mkt.items():
                if tk in by_t and tk not in seen and isinstance(info, dict):
                    val = float(info.get("price", 0) or 0) * float(info.get("volume", 0) or 0)
                    if val >= 5e9:
                        extras.append((val, tk))
            extras.sort(reverse=True)
            for _, tk in extras[:25]:
                picked.append(by_t[tk])
                seen.add(tk)
        except Exception:
            pass

    return picked[:max_candidates], pe_pbv


def run_prediction_slot(slot: str, trade_date: str, max_candidates: int = 55) -> dict:
    macro_data = macro_mod.collect_macro_sentiment()
    db.save_macro_snapshot(trade_date, slot, macro_data, macro_data["summary"])

    adaptive_weights = db.get_adaptive_weights(slot)
    leaderboard = db.get_slot_leaderboard(slot, limit=10, lookback_runs=20)
    champions = [r["method_id"] for r in leaderboard[:5]] if leaderboard else [
        "100_Adaptive_Slot_Champion", "099_Consensus_All_98",
        "093_Combo_Closing_Sniper" if slot == "SLOT_CLOSING" else "091_Combo_PreOpen_Overnight" if slot == "SLOT_PREOPEN" else "092_Combo_Midday_ORB_Flow"
    ]

    universe, pe_pbv = load_universe(max_candidates=max_candidates)

    # First pass sector average change approximation using quick pass
    stock_results = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(m100.compute_100_methods_for_stock, em, pe_pbv, macro_data, adaptive_weights, {}) for em in universe]
        for f in as_completed(futs):
            r = f.result()
            if r:
                stock_results.append(r)

    if not stock_results:
        raise RuntimeError("Tidak ada saham valid yang berhasil diambil dari Yahoo Finance.")

    # Build unique Top 5 per method for ALL 100 methods
    method_ids = sorted(stock_results[0]["scores"].keys())
    method_picks = {}
    for mid in method_ids:
        ranked = sorted(stock_results, key=lambda x: (x["scores"][mid], x["live_turnover_b"]), reverse=True)
        method_picks[mid] = [
            {
                "ticker": r["ticker"],
                "entry_price": r["price"],
                "score": r["scores"][mid],
                "meta": {"chg_live": r["chg_live"], "vwap": r["vwap"], "hod": r["hod"], "turnover_b": r["live_turnover_b"], "pe": r["pe"]},
            }
            for r in ranked[:5]
        ]

    # Recommended Top 5 comes from Adaptive Slot Champion (#100)
    recommended_top5 = method_picks["100_Adaptive_Slot_Champion"]
    run_id = f"{trade_date}_{slot}_{int(time.time())}"
    db.save_run_and_predictions(run_id, trade_date, slot, macro_data, champions, recommended_top5, method_picks)

    # Write markdown report
    md_path = os.path.join(REPORTS_DIR, f"pred_{trade_date}_{slot}.md")
    lines = [
        f"# Prediksi 100 Metode — `{slot}` ({trade_date})",
        f"- **Run ID:** `{run_id}` | **Waktu:** `{db.now_wita_str()}` | **Saham Dianalisis:** `{len(stock_results)}`",
        f"- **Makro Global & Nasional:** {macro_data['summary']}",
        f"- **Metode Juara Aktif (`{slot}`):** {', '.join(f'`{c}`' for c in champions)}",
        f"",
        f"## Rekomendasi Utama Top 5 (`100_Adaptive_Slot_Champion`)",
    ]
    for i, p in enumerate(recommended_top5, 1):
        m = p["meta"]
        lines.append(
            f"{i}. **{p['ticker']}** — Rp{p['entry_price']:,.0f} ({m['chg_live']:+.2f}%) | "
            f"Score `{p['score']:.1f}` | VWAP `{m['vwap']:,.0f}` | HOD `{m['hod']:,.0f}` | Val `Rp{m['turnover_b']:.1f}B`"
        )
    lines += ["", "## Top 5 per Metode (100 Metode)", "| # | Metode | Top 5 (Entry) |", "|---|---|---|"]
    for idx, mid in enumerate(method_ids, 1):
        ps = ", ".join(f"**{x['ticker']}** (`{x['entry_price']:,.0f}`)" for x in method_picks[mid])
        lines.append(f"| {idx:03d} | `{mid}` | {ps} |")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return {
        "run_id": run_id,
        "slot": slot,
        "trade_date": trade_date,
        "analyzed_count": len(stock_results),
        "macro_summary": macro_data["summary"],
        "champions": champions,
        "recommended_top5": recommended_top5,
        "report_md": md_path,
    }


def evaluate_slot(slot: str) -> dict | None:
    pending = db.get_latest_pending_run(slot)
    if not pending:
        return None
    run_id = pending["run_id"]
    trade_date = pending["trade_date"]
    preds_by_method = db.get_predictions_for_run(run_id)
    unique_tickers = sorted({p["ticker"] for plist in preds_by_method.values() for p in plist})

    # Fetch live actual prices
    actual_prices = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(macro_mod.fetch_quote, f"{tk}.JK"): tk for tk in unique_tickers}
        for f in as_completed(futs):
            tk = futs[f]
            q = f.result()
            if q and q.get("price"):
                actual_prices[tk] = float(q["price"])

    eval_rows = []
    for mid, plist in preds_by_method.items():
        details = []
        wins = 0
        rets = []
        for p in plist:
            tk = p["ticker"]
            entry = float(p["entry_price"])
            act = actual_prices.get(tk)
            if act is None or entry <= 0:
                continue
            ret_pct = (act - entry) / entry * 100.0
            if ret_pct > 0:
                wins += 1
            rets.append(ret_pct)
            details.append({"ticker": tk, "entry": entry, "actual": act, "ret_pct": round(ret_pct, 2)})
        if not details:
            continue
        win_rate = round(wins / len(details) * 100.0, 1)
        avg_ret = round(sum(rets) / len(rets), 2)
        best = max(details, key=lambda x: x["ret_pct"])
        eval_rows.append({
            "method_id": mid,
            "total_picks": len(details),
            "win_count": wins,
            "win_rate": win_rate,
            "avg_return_pct": avg_ret,
            "best_ticker": best["ticker"],
            "best_return_pct": best["ret_pct"],
            "details": details,
        })

    db.save_evaluations(run_id, trade_date, slot, eval_rows)
    eval_rows.sort(key=lambda x: (x["avg_return_pct"], x["win_rate"]), reverse=True)
    lb = db.get_slot_leaderboard(slot, limit=10, lookback_runs=30)

    champ_row = next((e for e in eval_rows if e["method_id"] == "100_Adaptive_Slot_Champion"), None)
    return {
        "run_id": run_id,
        "slot": slot,
        "trade_date": trade_date,
        "evaluated_methods": len(eval_rows),
        "champion_result": champ_row,
        "top5_methods_today": eval_rows[:5],
        "cumulative_leaderboard": lb[:5],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--action", required=True, choices=[
        "morning_refresh", "eval_preopen", "midday_cycle", "closing_cycle", "test_smoke"
    ])
    ap.add_argument("--max-candidates", type=int, default=50)
    args = ap.parse_args()

    now = datetime.now(WITA)
    today = now.strftime("%Y-%m-%d")
    tomorrow = next_trade_date_str(now)
    out = {"action": args.action, "timestamp": db.now_wita_str()}

    if args.action == "morning_refresh":
        out["prediction_preopen"] = run_prediction_slot("SLOT_PREOPEN", today, max_candidates=args.max_candidates)
    elif args.action == "eval_preopen":
        out["evaluation_preopen"] = evaluate_slot("SLOT_PREOPEN")
    elif args.action == "midday_cycle":
        out["evaluation_midday"] = evaluate_slot("SLOT_MIDDAY")
        out["prediction_closing"] = run_prediction_slot("SLOT_CLOSING", today, max_candidates=args.max_candidates)
    elif args.action == "closing_cycle":
        out["evaluation_closing"] = evaluate_slot("SLOT_CLOSING")
        out["prediction_preopen_tomorrow"] = run_prediction_slot("SLOT_PREOPEN", tomorrow, max_candidates=args.max_candidates)
        out["prediction_midday_tomorrow"] = run_prediction_slot("SLOT_MIDDAY", tomorrow, max_candidates=args.max_candidates)
    elif args.action == "test_smoke":
        out["macro"] = macro_mod.collect_macro_sentiment()["summary"]
        out["sample_run"] = run_prediction_slot("SLOT_CLOSING", today, max_candidates=12)
        out["sample_eval"] = evaluate_slot("SLOT_CLOSING")

    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
