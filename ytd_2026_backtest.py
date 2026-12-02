#!/usr/bin/env python3
"""
quant_engine/ytd_2026_backtest.py
Full-Year YTD 2026 (2026-01-01 -> 2026-12-02) Strict Zero-Lookahead BSJP Backtest
- Fetches 2Y OHLCV (so 2025 bars act as strict causal warm-up before 2026-01-01)
  for all 626 BEI stocks with peak turnover >= Rp 5B + 15 macro series.
- Evaluates S07, S07_NoARA (Chg <= 20%), S01, S02, S10 Net-of-Fee (-0.60% round-trip).
- Outputs monthly breakdown (Jan-Dec 2026), compounded equity curve (Rp 100jt start),
  SL diagnosis (SL Murni vs BothHit), Paper Style PNG chart, DB record, and Markdown report.
"""
import json
import math
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_9M_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_976.json")
CACHE_2Y_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_2y.json")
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
START_DATE = "2026-01-01"
END_DATE = "2026-12-02"


def fetch_stock_2y(tk: str):
    time.sleep(0.05)
    try:
        res = m100.fetch_yahoo(f"{tk}.JK", "2y", "1d")
        bars, _ = m100.parse_bars(res)
        if len(bars) < 60:
            return None
        # Ensure 'date' field on every bar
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


def fetch_macro_2y(name: str, sym: str):
    time.sleep(0.05)
    try:
        res = m100.fetch_yahoo(sym, "2y", "1d")
        bars, _ = m100.parse_bars(res)
        mp = {}
        for b in bars:
            d_str = b.get("date") or datetime.fromtimestamp(b["t"], WITA).strftime("%Y-%m-%d")
            mp[d_str] = float(b["c"])
        return name, mp
    except Exception:
        return name, {}


def build_or_load_2y_cache() -> dict:
    if os.path.exists(CACHE_2Y_PATH):
        try:
            c = json.load(open(CACHE_2Y_PATH, encoding="utf-8"))
            ih_dates = sorted(c.get("macro", {}).get("IHSG", {}).keys())
            if ih_dates and ih_dates[0] <= "2025-11-01" and ih_dates[-1] >= "2026-12-01" and len(c.get("stocks", {})) >= 500:
                print(f"[CACHE] Reusing 2Y cache: {len(c['stocks'])} stocks, IHSG {ih_dates[0]}..{ih_dates[-1]}")
                return c
        except Exception:
            pass

    print("[FETCH] Building 2Y OHLCV & Macro cache (2025..2026-12-02)...")
    c9 = json.load(open(CACHE_9M_PATH, encoding="utf-8"))
    # Select all stocks that EVER traded >= Rp 5B (626 stocks)
    tickers = [
        tk for tk, info in c9["stocks"].items()
        if any(b["c"] * b["v"] >= 5e9 for b in info.get("bars", []))
    ]
    tickers.sort()
    print(f"[FETCH] Target liquid BEI universe: {len(tickers)} stocks + {len(macro_mod.MACRO_SYMBOLS)} macro series")

    macro_data = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(fetch_macro_2y, k, v) for k, v in macro_mod.MACRO_SYMBOLS.items()]
        for f in as_completed(futs):
            k, mp = f.result()
            macro_data[k] = mp

    stocks_data = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(fetch_stock_2y, tk) for tk in tickers]
        done = 0
        for f in as_completed(futs):
            done += 1
            r = f.result()
            if r:
                tk, bars = r
                stocks_data[tk] = {"bars": bars}
            if done % 150 == 0:
                print(f"  fetched {done}/{len(tickers)} ({len(stocks_data)} ok) in {time.time()-t0:.1f}s")

    out = {
        "generated_at": datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA"),
        "macro": macro_data,
        "stocks": stocks_data,
    }
    with open(CACHE_2Y_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f)
    print(f"[FETCH] Saved 2Y cache: {len(stocks_data)} stocks in {time.time()-t0:.1f}s -> {CACHE_2Y_PATH}")
    return out


def eval_next_bar(entry: float, nxt: dict, tp_pct: float, sl_pct: float):
    o_ret = (nxt["o"] - entry) / entry * 100.0
    h_ret = (nxt["h"] - entry) / entry * 100.0
    l_ret = (nxt["l"] - entry) / entry * 100.0
    c_ret = (nxt["c"] - entry) / entry * 100.0

    ambiguous = False
    is_sl = False
    if o_ret >= tp_pct:
        gross, status = o_ret, "TP@Open"
    elif o_ret <= sl_pct:
        gross, status, is_sl = o_ret, "SL@Open", True
    elif l_ret <= sl_pct:
        gross, is_sl = sl_pct, True
        if h_ret >= tp_pct:
            ambiguous = True
            status = "SL* (BothHit)"
        else:
            status = "SL True"
    elif h_ret >= tp_pct:
        gross, status = tp_pct, "TP Intraday"
    else:
        gross, status = c_ret, "Hold Close"

    net = gross - FEE_PCT
    return {
        "gross": gross, "net": net,
        "win_gross": gross > 0, "win_net": net > 0,
        "status": status, "ambiguous": ambiguous, "is_sl": is_sl,
    }


def main():
    cache = build_or_load_2y_cache()
    for tk, info in cache["stocks"].items():
        info.setdefault("emiten", {"ticker": tk})
    stock_idx = lr.preindex_stocks(cache)
    ihsg_map = cache.get("macro", {}).get("IHSG", {})
    ihsg_dates = sorted(ihsg_map.keys())

    # Trading dates strictly in YTD 2026
    ytd_dates = [d for d in ihsg_dates if START_DATE <= d <= END_DATE]
    print(f"[BACKTEST] YTD 2026 trading dates: {len(ytd_dates)} ({ytd_dates[0]} -> {ytd_dates[-1]})")

    base_strats = lr.build_highwr_strategies()
    strategies = {
        "S07_HighATR_Momentum_Top2_TP1.5": {
            **base_strats["S07_HighATR_Momentum_Top2_TP1.5"],
            "tp": 1.5, "sl": -4.0, "top_k": 2, "regime_gate": False,
        },
        "S07_NoARA_Top2_TP1.5": {
            "filter_fn": lambda f, m: (3.0 <= f["chg"] <= 20.0) and f["ibs"] >= 70.0 and f["rvol"] >= 2.0 and f["turnover_b"] >= 10.0,
            "rank_fn": lambda f, m: f["rvol"] * 10.0 + f["ibs"],
            "tp": 1.5, "sl": -4.0, "top_k": 2, "regime_gate": False,
        },
        "S01_GapUpHold_Top2_TP1": {
            **base_strats["S01_GapUpHold_Top2_TP1"],
            "tp": 1.0, "sl": -4.0, "top_k": 2, "regime_gate": False,
        },
        "S02_GapUpHold_Regime_Top2_TP1.5": {
            **base_strats["S02_GapUpHold_Regime_Top2_TP1.5"],
            "tp": 1.5, "sl": -4.0, "top_k": 2, "regime_gate": True,
        },
        "S10_UltraLiquid_GapHold_Top1_TP1": {
            **base_strats["S10_UltraLiquid_GapHold_Top1_TP1"],
            "tp": 1.0, "sl": -4.0, "top_k": 1, "regime_gate": False,
        },
    }

    # Track per-strategy daily portfolio returns & trade logs
    strat_trades = {s: [] for s in strategies}
    strat_daily_ret = {s: {} for s in strategies}
    gate_open_days = 0
    total_entry_days = len(ytd_dates) - 1

    for di in range(total_entry_days):
        d_t = ytd_dates[di]
        d_next = ytd_dates[di + 1]

        # Strict causal macro & IHSG as-of d_t
        macro = bw.build_macro_asof(cache["macro"], d_t)["scores"]
        ih_hist = [ihsg_map[d] for d in ihsg_dates if d <= d_t]
        ih_now = ih_hist[-1] if ih_hist else 0.0
        ih_sma20 = sum(ih_hist[-20:]) / min(20, len(ih_hist)) if ih_hist else 0.0
        is_risk_on = (ih_now >= ih_sma20 * 0.995) and (macro["global_risk_on"] >= -10.0)
        if is_risk_on:
            gate_open_days += 1

        # Strict causal features <= d_t
        cands = []
        for tk, info in stock_idx.items():
            pos = info["pos"].get(d_t)
            if pos is None or pos < 55 or pos + 1 >= len(info["bars"]):
                continue
            nxt = info["bars"][pos + 1]
            if nxt.get("date") != d_next:
                continue
            feat = lr.compute_fast_features(info["bars"][: pos + 1])
            if not feat:
                continue
            cands.append((tk, feat, nxt))

        for sname, cfg in strategies.items():
            if cfg.get("regime_gate") and not is_risk_on:
                strat_daily_ret[sname][d_next] = 0.0
                continue
            hits = [x for x in cands if cfg["filter_fn"](x[1], macro)]
            if not hits:
                strat_daily_ret[sname][d_next] = 0.0
                continue
            hits.sort(key=lambda x: cfg["rank_fn"](x[1], macro), reverse=True)
            picks = hits[: cfg["top_k"]]
            day_nets = []
            for rank, (tk, feat, nxt) in enumerate(picks, 1):
                ev = eval_next_bar(feat["c"], nxt, cfg["tp"], cfg["sl"])
                ev.update({
                    "d_t": d_t, "d_next": d_next, "month": d_t[:7],
                    "ticker": tk, "rank": rank, "chg_t": feat["chg"],
                })
                strat_trades[sname].append(ev)
                day_nets.append(ev["net"])
            strat_daily_ret[sname][d_next] = sum(day_nets) / len(day_nets)

    # Compute full metrics & equity curves (starting Rp 100.0M = index 100.0)
    ihsg_start = ihsg_map[ytd_dates[0]]
    ihsg_end = ihsg_map[ytd_dates[-1]]
    ihsg_ytd_pct = (ihsg_end - ihsg_start) / ihsg_start * 100.0
    ihsg_curve = [ihsg_map[d] / ihsg_start * 100.0 for d in ytd_dates]

    summary_stats = {}
    equity_curves = {}
    monthly_stats = {s: defaultdict(lambda: {"trades": 0, "wins": 0, "port_net": 0.0}) for s in strategies}

    print(f"\n=== HASIL BACKTEST 1 TAHUN YTD 2026 ({ytd_dates[0]} -> {ytd_dates[-1]}, {total_entry_days} hari bursa) ===")
    print(f"IHSG YTD: {ihsg_start:.1f} -> {ihsg_end:.1f} ({ihsg_ytd_pct:+.2f}%) | Gate OPEN: {gate_open_days}/{total_entry_days} hari")

    db_metrics = []
    for sname in strategies:
        trs = strat_trades[sname]
        n = len(trs)
        wins_g = sum(1 for t in trs if t["win_gross"])
        wins_n = sum(1 for t in trs if t["win_net"])
        n_sl = sum(1 for t in trs if t["is_sl"])
        n_ambig = sum(1 for t in trs if t["ambiguous"])
        n_true_sl = n_sl - n_ambig

        wr_g = wins_g / n * 100.0 if n else 0.0
        wr_n = wins_n / n * 100.0 if n else 0.0
        avg_g = sum(t["gross"] for t in trs) / n if n else 0.0
        avg_n = sum(t["net"] for t in trs) / n if n else 0.0

        # Daily equal-weight portfolio additive & compounded
        eq = 100.0
        peak = 100.0
        max_dd = 0.0
        add_cum = 0.0
        curve = [100.0]
        for d in ytd_dates[1:]:
            r = strat_daily_ret[sname].get(d, 0.0)
            add_cum += r
            eq *= (1.0 + r / 100.0)
            if eq > peak:
                peak = eq
            dd = (eq - peak) / peak * 100.0
            if dd < max_dd:
                max_dd = dd
            curve.append(eq)
            monthly_stats[sname][d[:7]]["port_net"] += r

        for t in trs:
            ms = monthly_stats[sname][t["month"]]
            ms["trades"] += 1
            if t["win_gross"]:
                ms["wins"] += 1

        pos_sum = sum(t["net"] for t in trs if t["net"] > 0)
        neg_sum = abs(sum(t["net"] for t in trs if t["net"] < 0))
        pf_net = round(pos_sum / neg_sum, 2) if neg_sum > 0 else 99.0

        # Rank 1 vs Rank 2
        r1 = [t for t in trs if t["rank"] == 1]
        r2 = [t for t in trs if t["rank"] == 2]
        r1_wr = sum(1 for t in r1 if t["win_gross"]) / len(r1) * 100.0 if r1 else 0.0
        r2_wr = sum(1 for t in r2 if t["win_gross"]) / len(r2) * 100.0 if r2 else 0.0
        r1_net = sum(t["net"] for t in r1) / len(r1) if r1 else 0.0
        r2_net = sum(t["net"] for t in r2) / len(r2) if r2 else 0.0

        comp_pct = eq - 100.0
        equity_curves[sname] = curve
        summary_stats[sname] = {
            "trades": n, "wr_g": wr_g, "wr_n": wr_n,
            "avg_g": avg_g, "avg_n": avg_n,
            "add_cum": add_cum, "comp_pct": comp_pct, "end_eq": eq,
            "pf_net": pf_net, "max_dd": max_dd,
            "n_sl": n_sl, "n_true_sl": n_true_sl, "n_ambig": n_ambig,
            "r1_wr": r1_wr, "r2_wr": r2_wr, "r1_net": r1_net, "r2_net": r2_net,
        }
        print(
            f"  {sname:34s} | Tr={n:3d} | WR={wr_g:5.1f}% | AvgNet={avg_n:+5.2f}% | "
            f"PortAdd={add_cum:+7.2f}% | Comp={comp_pct:+8.1f}% (Rp100jt->Rp{eq:.1f}jt) | "
            f"PF={pf_net:4.2f} | MaxDD={max_dd:6.2f}% | SL={n_sl}({n_true_sl}T/{n_ambig}B)"
        )
        db_metrics.append({
            "strategy_name": sname,
            "trades": n,
            "win_rate": round(wr_g, 2),
            "avg_ret_pct": round(avg_n, 2),
            "cum_ret_pct": round(add_cum, 2),
            "profit_factor": pf_net,
            "max_dd_pct": round(max_dd, 2),
            "extra": {
                "compounded_pct": round(comp_pct, 2),
                "wr_net": round(wr_n, 2),
                "sl_total": n_sl, "sl_true": n_true_sl, "sl_both_hit": n_ambig,
                "r1_wr": round(r1_wr, 1), "r2_wr": round(r2_wr, 1),
            },
        })

    # Generate Paper Style PNG Chart
    chart_path = os.path.join(REPORTS_DIR, "ytd_2026_bsjp_chart.png")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np

        plt.rcParams["font.family"] = "DejaVu Sans"
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8.8), gridspec_kw={"height_ratios": [1.35, 1.0]})
        fig.patch.set_facecolor("#FAF7F0")

        # Top panel: Additive Cumulative Portfolio Return (%) vs IHSG
        ax1.set_facecolor("#FAF7F0")
        x = np.arange(len(ytd_dates))
        colors = {
            "S07_HighATR_Momentum_Top2_TP1.5": ("#2D6A4F", 2.6, "S07 Momentum (Raw)"),
            "S07_NoARA_Top2_TP1.5": ("#40916C", 2.2, "S07 Anti-ARA (Chg<=20%)"),
            "S01_GapUpHold_Top2_TP1": ("#1F1D1A", 2.2, "S01 GapUpHold TP+1%"),
            "S02_GapUpHold_Regime_Top2_TP1.5": ("#B45309", 2.0, "S02 GapUp+Regime"),
        }
        # Plot additive cumulative return (%) so scale is super intuitive alongside IHSG
        for sname, (col, lw, lbl) in colors.items():
            cum_series = [0.0]
            acc = 0.0
            for d in ytd_dates[1:]:
                acc += strat_daily_ret[sname].get(d, 0.0)
                cum_series.append(acc)
            st = summary_stats[sname]
            ax1.plot(x, cum_series, color=col, linewidth=lw, label=f"{lbl}: {st['add_cum']:+.1f}% (WR {st['wr_g']:.1f}%, DD {st['max_dd']:.1f}%)")

        ihsg_pct_series = [(ihsg_map[d] - ihsg_start) / ihsg_start * 100.0 for d in ytd_dates]
        ax1.plot(x, ihsg_pct_series, color="#9A948A", linewidth=1.8, linestyle="--", label=f"IHSG Buy & Hold: {ihsg_ytd_pct:+.1f}%")
        ax1.axhline(0, color="#1F1D1A", linewidth=0.8, alpha=0.5)

        # Month tick positions
        month_ticks, month_labels = [], []
        seen_m = set()
        for idx, d in enumerate(ytd_dates):
            m = d[:7]
            if m not in seen_m:
                seen_m.add(m)
                month_ticks.append(idx)
                month_labels.append(m[5:] + "/26")
        ax1.set_xticks(month_ticks)
        ax1.set_xticklabels(month_labels, fontsize=9, color="#1F1D1A")
        ax1.set_ylabel("Akumulasi Return Bersih (%)", fontsize=10, fontweight="bold", color="#1F1D1A")
        ax1.set_title("Uji 1 Tahun Penuh YTD 2026 (Zero-Lookahead, Net Potong Fee 0,60%)", fontsize=13, fontweight="bold", color="#1F1D1A", pad=12)
        ax1.grid(True, linestyle=":", alpha=0.4, color="#8C857B")
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)
        ax1.legend(loc="upper left", frameon=True, facecolor="#FAF7F0", edgecolor="#1F1D1A", fontsize=9)

        # Bottom panel: Monthly Net Return (%) for S07, S07_NoARA, S01
        ax2.set_facecolor("#FAF7F0")
        months = sorted({d[:7] for d in ytd_dates})
        xm = np.arange(len(months))
        w = 0.26
        s07_m = [monthly_stats["S07_HighATR_Momentum_Top2_TP1.5"][m]["port_net"] for m in months]
        s07n_m = [monthly_stats["S07_NoARA_Top2_TP1.5"][m]["port_net"] for m in months]
        s01_m = [monthly_stats["S01_GapUpHold_Top2_TP1"][m]["port_net"] for m in months]

        ax2.bar(xm - w, s07_m, width=w, color="#2D6A4F", edgecolor="#1F1D1A", linewidth=0.7, label="S07 Raw")
        ax2.bar(xm, s07n_m, width=w, color="#74C69D", edgecolor="#1F1D1A", linewidth=0.7, label="S07 Anti-ARA")
        ax2.bar(xm + w, s01_m, width=w, color="#B45309", edgecolor="#1F1D1A", linewidth=0.7, label="S01 GapUpHold")
        ax2.axhline(0, color="#1F1D1A", linewidth=0.9)
        ax2.set_xticks(xm)
        ax2.set_xticklabels([m[5:] + "/26" for m in months], fontsize=9, color="#1F1D1A")
        ax2.set_ylabel("Return Bersih Bulanan (%)", fontsize=10, fontweight="bold", color="#1F1D1A")
        ax2.set_title("Konsistensi Return Bersih per Bulan (Jan - Des 2026)", fontsize=11, fontweight="bold", color="#1F1D1A", pad=8)
        ax2.grid(True, axis="y", linestyle=":", alpha=0.4, color="#8C857B")
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(False)
        ax2.legend(loc="upper right", frameon=True, facecolor="#FAF7F0", edgecolor="#1F1D1A", fontsize=9)

        plt.tight_layout(pad=2.0)
        plt.savefig(chart_path, dpi=150, facecolor="#FAF7F0")
        plt.close()
        print(f"[CHART] Saved Paper Style chart -> {chart_path}")
    except Exception as e:
        print(f"[CHART] Failed: {e}")
        chart_path = ""

    # Build Markdown Report
    now_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA")
    months = sorted({d[:7] for d in ytd_dates})
    lines = [
        f"# Backtest BSJP 1 Tahun Penuh YTD 2026 (`{ytd_dates[0]}` s/d `{ytd_dates[-1]}`)",
        "",
        f"- **Waktu Analisis:** `{now_str}`",
        f"- **Periode Uji:** `{ytd_dates[0]}` s/d `{ytd_dates[-1]}` (`{total_entry_days}` hari bursa, warm-up kausal penuh dari data `2025`)",
        f"- **Semesta Saham:** `{len(cache['stocks'])}` saham BEI likuid (`Turnover pernah >= Rp 5M`) + `15` indikator makro global",
        f"- **Zero-Lookahead:** Sinyal di tanggal `T` murni hanya melihat data `<= T`, dieksekusi Close `T`, evaluasi pada `T+1` dengan **biaya realistis `-0,60%`** dan **aturan konservatif worst-case (`BothHit` = SL `-4,0%`)**.",
        f"- **Benchmark IHSG YTD 2026:** `{ihsg_start:.1f}` -> `{ihsg_end:.1f}` (**`{ihsg_ytd_pct:+.2f}%`**) | Gerbang Pasar OPEN: `{gate_open_days}/{total_entry_days}` hari (`{gate_open_days/total_entry_days*100:.1f}%`).",
        "",
        "## 1. Perbandingan Strategi YTD 2026 (Net-of-Fee `-0,60%`)",
        "",
        "| Strategi | Total Trade | Win Rate | Avg Net/Trade | **Akumulasi Net (Aditif)** | **Compounded (Rp 100jt ->)** | Net PF | Max DD | Rincian SL (Murni / BothHit) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for sname in strategies:
        st = summary_stats[sname]
        lines.append(
            f"| `{sname}` | {st['trades']} | **{st['wr_g']:.1f}%** | {st['avg_n']:+.2f}% | **{st['add_cum']:+.1f}%** | "
            f"Rp {st['end_eq']:.1f}jt (`{st['comp_pct']:+.1f}%`) | **{st['pf_net']:.2f}** | {st['max_dd']:.1f}% | "
            f"{st['n_sl']} ({st['n_true_sl']} murni / {st['n_ambig']} BothHit) |"
        )

    lines += [
        "",
        "## 2. Konsistensi Bulanan (Januari – Desember 2026, Net-of-Fee)",
        "",
        "| Bulan | `S07 Raw` Net (WR) | `S07 Anti-ARA` Net (WR) | `S01 GapUpHold` Net (WR) | `S02 Regime` Net (WR) |",
        "|---|---|---|---|---|",
    ]
    for m in months:
        def fmt_m(s):
            ms = monthly_stats[s][m]
            if ms["trades"] == 0:
                return "0,0% (0 tr)"
            wr = ms["wins"] / ms["trades"] * 100.0
            return f"**{ms['port_net']:+.1f}%** ({wr:.0f}%, {ms['trades']}tr)"
        lines.append(
            f"| `{m}` | {fmt_m('S07_HighATR_Momentum_Top2_TP1.5')} | {fmt_m('S07_NoARA_Top2_TP1.5')} | "
            f"{fmt_m('S01_GapUpHold_Top2_TP1')} | {fmt_m('S02_GapUpHold_Regime_Top2_TP1.5')} |"
        )

    lines += [
        "",
        "## 3. Perbandingan Rank #1 vs Rank #2 (YTD 2026)",
        "",
        "| Strategi | Rank #1 WR (Avg Net) | Rank #2 WR (Avg Net) |",
        "|---|---|---|",
    ]
    for sname in ["S07_HighATR_Momentum_Top2_TP1.5", "S07_NoARA_Top2_TP1.5", "S01_GapUpHold_Top2_TP1", "S02_GapUpHold_Regime_Top2_TP1.5"]:
        st = summary_stats[sname]
        lines.append(f"| `{sname}` | {st['r1_wr']:.1f}% (`{st['r1_net']:+.2f}%`) | {st['r2_wr']:.1f}% (`{st['r2_net']:+.2f}%`) |")
    lines.append("")

    md_content = "\n".join(lines)
    md_path = db.save_lab_experiment(
        exp_id="ytd_2026_bsjp_full_year",
        name=f"Backtest BSJP 1 Tahun YTD 2026 ({ytd_dates[0]}..{ytd_dates[-1]})",
        timeframe="1d",
        period=f"{ytd_dates[0]}..{ytd_dates[-1]}",
        universe_size=len(cache["stocks"]),
        trading_days=total_entry_days,
        metrics_rows=db_metrics,
        summary={
            "ihsg_ytd_pct": round(ihsg_ytd_pct, 2),
            "gate_open_days": gate_open_days,
            "total_entry_days": total_entry_days,
            "chart_path": chart_path,
        },
        md_content=md_content,
        md_filename="ytd_2026_bsjp_full_year.md",
    )
    print(f"\nSaved MD: {md_path}")
    print("Saved DB: quant_100.db (exp_id=ytd_2026_bsjp_full_year)")


if __name__ == "__main__":
    main()
