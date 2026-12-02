#!/usr/bin/env python3
"""
quant_engine/multiyear_2024_2026_top1.py
Strict Zero-Lookahead 3-Year Backtest (2024-01-01 -> 2026-12-02) for TOP 1 ONLY (Opsi #1 saja).
- Fetches 5Y OHLCV (so late-2023 bars act as strict causal warm-up before 2024-01-01)
  for all 626 liquid BEI stocks + 15 macro series, cached to backtest_ohlcv_cache_5y.json.
- Evaluates S02_GapUpHold_Regime, S07_HighATR_Momentum, S01_GapUpHold (TOP 1 ONLY)
  in Mode Jual di Open (0 Ambiguitas) + Worst-Case (SL-First), Net-of-Fee -0.60%.
- Breaks down by year (2024, 2025, 2026) and saves to quant_100.db & reports/multiyear_2024_2026_top1.md.
"""
import json
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_2Y_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_2y.json")
CACHE_5Y_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_5y.json")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import macro as macro_mod
import backtest_walkforward as bw
import lab_runner as lr
import methods_100 as m100

WITA = timezone(timedelta(hours=8))
FEE_PCT = 0.60
START_DATE = "2024-01-01"
END_DATE = "2026-12-02"


def fetch_stock_5y(tk: str):
    time.sleep(0.05)
    try:
        res = m100.fetch_yahoo(f"{tk}.JK", "5y", "1d")
        bars, _ = m100.parse_bars(res)
        if len(bars) < 60:
            return None
        clean = []
        for b in bars:
            d_str = b.get("date") or datetime.fromtimestamp(b["t"], WITA).strftime("%Y-%m-%d")
            clean.append({
                "t": b["t"], "o": float(b["o"]), "h": float(b["h"]),
                "l": float(b["l"]), "c": float(b["c"]), "v": float(b["v"]),
                "date": d_str,
            })
        return tk, clean
    except Exception:
        return None


def fetch_macro_5y(name: str, sym: str):
    time.sleep(0.05)
    try:
        res = m100.fetch_yahoo(sym, "5y", "1d")
        bars, _ = m100.parse_bars(res)
        mp = {}
        for b in bars:
            d_str = b.get("date") or datetime.fromtimestamp(b["t"], WITA).strftime("%Y-%m-%d")
            mp[d_str] = float(b["c"])
        return name, mp
    except Exception:
        return name, {}


def build_or_load_5y_cache() -> dict:
    if os.path.exists(CACHE_5Y_PATH):
        try:
            c = json.load(open(CACHE_5Y_PATH, encoding="utf-8"))
            ih_dates = sorted(c.get("macro", {}).get("IHSG", {}).keys())
            if ih_dates and ih_dates[0] <= "2023-10-01" and ih_dates[-1] >= "2026-12-01" and len(c.get("stocks", {})) >= 500:
                print(f"[CACHE] Reusing 5Y cache: {len(c['stocks'])} stocks, IHSG {ih_dates[0]}..{ih_dates[-1]}")
                return c
        except Exception:
            pass

    print("[FETCH] Building 5Y OHLCV & Macro cache (2021..2026-12-02)...")
    c2 = json.load(open(CACHE_2Y_PATH, encoding="utf-8"))
    tickers = sorted(c2["stocks"].keys())
    print(f"[FETCH] Target liquid BEI universe: {len(tickers)} stocks + {len(macro_mod.MACRO_SYMBOLS)} macro series")

    macro_data = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(fetch_macro_5y, k, v) for k, v in macro_mod.MACRO_SYMBOLS.items()]
        for f in as_completed(futs):
            k, mp = f.result()
            macro_data[k] = mp

    stocks_data = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(fetch_stock_5y, tk) for tk in tickers]
        done = 0
        for f in as_completed(futs):
            done += 1
            r = f.result()
            if r:
                tk, bars = r
                stocks_data[tk] = {"emiten": {"ticker": tk}, "bars": bars}
            if done % 150 == 0:
                print(f"  fetched {done}/{len(tickers)} ({len(stocks_data)} ok) in {time.time()-t0:.1f}s")

    out = {
        "generated_at": datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA"),
        "macro": macro_data,
        "stocks": stocks_data,
    }
    with open(CACHE_5Y_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f)
    print(f"[FETCH] Saved 5Y cache: {len(stocks_data)} stocks in {time.time()-t0:.1f}s -> {CACHE_5Y_PATH}")
    return out


def streaks(bools):
    mw = ml = cw = cl = 0
    for b in bools:
        if b:
            cw += 1; cl = 0; mw = max(mw, cw)
        else:
            cl += 1; cw = 0; ml = max(ml, cl)
    return mw, ml


def main():
    cache = build_or_load_5y_cache()
    for tk, info in cache["stocks"].items():
        info.setdefault("emiten", {"ticker": tk})
    stock_idx = lr.preindex_stocks(cache)
    ihsg_map = cache.get("macro", {}).get("IHSG", {})
    ihsg_dates = sorted(ihsg_map.keys())

    dates = [d for d in ihsg_dates if START_DATE <= d <= END_DATE]
    print(f"[BACKTEST] 2024-2026 trading dates: {len(dates)} ({dates[0]} -> {dates[-1]})")

    base = lr.build_highwr_strategies()
    strats = {
        "S02_GapUpHold_Regime_Top1": {**base["S02_GapUpHold_Regime_Top2_TP1.5"], "tp": 1.5, "sl": -4.0, "gate": True},
        "S07_HighATR_Momentum_Top1": {**base["S07_HighATR_Momentum_Top2_TP1.5"], "tp": 1.5, "sl": -4.0, "gate": False},
        "S01_GapUpHold_Top1": {**base["S01_GapUpHold_Top2_TP1"], "tp": 1.0, "sl": -4.0, "gate": False},
    }
    modes = ["open_only", "worst_sl_first"]
    trades = {s: {m: [] for m in modes} for s in strats}
    gate_open_days = 0
    total_days = len(dates) - 1

    for di in range(total_days):
        d_t, d_next = dates[di], dates[di + 1]
        macro = bw.build_macro_asof(cache["macro"], d_t)["scores"]
        ih_hist = [ihsg_map[d] for d in ihsg_dates if d <= d_t]
        ih_now = ih_hist[-1]
        ih_sma20 = sum(ih_hist[-20:]) / min(20, len(ih_hist))
        is_risk_on = (ih_now >= ih_sma20 * 0.995) and (macro["global_risk_on"] >= -10.0)
        if is_risk_on:
            gate_open_days += 1

        cands = []
        for tk, info in stock_idx.items():
            pos = info["pos"].get(d_t)
            if pos is None or pos < 21 or pos + 1 >= len(info["bars"]):
                continue
            bars = info["bars"]
            last = bars[pos]
            c = last["c"]
            if c < 50.0:
                continue
            turnover_b = c * last["v"] / 1e9
            if turnover_b < 5.0:
                continue
            nxt = bars[pos + 1]
            if nxt.get("date") != d_next:
                continue
            prev_c = bars[pos - 1]["c"]
            if prev_c <= 0:
                continue
            chg = (c - prev_c) / prev_c * 100.0
            gap_pct = (last["o"] - prev_c) / prev_c * 100.0
            gap_hold = c >= last["o"]
            hod, lod = last["h"], last["l"]
            ibs = (c - lod) / max(1e-6, hod - lod) * 100.0
            avg_v20 = sum(bars[k]["v"] for k in range(pos - 20, pos)) / 20.0
            rvol = last["v"] / max(1.0, avg_v20)
            gap_score = max(0.0, min(100.0, 50.0 + gap_pct * 15.0 + (20.0 if gap_hold else -15.0)))
            feat = {
                "c": c, "chg": chg, "turnover_b": turnover_b,
                "gap_pct": gap_pct, "gap_hold": gap_hold,
                "ibs": ibs, "rvol": rvol, "gap_score": gap_score,
            }
            cands.append((tk, feat, nxt))

        for s, cfg in strats.items():
            if cfg["gate"] and not is_risk_on:
                continue
            hits = [x for x in cands if cfg["filter_fn"](x[1], macro)]
            if not hits:
                continue
            hits.sort(key=lambda x: cfg["rank_fn"](x[1], macro), reverse=True)
            tk, f, nxt = hits[0]  # TOP 1 ONLY (Opsi #1 saja!)
            ent = f["c"]
            o_r = (nxt["o"] - ent) / ent * 100.0
            h_r = (nxt["h"] - ent) / ent * 100.0
            l_r = (nxt["l"] - ent) / ent * 100.0
            c_r = (nxt["c"] - ent) / ent * 100.0
            tp, sl = cfg["tp"], cfg["sl"]

            # open_only
            g_o = o_r
            # worst_sl_first
            if o_r >= tp: g_w = o_r
            elif o_r <= sl: g_w = o_r
            elif l_r <= sl: g_w = sl
            elif h_r >= tp: g_w = tp
            else: g_w = c_r

            for m, g in [("open_only", g_o), ("worst_sl_first", g_w)]:
                trades[s][m].append({
                    "d": d_t, "yr": d_t[:4], "tk": tk,
                    "gross": g, "net": g - FEE_PCT,
                })

    ih0, ih1 = ihsg_map[dates[0]], ihsg_map[dates[-1]]
    ih_pct = (ih1 - ih0) / ih0 * 100.0
    now_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA")

    lines = [
        f"# Uji 3 Tahun Penuh (`2024-01-02` s/d `2026-12-02`) — TOP 1 Saja (Opsi #1, Zero-Lookahead)",
        "",
        f"- **Waktu Analisis:** `{now_str}`",
        f"- **Periode:** `{dates[0]}` s/d `{dates[-1]}` (`{total_days}` hari bursa, warm-up kausal dari `2023`)",
        f"- **Semesta Saham:** `{len(cache['stocks'])}` saham BEI likuid + `15` indikator makro global",
        f"- **Benchmark IHSG (`2024–2026`):** `{ih0:.1f}` -> `{ih1:.1f}` (**`{ih_pct:+.2f}%`**) | Gate OPEN: `{gate_open_days}/{total_days}` hari (`{gate_open_days/total_days*100:.1f}%`)",
        f"- **Biaya Realistis:** `-0,60%` round-trip (`0,15%` beli + `0,25%` jual + `0,20%` slippage)",
        "",
    ]

    db_rows = []
    for m, mlabel in [("open_only", "Jual di Open (0 Ambiguitas)"), ("worst_sl_first", "Worst-Case (SL-First)")]:
        lines.append(f"## Mode: {mlabel} — Opsi #1 Saja (`Top 1`)")
        lines += [
            "",
            "| Strategi (Top 1) | Total Trade | **WR Gross (>0%)** | **WR Net (>0% potong fee)** | Avg Net/Trade | **Akumulasi Net (Aditif)** | Net PF | Max DD | Avg Win / Loss | Max Streak W/L |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---|---|",
        ]
        print(f"\n=== 2024-2026 TOP 1 ONLY | MODE: {mlabel} ===")
        for s in strats:
            arr = trades[s][m]
            n = len(arr)
            wg = sum(1 for x in arr if x["gross"] > 0)
            wn = sum(1 for x in arr if x["net"] > 0)
            wr_g = wg / n * 100.0 if n else 0.0
            wr_n = wn / n * 100.0 if n else 0.0
            avg_n = sum(x["net"] for x in arr) / n if n else 0.0
            add_n = sum(x["net"] for x in arr)
            pos = [x["net"] for x in arr if x["net"] > 0]
            neg = [x["net"] for x in arr if x["net"] <= 0]
            pf = sum(pos) / abs(sum(neg)) if neg else 99.0
            avg_w = sum(pos) / len(pos) if pos else 0.0
            avg_l = sum(neg) / len(neg) if neg else 0.0
            eq, pk, mdd = 100.0, 100.0, 0.0
            for x in arr:
                eq *= (1.0 + x["net"] / 100.0)
                pk = max(pk, eq)
                mdd = min(mdd, (eq - pk) / pk * 100.0)
            mw, ml = streaks([x["net"] > 0 for x in arr])

            print(
                f"  {s:27s} | Tr={n:3d} | WR_G={wr_g:5.1f}% WR_N={wr_n:5.1f}% | AvgNet={avg_n:+5.2f}% | "
                f"Add={add_n:+7.1f}% | PF={pf:4.2f} | DD={mdd:6.1f}% | W={avg_w:+.2f}% L={avg_l:+.2f}% | Str W{mw}/L{ml}"
            )
            lines.append(
                f"| `{s}` | {n} | **{wr_g:.1f}%** ({wg}/{n}) | **{wr_n:.1f}%** ({wn}/{n}) | {avg_n:+.2f}% | "
                f"**{add_n:+.1f}%** | **{pf:.2f}** | {mdd:.1f}% | `{avg_w:+.2f}%` / `{avg_l:+.2f}%` | {mw} / {ml} |"
            )

            # Yearly breakdown
            yr_parts = []
            for yr in ["2024", "2025", "2026"]:
                ya = [x for x in arr if x["yr"] == yr]
                if not ya:
                    yr_parts.append(f"{yr}: 0tr")
                    continue
                ywg = sum(1 for x in ya if x["gross"] > 0) / len(ya) * 100.0
                ywn = sum(1 for x in ya if x["net"] > 0) / len(ya) * 100.0
                ynet = sum(x["net"] for x in ya)
                yr_parts.append(f"{yr}: WR_G {ywg:.1f}% / WR_N {ywn:.1f}% (Net {ynet:+.1f}%, {len(ya)}tr)")
            print("    -> " + " | ".join(yr_parts))

            db_rows.append({
                "strategy_name": f"{s}__{m}",
                "trades": n,
                "win_rate": round(wr_n, 2),
                "avg_ret_pct": round(avg_n, 2),
                "cum_ret_pct": round(add_n, 2),
                "profit_factor": round(pf, 2),
                "max_dd_pct": round(mdd, 2),
                "extra": {"wr_gross": round(wr_g, 2), "yearly": yr_parts, "max_win_streak": mw, "max_loss_streak": ml},
            })

        # Add yearly breakdown table for this mode
        lines += [
            "",
            f"### Konsistensi per Tahun (`2024`, `2025`, `2026`) — {mlabel}",
            "",
            "| Strategi (Top 1) | 2024 (WR Gross / WR Net / Total Net) | 2025 (WR Gross / WR Net / Total Net) | 2026 (WR Gross / WR Net / Total Net) |",
            "|---|---|---|---|",
        ]
        for s in strats:
            arr = trades[s][m]
            cells = []
            for yr in ["2024", "2025", "2026"]:
                ya = [x for x in arr if x["yr"] == yr]
                if not ya:
                    cells.append("-")
                else:
                    ywg = sum(1 for x in ya if x["gross"] > 0) / len(ya) * 100.0
                    ywn = sum(1 for x in ya if x["net"] > 0) / len(ya) * 100.0
                    ynet = sum(x["net"] for x in ya)
                    cells.append(f"**{ywg:.1f}%** / {ywn:.1f}% (**{ynet:+.1f}%**, {len(ya)}tr)")
            lines.append(f"| `{s}` | {cells[0]} | {cells[1]} | {cells[2]} |")
        lines.append("")

    md_path = db.save_lab_experiment(
        exp_id="multiyear_2024_2026_top1",
        name="Backtest BSJP 3 Tahun (2024-2026) — TOP 1 Saja (Zero-Lookahead)",
        timeframe="1d",
        period=f"{dates[0]}..{dates[-1]}",
        universe_size=len(cache["stocks"]),
        trading_days=total_days,
        metrics_rows=db_rows,
        summary={"ihsg_3y_pct": round(ih_pct, 2), "gate_open_days": gate_open_days, "total_days": total_days},
        md_content="\n".join(lines),
        md_filename="multiyear_2024_2026_top1.md",
    )
    print(f"\nSaved MD: {md_path}")
    print("Saved DB: quant_100.db (exp_id=multiyear_2024_2026_top1)")


if __name__ == "__main__":
    main()
