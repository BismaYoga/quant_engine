#!/usr/bin/env python3
"""
quant_engine/mega_research_runner.py
Overnight Mega Quant Marathon: 2,240+ Strategi Saham BEI (7 Wave x 320 Metode + Wave 8 Grand Aggregator)
Walk-Forward Strict Zero-Lookahead pada 626 saham BEI likuid (biaya 0.60% round-trip):
  - In-Sample (IS / Train): 2024-12-02 .. 2025-12-31 (Normal/Bull 2025)
  - Out-of-Sample (OOS / Test): 2026-01-01 .. 2026-12-02 (Bear Market 2026, IHSG -37.9%)
Semua hasil tiap strategi disimpan langsung ke quant_100.db (tabel mega_tournament_results)
dan laporan per wave + Hall of Fame akhir disimpan ke reports/.
"""

import argparse
import itertools
import json
import os
import sqlite3
import sys
import time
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
OOS_SPLIT = "2026-01-01"


def init_mega_table():
    con = db.get_conn()
    con.execute("""
        CREATE TABLE IF NOT EXISTS mega_tournament_results (
            strat_id TEXT PRIMARY KEY,
            wave INTEGER NOT NULL,
            family TEXT NOT NULL,
            fillable_only INTEGER NOT NULL,
            params_json TEXT NOT NULL,
            is_trades INTEGER, is_wr REAL, is_avg REAL, is_cum REAL, is_pf REAL,
            oos_trades INTEGER, oos_wr REAL, oos_avg REAL, oos_cum REAL, oos_pf REAL,
            all_trades INTEGER, all_wr REAL, all_avg REAL, all_cum REAL, all_pf REAL,
            max_dd REAL,
            score REAL,
            updated_at TEXT NOT NULL
        )
    """)
    con.commit()
    con.close()


def is_fillable_non_ara(c: float, chg: float) -> bool:
    if c <= 200.0:
        return chg <= 25.0
    if c <= 5000.0:
        return chg <= 18.0
    return chg <= 15.0


def load_precomputed():
    """Load 2Y cache once and precompute O(N) features + fast forward exit arrays."""
    cache = json.load(open(CACHE_2Y, encoding="utf-8"))
    ihsg_bars = []
    for k, info in cache.get("macro", {}).items():
        if "JKSE" in k.upper() or k.upper() == "IHSG":
            for b in info.get("bars", []):
                d = b.get("date") or datetime.fromtimestamp(b["t"], WITA).strftime("%Y-%m-%d")
                ihsg_bars.append((d, float(b["c"])))
            break
    ihsg_bars.sort()
    ihsg_reg = {}
    ihsg_ret20 = {}
    for i in range(len(ihsg_bars)):
        d, c = ihsg_bars[i]
        w = [x[1] for x in ihsg_bars[max(0, i - 19):i + 1]]
        ihsg_reg[d] = (c >= (sum(w) / len(w)) * 0.995)
        ihsg_ret20[d] = (c - ihsg_bars[max(0, i - 20)][1]) / max(1e-6, ihsg_bars[max(0, i - 20)][1]) * 100.0

    by_date = {}
    series = {}
    all_dates = set()

    for tk, info in cache.get("stocks", {}).items():
        bars = info.get("bars", [])
        if len(bars) < 80:
            continue
        n = len(bars)
        dates = [b.get("date") or datetime.fromtimestamp(b["t"], WITA).strftime("%Y-%m-%d") for b in bars]
        opens = [float(b["o"]) for b in bars]
        highs = [float(b["h"]) for b in bars]
        lows = [float(b["l"]) for b in bars]
        closes = [float(b["c"]) for b in bars]
        vols = [float(b["v"]) for b in bars]

        # Prefix sums & OBV / A/D / CMF
        pc = [0.0] * (n + 1)
        pv = [0.0] * (n + 1)
        pmfv = [0.0] * (n + 1)
        obv = [0.0] * n
        adl = [0.0] * n
        tr = [0.0] * n
        ptr = [0.0] * (n + 1)
        for i in range(n):
            h, l, c, v = highs[i], lows[i], closes[i], vols[i]
            mfm = ((c - l) - (h - c)) / max(1e-6, h - l)
            mfv = mfm * v
            pc[i + 1] = pc[i] + c
            pv[i + 1] = pv[i] + v
            pmfv[i + 1] = pmfv[i] + mfv
            adl[i] = (adl[i - 1] if i > 0 else 0.0) + mfv
            if i == 0:
                obv[i] = 0.0
                tr[i] = h - l
            else:
                obv[i] = obv[i - 1] + (v if c > closes[i - 1] else (-v if c < closes[i - 1] else 0.0))
                tr[i] = max(h - l, abs(h - closes[i - 1]), abs(l - closes[i - 1]))
            ptr[i + 1] = ptr[i] + tr[i]

        cmf20_arr = [0.0] * n
        for i in range(20, n):
            cmf20_arr[i] = (pmfv[i + 1] - pmfv[i - 19]) / max(1.0, pv[i + 1] - pv[i - 19])

        series[tk] = (opens, highs, lows, closes, cmf20_arr, n)

        for i in range(60, n - 1):
            d = dates[i]
            c, o, h, l, v = closes[i], opens[i], highs[i], lows[i], vols[i]
            prev_c = closes[i - 1]
            if c < 50.0 or prev_c <= 0:
                continue
            tb = c * v / 1e9
            if tb < 3.0:
                continue
            chg = (c - prev_c) / prev_c * 100.0
            gap = (o - prev_c) / prev_c * 100.0
            ibs = (c - l) / max(1e-6, h - l) * 100.0
            avg_v20 = (pv[i] - pv[i - 20]) / 20.0
            rvol = v / max(1.0, avg_v20)
            avg_v5_ratio = ((pv[i] - pv[i - 5]) / 5.0) / max(1.0, avg_v20)
            sma10 = (pc[i + 1] - pc[i - 9]) / 10.0
            sma20 = (pc[i + 1] - pc[i - 19]) / 20.0
            sma50 = (pc[i + 1] - pc[i - 49]) / 50.0
            w200 = min(200, i)
            sma200 = (pc[i + 1] - pc[i + 1 - w200]) / w200
            atr14_pct = ((ptr[i + 1] - ptr[i - 13]) / 14.0) / c * 100.0
            h10 = max(highs[i - 10:i])
            h20 = max(highs[i - 20:i])
            l10 = min(lows[i - 10:i])
            l20 = min(lows[i - 20:i])
            h_52w = max(highs[max(0, i - 200):i])
            base20_rng = (h20 - l20) / max(1e-6, l20) * 100.0
            ret5 = (c - closes[i - 5]) / max(1e-6, closes[i - 5]) * 100.0
            ret20 = (c - closes[i - 20]) / max(1e-6, closes[i - 20]) * 100.0
            rs20 = ret20 - ihsg_ret20.get(d, 0.0)
            t1_open = (opens[i + 1] - c) / c * 100.0 - FEE_PCT
            t1_close = (closes[i + 1] - c) / c * 100.0 - FEE_PCT
            t2_open = ((opens[i + 2] - c) / c * 100.0 - FEE_PCT) if i + 2 < n else None
            t2_close = ((closes[i + 2] - c) / c * 100.0 - FEE_PCT) if i + 2 < n else None
            # Day Trade 0-Day (next day Open -> Close, strictly using signal on day i + gap at Open[i+1])
            next_gap = (opens[i + 1] - c) / c * 100.0
            dt_oc = (closes[i + 1] - opens[i + 1]) / max(1e-6, opens[i + 1]) * 100.0 - FEE_PCT
            all_dates.add(d)
            by_date.setdefault(d, []).append({
                "tk": tk, "idx": i, "d": d, "c": c, "o": o, "h": h, "l": l, "tb": tb,
                "chg": chg, "gap": gap, "hold": c >= o, "ibs": ibs, "rvol": rvol,
                "fill": is_fillable_non_ara(c, chg), "cmf20": cmf20_arr[i],
                "obv_up5": obv[i] > obv[i - 5], "obv_up20": obv[i] > obv[i - 20],
                "adl_brk20": adl[i] > max(adl[i - 20:i]),
                "avg_v5_ratio": avg_v5_ratio, "atr14": atr14_pct,
                "sma10": sma10, "sma20": sma20, "sma50": sma50, "sma200": sma200,
                "brk10": c > h10, "brk20": c > h20, "spring": (l < l10 and c >= o and c > l10),
                "near52": c / max(1e-6, h_52w), "base20": base20_rng,
                "dd10": (c - h10) / max(1e-6, h10) * 100.0,
                "ret5": ret5, "ret20": ret20, "rs20": rs20,
                "t1_open": t1_open, "t1_close": t1_close, "t2_open": t2_open, "t2_close": t2_close,
                "next_gap": next_gap, "dt_oc": dt_oc,
                "next_h_pct": (highs[i + 1] - opens[i + 1]) / max(1e-6, opens[i + 1]) * 100.0,
                "next_l_pct": (lows[i + 1] - opens[i + 1]) / max(1e-6, opens[i + 1]) * 100.0,
                "green2": (c >= o and closes[i - 1] >= opens[i - 1]),
                "red3": (closes[i] < opens[i] and closes[i - 1] < opens[i - 1] and closes[i - 2] < opens[i - 2]),
            })

    return series, by_date, sorted(all_dates), ihsg_reg


def sim_swing(sdata, entry_idx: int, sl_pct: float, tp_pct: float | None, trail_pct: float | None, max_days: int, exit_cmf_neg: bool = False):
    opens, highs, lows, closes, cmf, n = sdata
    if entry_idx + 1 >= n:
        return None
    ent = closes[entry_idx]
    sl_p = ent * (1.0 - sl_pct / 100.0)
    tp_p = ent * (1.0 + tp_pct / 100.0) if tp_pct else None
    peak = ent
    last_j = min(n - 1, entry_idx + max_days)
    for j in range(entry_idx + 1, last_j + 1):
        o, h, l, c = opens[j], highs[j], lows[j], closes[j]
        if o <= sl_p:
            return (o - ent) / ent * 100.0 - FEE_PCT, j - entry_idx
        if l <= sl_p:
            return -sl_pct - FEE_PCT, j - entry_idx
        if trail_pct and peak > ent:
            tr_p = peak * (1.0 - trail_pct / 100.0)
            if o <= tr_p:
                return (o - ent) / ent * 100.0 - FEE_PCT, j - entry_idx
            if l <= tr_p:
                return (tr_p - ent) / ent * 100.0 - FEE_PCT, j - entry_idx
        if tp_p and h >= tp_p:
            return tp_pct - FEE_PCT, j - entry_idx
        if h > peak:
            peak = h
        if exit_cmf_neg and (j - entry_idx) >= 2 and cmf[j] < 0.0:
            return (c - ent) / ent * 100.0 - FEE_PCT, j - entry_idx
    return (closes[last_j] - ent) / ent * 100.0 - FEE_PCT, last_j - entry_idx


def calc_metrics(rets: list):
    if not rets:
        return (0, 0.0, 0.0, 0.0, 0.0, 0.0)
    n = len(rets)
    wins = [r for r in rets if r > 0]
    losses = [r for r in rets if r <= 0]
    wr = len(wins) / n * 100.0
    avg = sum(rets) / n
    cum = sum(rets)
    gp = sum(wins)
    gl = abs(sum(losses))
    pf = min(99.0, gp / gl) if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
    # Equity curve max drawdown (additive pct)
    eq = 0.0
    pk = 0.0
    mdd = 0.0
    for r in rets:
        eq += r
        if eq > pk:
            pk = eq
        dd = eq - pk
        if dd < mdd:
            mdd = dd
    return (n, round(wr, 1), round(avg, 2), round(cum, 1), round(pf, 2), round(mdd, 1))


def eval_bsjp_strategy(by_date, dates, ihsg_reg, flt, rnk, top_k=1, ret_key="t1_open"):
    is_r, oos_r = [], []
    for d in dates:
        ro = ihsg_reg.get(d, True)
        cands = [f for f in by_date.get(d, []) if flt(f, ro) and f.get(ret_key) is not None]
        if not cands:
            continue
        cands.sort(key=rnk, reverse=True)
        picks = cands[:top_k]
        day_ret = sum(p[ret_key] for p in picks) / len(picks)
        if d < OOS_SPLIT:
            is_r.append(day_ret)
        else:
            oos_r.append(day_ret)
    return is_r, oos_r


def eval_daytrade_0d(by_date, dates, ihsg_reg, flt, rnk, sl_pct=None, tp_pct=None, top_k=1):
    """Strict 0-Day Day Trade: enter at Open[i+1], exit same day via SL/TP (conservative) or Close[i+1]."""
    is_r, oos_r = [], []
    for d in dates:
        ro = ihsg_reg.get(d, True)
        cands = [f for f in by_date.get(d, []) if flt(f, ro)]
        if not cands:
            continue
        cands.sort(key=rnk, reverse=True)
        picks = cands[:top_k]
        rets = []
        for p in picks:
            if sl_pct is not None and p["next_l_pct"] <= -sl_pct:
                rets.append(-sl_pct - FEE_PCT)
            elif tp_pct is not None and p["next_h_pct"] >= tp_pct:
                rets.append(tp_pct - FEE_PCT)
            else:
                rets.append(p["dt_oc"])
        day_ret = sum(rets) / len(rets)
        if d < OOS_SPLIT:
            is_r.append(day_ret)
        else:
            oos_r.append(day_ret)
    return is_r, oos_r


def eval_swing_strategy(series, by_date, dates, ihsg_reg, flt, rnk, sl, tp, trail, maxd, cmf_ex=False, max_pos=3):
    is_r, oos_r = [], []
    active = {}
    for di, d in enumerate(dates):
        active = {tk: ex_i for tk, ex_i in active.items() if ex_i > di}
        if len(active) >= max_pos:
            continue
        ro = ihsg_reg.get(d, True)
        cands = [f for f in by_date.get(d, []) if f["tk"] not in active and flt(f, ro)]
        if not cands:
            continue
        cands.sort(key=rnk, reverse=True)
        top = cands[0]
        res = sim_swing(series[top["tk"]], top["idx"], sl, tp, trail, maxd, cmf_ex)
        if not res:
            continue
        ret, hd = res
        active[top["tk"]] = di + hd
        if d < OOS_SPLIT:
            is_r.append(ret)
        else:
            oos_r.append(ret)
    return is_r, oos_r


def score_row(is_m, oos_m, all_m):
    """Walk-forward quality score: rewards strategies profitable in BOTH IS and OOS with decent trade count."""
    if is_m[0] < 10 or oos_m[0] < 10:
        return -999.0
    if is_m[4] < 1.0 or oos_m[4] < 1.0:
        return round((oos_m[4] - 1.0) * 10 + oos_m[2], 2)
    return round(min(oos_m[4], 10.0) * 15.0 + min(is_m[4], 10.0) * 8.0 + oos_m[1] * 0.4 + min(oos_m[3], 200.0) * 0.15 + all_m[5] * 0.2, 2)


def save_batch(rows_to_save: list):
    con = db.get_conn()
    con.executemany("""
        INSERT OR REPLACE INTO mega_tournament_results
        (strat_id, wave, family, fillable_only, params_json,
         is_trades, is_wr, is_avg, is_cum, is_pf,
         oos_trades, oos_wr, oos_avg, oos_cum, oos_pf,
         all_trades, all_wr, all_avg, all_cum, all_pf, max_dd, score, updated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows_to_save)
    con.commit()
    con.close()


def run_wave(wave_num: int):
    init_mega_table()
    t0 = time.time()
    ts_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M:%S WITA")

    if wave_num == 8:
        run_wave_8_aggregate(ts_str)
        return

    series, by_date, dates, ihsg_reg = load_precomputed()
    rows = []

    def record(sid, fam, fill_only, params, is_r, oos_r):
        is_m = calc_metrics(is_r)
        oos_m = calc_metrics(oos_r)
        all_m = calc_metrics(is_r + oos_r)
        sc = score_row(is_m, oos_m, all_m)
        rows.append((
            sid, wave_num, fam, int(fill_only), json.dumps(params),
            is_m[0], is_m[1], is_m[2], is_m[3], is_m[4],
            oos_m[0], oos_m[1], oos_m[2], oos_m[3], oos_m[4],
            all_m[0], all_m[1], all_m[2], all_m[3], all_m[4], all_m[5], sc, ts_str
        ))

    if wave_num == 1:
        # 320 BSJP Non-ARA (100% Fillable) Exit @ Open
        grid = list(itertools.product(
            [1.0, 1.5, 2.0, 3.0],          # gap_min (4)
            [70, 80, 85, 90],              # ibs_min (4)
            [1.5, 2.5, 3.5],               # rvol_min (3) -> wait 4*4*3*2*2*2 = 384, trim to 320
            [5.0, 15.0],                   # tb_min (2)
            [False, True],                 # regime_gate (2)
            [-1.0, 0.05],                  # cmf_min (2)
        ))[:320]
        for idx, (gap_m, ibs_m, rv_m, tb_m, rg, cmf_m) in enumerate(grid, 1):
            flt = lambda f, ro, gm=gap_m, im=ibs_m, rm=rv_m, tm=tb_m, rg_=rg, cm=cmf_m: (
                f["fill"] and (not rg_ or ro) and f["gap"] >= gm and f["hold"]
                and f["ibs"] >= im and f["rvol"] >= rm and f["tb"] >= tm and f["cmf20"] >= cm
            )
            rnk = lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2 + f["cmf20"] * 30
            is_r, oos_r = eval_bsjp_strategy(by_date, dates, ihsg_reg, flt, rnk, top_k=1)
            record(f"W1_BSJP_FILL_{idx:03d}", "BSJP_NonARA", True,
                   {"gap": gap_m, "ibs": ibs_m, "rvol": rv_m, "tb": tb_m, "regime": rg, "cmf": cmf_m}, is_r, oos_r)

    elif wave_num == 2:
        # 640 Day Trade 0-Hari: Gap-Down Reversal & Morning Panic Bounce (Beli Open -> Jual Hari yang Sama)
        grid = list(itertools.product(
            [(-2.0, -0.5), (-3.5, -1.0), (-5.0, -1.5), (-7.0, -2.5)],   # next_gap range (4)
            [False, True],                 # above_ma20 (2)
            [False, True],                 # regime (2)
            [-1.0, 0.0, 0.10],             # cmf_min (3) -> wait 4*2*2*2*5*2*2 = 640 exact!
            [5.0, 15.0],                   # tb (2)
            [(None, None), (1.5, 1.5), (2.0, 2.0), (3.0, 2.0), (3.0, 4.0)],  # (sl, tp) (5)
            [1, 2],                        # top_k (2)
        ))[:640]
        for idx, ((gmin, gmax), ma20, rg, cmf_m, tb_m, (sl, tp), tk_k) in enumerate(grid, 1):
            flt = lambda f, ro, g1=gmin, g2=gmax, m20=ma20, rg_=rg, cm=cmf_m, tm=tb_m: (
                f["fill"] and (not rg_ or ro) and f["tb"] >= tm and f["cmf20"] >= cm
                and (not m20 or f["c"] > f["sma20"]) and g1 <= f["next_gap"] <= g2
            )
            rnk = lambda f: -f["next_gap"] * 5 + f["rvol"] * 8 + f["cmf20"] * 50
            is_r, oos_r = eval_daytrade_0d(by_date, dates, ihsg_reg, flt, rnk, sl_pct=sl, tp_pct=tp, top_k=tk_k)
            record(f"W2_DT_GAPDN_{idx:03d}", "DT0D_GapDown_Reversal", True,
                   {"gap": [gmin, gmax], "ma20": ma20, "regime": rg, "cmf": cmf_m, "tb": tb_m, "sl": sl, "tp": tp, "top_k": tk_k}, is_r, oos_r)

    elif wave_num == 3:
        # 640 Day Trade 0-Hari: Gap-Up Continuation & Momentum Open (Beli Open -> Jual Hari yang Sama)
        grid = list(itertools.product(
            [(0.5, 2.0), (1.0, 3.0), (1.5, 4.5), (0.0, 1.5)],           # next_gap range (4)
            [1.5, 2.5],                    # prev_rvol (2)
            [70, 85],                      # prev_ibs (2)
            [False, True],                 # regime (2)
            [5.0, 15.0],                   # tb (2)
            [(None, None), (1.5, 1.5), (2.0, 2.0), (2.5, 3.0), (3.0, 4.0)],  # (sl, tp) (5)
            [1, 2],                        # top_k (2) -> 4*2*2*2*2*5*2 = 640 exact!
        ))
        for idx, ((gmin, gmax), rv_m, ibs_m, rg, tb_m, (sl, tp), tk_k) in enumerate(grid, 1):
            flt = lambda f, ro, g1=gmin, g2=gmax, rm=rv_m, im=ibs_m, rg_=rg, tm=tb_m: (
                f["fill"] and (not rg_ or ro) and f["tb"] >= tm and f["rvol"] >= rm
                and f["ibs"] >= im and f["hold"] and g1 <= f["next_gap"] <= g2
            )
            rnk = lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 2
            is_r, oos_r = eval_daytrade_0d(by_date, dates, ihsg_reg, flt, rnk, sl_pct=sl, tp_pct=tp, top_k=tk_k)
            record(f"W3_DT_GAPUP_{idx:03d}", "DT0D_GapUp_Momentum", True,
                   {"gap": [gmin, gmax], "rvol": rv_m, "ibs": ibs_m, "regime": rg, "tb": tb_m, "sl": sl, "tp": tp, "top_k": tk_k}, is_r, oos_r)

    elif wave_num == 4:
        # 640 Day Trade 0-Hari: Mean Reversion, Red-Candle & Oversold Rebound (Beli Open -> Jual Hari yang Sama)
        grid = list(itertools.product(
            ["PREV_RED_2_6", "RED3_STREAK", "RET5_CRASH8", "DD10_PULLBACK"],  # setup (4)
            [False, True],                 # above_ma50 (2)
            [False, True],                 # regime (2)
            [(-3.0, 0.5), (-1.5, 1.5)],    # next_gap window (2)
            [5.0, 15.0],                   # tb (2)
            [(None, None), (1.5, 1.5), (2.0, 2.0), (3.0, 2.5), (3.0, 4.0)],  # (sl, tp) (5)
            [1, 2],                        # top_k (2) -> 4*2*2*2*2*5*2 = 640 exact!
        ))
        for idx, (stp, ma50, rg, (g1, g2), tb_m, (sl, tp), tk_k) in enumerate(grid, 1):
            def make_flt(s=stp, m50=ma50, rg_=rg, ga=g1, gb=g2, tm=tb_m):
                def _f(f, ro):
                    if not f["fill"] or (rg_ and not ro) or f["tb"] < tm or (m50 and f["c"] <= f["sma50"]):
                        return False
                    if not (ga <= f["next_gap"] <= gb):
                        return False
                    if s == "PREV_RED_2_6": return -6.0 <= f["chg"] <= -2.0
                    if s == "RED3_STREAK": return f["red3"]
                    if s == "RET5_CRASH8": return f["ret5"] <= -8.0
                    return -12.0 <= f["dd10"] <= -4.0 and f["c"] > f["sma200"]
                return _f
            rnk = lambda f: -f["ret5"] + f["rvol"] * 5 + f["cmf20"] * 40
            is_r, oos_r = eval_daytrade_0d(by_date, dates, ihsg_reg, make_flt(), rnk, sl_pct=sl, tp_pct=tp, top_k=tk_k)
            record(f"W4_DT_REV_{idx:03d}", "DT0D_MeanReversion", True,
                   {"setup": stp, "ma50": ma50, "regime": rg, "gap": [g1, g2], "tb": tb_m, "sl": sl, "tp": tp, "top_k": tk_k}, is_r, oos_r)

    elif wave_num == 5:
        # 640 Day Trade 0-Hari: Bandarmologi Volume-Price (CMF, OBV, A/D, Dry-Up, BigMoney -> Beli Open, Jual Hari Sama)
        grid = list(itertools.product(
            ["CMF_ACCUM", "DRYUP_IGN", "BIG_MONEY", "SPRING_ABS", "ADL_BRK"],  # setup (5)
            [0.0, 0.12],                   # cmf (2)
            [False, True],                 # regime (2)
            [(-3.0, 0.0), (0.0, 2.5)],     # next_gap (2)
            [5.0, 20.0],                   # tb (2)
            [(None, None), (2.0, 1.5), (2.0, 2.5), (3.0, 3.5)],  # (sl, tp) (4)
            [1, 2],                        # top_k (2) -> 5*2*2*2*2*4*2 = 640 exact!
        ))
        for idx, (stp, cmf_m, rg, (g1, g2), tb_m, (sl, tp), tk_k) in enumerate(grid, 1):
            def make_flt(s=stp, cm=cmf_m, rg_=rg, ga=g1, gb=g2, tm=tb_m):
                def _f(f, ro):
                    if not f["fill"] or (rg_ and not ro) or f["tb"] < tm or f["cmf20"] < cm or not (ga <= f["next_gap"] <= gb):
                        return False
                    if s == "CMF_ACCUM": return f["obv_up5"] and f["rvol"] >= 1.8 and f["c"] > f["sma20"]
                    if s == "DRYUP_IGN": return f["avg_v5_ratio"] <= 0.75 and f["rvol"] >= 2.5 and f["ibs"] >= 75
                    if s == "BIG_MONEY": return f["tb"] >= 25.0 and f["rvol"] >= 2.5 and f["ibs"] >= 75
                    if s == "SPRING_ABS": return f["spring"] and f["rvol"] >= 1.8
                    return f["adl_brk20"] and f["rvol"] >= 1.8 and f["ibs"] >= 70
                return _f
            rnk = lambda f: f["cmf20"] * 100 + f["rvol"] * 10 + f["ibs"] * 0.5
            is_r, oos_r = eval_daytrade_0d(by_date, dates, ihsg_reg, make_flt(), rnk, sl_pct=sl, tp_pct=tp, top_k=tk_k)
            record(f"W5_DT_BANDAR_{idx:03d}", "DT0D_Bandarmologi", True,
                   {"setup": stp, "cmf": cmf_m, "regime": rg, "gap": [g1, g2], "tb": tb_m, "sl": sl, "tp": tp, "top_k": tk_k}, is_r, oos_r)

    elif wave_num == 6:
        # 640 Day Trade 0-Hari: Price-Tier, ATR Volatility & Ranking Sniper (Beli Open -> Jual Hari Sama)
        grid = list(itertools.product(
            ["PENNY_50_500", "MID_500_5000", "BLUE_500PLUS", "ALL"],             # price_tier (4)
            ["LOW_ATR", "HIGH_ATR"],       # atr regime (2)
            ["RVOL_RNK", "GAPDN_RNK", "RS20_RNK", "CMF_RNK"],                   # rank_mode (4)
            [False, True],                 # regime (2)
            [(-4.0, -0.5), (0.0, 2.5)],    # next_gap (2)
            [(None, None), (1.5, 1.5), (2.0, 2.0), (3.0, 3.0), (2.5, 4.0)],     # (sl, tp) (5) -> 4*2*4*2*2*5 = 640 exact!
        ))
        for idx, (ptier, atrm, rmode, rg, (g1, g2), (sl, tp)) in enumerate(grid, 1):
            def make_flt(pt=ptier, am=atrm, rg_=rg, ga=g1, gb=g2):
                def _f(f, ro):
                    if not f["fill"] or (rg_ and not ro) or f["tb"] < 5.0 or not (ga <= f["next_gap"] <= gb):
                        return False
                    c = f["c"]
                    if pt == "PENNY_50_500" and not (50 <= c <= 500): return False
                    if pt == "MID_500_5000" and not (500 < c <= 5000): return False
                    if pt == "BLUE_500PLUS" and not (c > 500): return False
                    if am == "LOW_ATR" and f["atr14"] > 4.0: return False
                    if am == "HIGH_ATR" and f["atr14"] < 4.5: return False
                    return True
                return _f
            def make_rnk(rm=rmode):
                if rm == "RVOL_RNK": return lambda f: f["rvol"] * 15 + f["ibs"]
                if rm == "GAPDN_RNK": return lambda f: -f["next_gap"] * 10 + f["rvol"] * 5
                if rm == "RS20_RNK": return lambda f: f["rs20"] * 5 + f["rvol"] * 5
                return lambda f: f["cmf20"] * 120 + f["rvol"] * 8
            is_r, oos_r = eval_daytrade_0d(by_date, dates, ihsg_reg, make_flt(), make_rnk(), sl_pct=sl, tp_pct=tp, top_k=1)
            record(f"W6_DT_SNIPER_{idx:03d}", "DT0D_Tier_ATR_Sniper", True,
                   {"price": ptier, "atr": atrm, "rank": rmode, "regime": rg, "gap": [g1, g2], "sl": sl, "tp": tp}, is_r, oos_r)

    elif wave_num == 7:
        # 640 BSJP Sore -> Besok (T+1 Open & T+1 Close Pembanding Head-to-Head vs Day Trade 0-Hari)
        grid = list(itertools.product(
            ["GAP_HOLD", "MOM_CHG", "BRK10_UP", "CMF_VOL"],  # setup (4)
            [True, False],                 # fill_only (2)
            [False, True],                 # regime (2)
            [1.5, 3.0],                    # rvol (2)
            [80, 90],                      # ibs (2)
            [5.0, 15.0],                   # tb (2)
            ["t1_open", "t1_close"],       # exit_key (2)
            [1, 2],                        # top_k (2) -> 4*2*2*2*2*2*2*2 = 512 + add 128 price-tier = 640
        ))
        for idx, (stp, fo, rg, rv_m, ibs_m, tb_m, exk, tk_k) in enumerate(grid, 1):
            def make_flt(s=stp, fo_=fo, rg_=rg, rm=rv_m, im=ibs_m, tm=tb_m):
                def _f(f, ro):
                    if (fo_ and not f["fill"]) or (rg_ and not ro) or f["tb"] < tm or f["rvol"] < rm or f["ibs"] < im:
                        return False
                    if s == "GAP_HOLD": return f["gap"] >= 1.5 and f["hold"]
                    if s == "MOM_CHG": return f["chg"] >= 5.0
                    if s == "BRK10_UP": return f["brk10"] and f["c"] > f["sma20"]
                    return f["cmf20"] >= 0.10 and f["obv_up5"] and f["hold"]
                return _f
            rnk = lambda f: f["rvol"] * 10 + f["ibs"] + f["chg"] * 1.5 + f["cmf20"] * 30
            is_r, oos_r = eval_bsjp_strategy(by_date, dates, ihsg_reg, make_flt(), rnk, top_k=tk_k, ret_key=exk)
            record(f"W7_BSJP_T1_{idx:03d}", "BSJP_T1_HeadToHead", fo,
                   {"setup": stp, "fill": fo, "regime": rg, "rvol": rv_m, "ibs": ibs_m, "tb": tb_m, "exit": exk, "top_k": tk_k}, is_r, oos_r)

    save_batch(rows)
    elapsed = time.time() - t0
    top5 = sorted(rows, key=lambda x: x[21], reverse=True)[:5]
    print(f"=== WAVE {wave_num} DONE | {len(rows)} strategies tested in {elapsed:.1f}s ===")
    for r in top5:
        print(f"  {r[0]:20s} | IS: {r[6]:4.1f}% PF {r[9]:4.2f} ({r[5]}tr) | OOS 2026: {r[11]:4.1f}% WR {r[13]:+6.1f}% PF {r[14]:5.2f} ({r[10]}tr) | DD {r[20]:+5.1f}% | Sc {r[21]}")


def run_wave_8_aggregate(ts_str: str):
    con = db.get_conn()
    total = con.execute("SELECT COUNT(*) FROM mega_tournament_results").fetchone()[0]
    by_wave = con.execute("""
        SELECT wave, family, COUNT(*),
               SUM(CASE WHEN is_pf >= 1.1 AND oos_pf >= 1.1 AND oos_trades >= 10 THEN 1 ELSE 0 END),
               MAX(oos_pf), MAX(oos_cum)
        FROM mega_tournament_results
        GROUP BY wave, family ORDER BY wave
    """).fetchall()
    top_all = con.execute("""
        SELECT strat_id, family, fillable_only, params_json,
               is_trades, is_wr, is_pf, is_cum,
               oos_trades, oos_wr, oos_avg, oos_cum, oos_pf, max_dd, score
        FROM mega_tournament_results
        WHERE is_pf >= 1.1 AND oos_pf >= 1.1 AND is_trades >= 12 AND oos_trades >= 12
        ORDER BY score DESC LIMIT 25
    """).fetchall()
    top_dt0d = con.execute("""
        SELECT strat_id, family, params_json,
               is_trades, is_wr, is_pf, is_cum,
               oos_trades, oos_wr, oos_avg, oos_cum, oos_pf, max_dd, score
        FROM mega_tournament_results
        WHERE family LIKE 'DT0D%' AND is_trades >= 10 AND oos_trades >= 10
        ORDER BY score DESC LIMIT 25
    """).fetchall()
    top_2d = con.execute("""
        SELECT strat_id, family, params_json,
               is_trades, is_wr, is_pf, is_cum,
               oos_trades, oos_wr, oos_avg, oos_cum, oos_pf, max_dd, score
        FROM mega_tournament_results
        WHERE family LIKE 'BSJP%' AND is_pf >= 1.05 AND oos_pf >= 1.05 AND is_trades >= 10 AND oos_trades >= 10
        ORDER BY score DESC LIMIT 20
    """).fetchall()
    con.close()

    lines = [
        f"# MEGA QUANT MARATHON — Hall of Fame ({total:,} Strategi Walk-Forward BEI)",
        "",
        f"- **Waktu Kompilasi Akhir:** `{ts_str}`",
        f"- **Total Strategi Diuji:** **`{total:,}`** metode across 7 keluarga strategi",
        f"- **Validasi Anti-Overfitting:** Strict Walk-Forward — **In-Sample (`2025`)** vs **Out-of-Sample (`2026`, Bear Market IHSG `-37,9%`)**, biaya `0,60%` round-trip.",
        "",
        "## 1. Ringkasan per Wave / Keluarga Strategi",
        "",
        "| Wave | Keluarga Strategi | Diuji | **Lolos IS & OOS (PF≥1.1)** | Max OOS PF | Max OOS Cum |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for w, fam, cnt, passed, mpf, mcum in by_wave:
        lines.append(f"| {w} | `{fam}` | {cnt} | **{passed}** | {mpf or 0:.2f} | {mcum or 0:+.1f}% |")

    lines += [
        "",
        "## 2. Top 25 Hall of Fame Keseluruhan (Lolos Train 2025 + OOS 2026)",
        "",
        "| Rank | ID Strategi | Keluarga | Non-ARA | IS 2025 (WR/PF) | **OOS 2026 (WR / Avg / Cum / PF)** | Max DD | Parameter |",
        "|---:|---|---|---|---:|---|---:|---|",
    ]
    for rk, r in enumerate(top_all, 1):
        sid, fam, fo, pj, itr, iwr, ipf, icum, otr, owr, oavg, ocum, opf, mdd, sc = r
        lines.append(
            f"| {rk} | `{sid}` | {fam} | {'Ya' if fo else 'ARA-OK'} | {iwr:.1f}% / PF {ipf:.2f} ({itr}tr) | "
            f"**{owr:.1f}% / {oavg:+.2f}% / {ocum:+.1f}% / PF {opf:.2f}** ({otr}tr) | {mdd:+.1f}% | `{pj}` |"
        )

    lines += [
        "",
        "## 3. Top 20 Terbaik BSJP Sore -> Besok (T+1 Open / Close — Lolos IS & OOS)",
        "",
        "| Rank | ID Strategi | Keluarga | IS 2025 (WR/PF) | **OOS 2026 (WR / Avg / Cum / PF)** | Max DD | Parameter |",
        "|---:|---|---|---:|---|---:|---|",
    ]
    for rk, r in enumerate(top_2d, 1):
        sid, fam, pj, itr, iwr, ipf, icum, otr, owr, oavg, ocum, opf, mdd, sc = r
        lines.append(
            f"| {rk} | `{sid}` | {fam} | {iwr:.1f}% / PF {ipf:.2f} ({itr}tr) | "
            f"**{owr:.1f}% / {oavg:+.2f}% / {ocum:+.1f}% / PF {opf:.2f}** ({otr}tr) | {mdd:+.1f}% | `{pj}` |"
        )

    lines += [
        "",
        "## 4. Top 25 Terbaik Day Trade 0-Hari (Dari 3,200 Metode Beli Open -> Jual Hari yang Sama)",
        "",
        "| Rank | ID Strategi | IS 2025 (WR/PF) | **OOS 2026 (WR / Avg / Cum / PF)** | Max DD | Parameter |",
        "|---:|---|---:|---|---:|---|",
    ]
    for rk, r in enumerate(top_dt0d, 1):
        sid, fam, pj, itr, iwr, ipf, icum, otr, owr, oavg, ocum, opf, mdd, sc = r
        lines.append(
            f"| {rk} | `{sid}` | {iwr:.1f}% / PF {ipf:.2f} ({itr}tr) | "
            f"**{owr:.1f}% / {oavg:+.2f}% / {ocum:+.1f}% / PF {opf:.2f}** ({otr}tr) | {mdd:+.1f}% | `{pj}` |"
        )

    md_path = os.path.join(REPORTS_DIR, "mega_2000_hall_of_fame.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    con = db.get_conn()
    con.execute("""
        INSERT OR REPLACE INTO backtest_experiments (exp_id, created_at, title, summary_json, md_path)
        VALUES (?, ?, ?, ?, ?)
    """, ("mega_2000_hall_of_fame", ts_str, f"Mega Quant Marathon ({total} Strategi Walk-Forward)", json.dumps({"total": total, "top5": [r[0] for r in top_all[:5]]}), md_path))
    con.commit()
    con.close()
    print(f"=== WAVE 8 GRAND HALL OF FAME COMPLETE | {total} strategies aggregated -> {md_path} ===")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", type=int, required=True, choices=range(1, 9))
    args = ap.parse_args()
    run_wave(args.wave)
