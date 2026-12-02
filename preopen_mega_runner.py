#!/usr/bin/env python3
"""
quant_engine/preopen_mega_runner.py
Mega Walk-Forward Quant Marathon: 3,200 Strategi Screening Zero-Lookahead
untuk Eksekusi Pre-Opening BEI: Match 08:58 WIB -> Sell 09:02 WIB (Real 2m Intraday Bars).

5 Waves x 640 strategi = 3,200 strategi unik:
  Wave 1: Panic Flush & Gap-Down Snapback (IEP < 0%)
  Wave 2: Oversold Rebound & Short-Covering Burst (Prev Red/Oversold + IEP > 0%)
  Wave 3: Momentum Breakout, IBS, CMF20 & OBV Continuation
  Wave 4: Overnight Macro (US/IHSG) + KSEI Institutional + ATR% & Tick Microstructure
  Wave 5: Multi-Exit (09:02 vs 09:04 vs 09:06) & Top-K Daily Portfolio + Final Hall of Fame Report

Semua hasil disimpan ke quant_100.db (tabel preopen_mega_results + backtest_experiments)
DAN reports/preopen_mega_3200_hall_of_fame.md.
"""

import argparse
import itertools
import json
import os
import sqlite3
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_DAILY_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_976.json")
CACHE_5Y_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_5y.json")
CACHE_2M_100 = os.path.join(ENGINE_DIR, "intraday_2m_cache_100.json")
CACHE_2M_250 = os.path.join(ENGINE_DIR, "intraday_2m_cache_250.json")
KSEI_DB_PATH = "/root/.local/share/idx/ownership.sqlite"
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import bsjp_screener as bs
import methods_100 as m100

WIB = timezone(timedelta(hours=7))
WITA = timezone(timedelta(hours=8))
FEE_STD = 0.40
FEE_CONS = 0.60


def init_db():
    con = db.get_conn()
    con.execute("""
        CREATE TABLE IF NOT EXISTS preopen_mega_results (
            strat_id TEXT PRIMARY KEY,
            wave INTEGER NOT NULL,
            family TEXT NOT NULL,
            params_json TEXT NOT NULL,
            all_n INTEGER,
            wr_gross REAL,
            wr_net40 REAL,
            wr_net60 REAL,
            avg_net40 REAL,
            cum_net40 REAL,
            pf_net40 REAL,
            is_n INTEGER,
            is_wr REAL,
            is_pf REAL,
            oos_n INTEGER,
            oos_wr REAL,
            oos_pf REAL,
            oos_avg REAL,
            hit1_pct REAL,
            wr_904 REAL,
            updated_at TEXT
        )
    """)
    con.commit()
    con.close()


def fetch_2m_ticker(tk: str):
    time.sleep(0.06)
    res = m100.fetch_yahoo(f"{tk}.JK", "60d", "2m")
    bars, _ = m100.parse_bars(res)
    if not bars:
        return tk, {}
    by_day = {}
    for b in bars:
        dt = datetime.fromtimestamp(b["t"], WIB)
        d_str = dt.strftime("%Y-%m-%d")
        hm = dt.strftime("%H:%M")
        if hm in ("09:00", "09:02", "09:04"):
            by_day.setdefault(d_str, {})[hm] = {
                "o": float(b["o"]), "h": float(b["h"]),
                "l": float(b["l"]), "c": float(b["c"]), "v": float(b["v"]),
            }
    return tk, by_day


def load_or_build_2m_250(daily_stocks: dict, target: int = 250) -> dict:
    existing = {}
    for p in (CACHE_2M_250, CACHE_2M_100):
        if os.path.exists(p):
            try:
                d = json.load(open(p, encoding="utf-8")).get("stocks", {})
                if len(d) > len(existing):
                    existing = d
            except Exception:
                pass
    if len(existing) >= 210:
        return existing

    liq = []
    for tk, info in daily_stocks.items():
        bars = info.get("bars", [])
        if len(bars) < 30:
            continue
        avg_tb = sum(float(b["c"]) * float(b["v"]) for b in bars[-20:]) / 20.0 / 1e9
        if avg_tb >= 2.0:
            liq.append((avg_tb, tk))
    liq.sort(reverse=True)
    need = [tk for _, tk in liq[:target] if tk not in existing]
    print(f"Expanding 2m intraday cache: existing={len(existing)}, fetching {len(need)} more liquid stocks...")
    if need:
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = [ex.submit(fetch_2m_ticker, tk) for tk in need]
            for f in as_completed(futs):
                tk, by_day = f.result()
                if by_day:
                    existing[tk] = by_day
        with open(CACHE_2M_250, "w", encoding="utf-8") as f:
            json.dump({"generated_at": datetime.now(WITA).isoformat(), "stocks": existing}, f)
    return existing


def bei_tick_size(p: float) -> float:
    if p < 200: return 1.0
    if p < 500: return 2.0
    if p < 2000: return 5.0
    if p < 5000: return 10.0
    return 25.0


def build_dataset():
    daily_stocks = json.load(open(CACHE_DAILY_PATH, encoding="utf-8")).get("stocks", {})
    intraday_2m = load_or_build_2m_250(daily_stocks, target=250)

    # Load macro (IHSG & SP500) from 5y cache
    macro5 = json.load(open(CACHE_5Y_PATH, encoding="utf-8")).get("macro", {})
    ihsg_raw = macro5.get("IHSG", {})
    ihsg_items = sorted((d, float(c)) for d, c in ihsg_raw.items() if c is not None)
    ihsg_reg = {}
    cls = []
    for d, c in ihsg_items:
        cls.append(c)
        ihsg_reg[d] = (c >= sum(cls[-20:]) / 20.0 * 0.995) if len(cls) >= 20 else True

    sp_raw = macro5.get("SP500", {})
    sp_items = sorted((d, float(c)) for d, c in sp_raw.items() if c is not None)
    sp_ret = {}
    for i in range(1, len(sp_items)):
        sp_ret[sp_items[i][0]] = (sp_items[i][1] - sp_items[i - 1][1]) / max(1e-6, sp_items[i - 1][1]) * 100.0
    sp_dates = sorted(sp_ret.keys())

    def prev_sp_ret(d_str: str) -> float:
        # Most recent US close strictly < d_str (100% known before 08:58 WIB)
        val = 0.0
        for sd in sp_dates:
            if sd < d_str:
                val = sp_ret[sd]
            else:
                break
        return val

    # Load KSEI inst delta map
    _, ksei_map = bs.load_ksei_inst_delta()

    dataset = []
    all_dates_set = set()
    for tk, day_map in intraday_2m.items():
        bars = daily_stocks.get(tk, {}).get("bars", [])
        if len(bars) < 30:
            continue
        date_to_idx = {b["date"]: i for i, b in enumerate(bars)}
        n = len(bars)
        opens = [float(b["o"]) for b in bars]
        highs = [float(b["h"]) for b in bars]
        lows = [float(b["l"]) for b in bars]
        closes = [float(b["c"]) for b in bars]
        vols = [float(b["v"]) for b in bars]

        pv = [0.0] * (n + 1)
        pmfv = [0.0] * (n + 1)
        obv = [0.0] * n
        tr = [0.0] * n
        for i in range(n):
            h, l, c, v = highs[i], lows[i], closes[i], vols[i]
            mfm = ((c - l) - (h - c)) / max(1e-6, h - l)
            pv[i + 1] = pv[i] + v
            pmfv[i + 1] = pmfv[i] + mfm * v
            if i == 0:
                obv[i] = 0.0
                tr[i] = h - l
            else:
                obv[i] = obv[i - 1] + (v if c > closes[i - 1] else (-v if c < closes[i - 1] else 0.0))
                tr[i] = max(h - l, abs(h - closes[i - 1]), abs(l - closes[i - 1]))

        k_inst = ksei_map.get(tk, {}).get("d_inst", 0.0)

        for d_str, slots in day_map.items():
            b900 = slots.get("09:00")
            if not b900 or b900["o"] <= 0:
                continue
            idx = date_to_idx.get(d_str)
            if idx is None or idx < 22:
                continue
            p = idx - 1
            cp, op, hp, lp, vp = closes[p], opens[p], highs[p], lows[p], vols[p]
            cpp = closes[p - 1]
            if cp < 50.0 or cpp <= 0:
                continue
            tb_p = cp * vp / 1e9
            chg_p = (cp - cpp) / cpp * 100.0
            gap_p = (op - cpp) / cpp * 100.0
            ibs_p = (cp - lp) / max(1e-6, hp - lp) * 100.0
            avg_v20 = (pv[p] - pv[p - 20]) / 20.0
            rvol_p = vp / max(1.0, avg_v20)
            cmf20_p = (pmfv[p + 1] - pmfv[p - 19]) / max(1.0, pv[p + 1] - pv[p - 19])
            obv_up5 = obv[p] > obv[p - 5]
            sma20_p = sum(closes[p - 19:p + 1]) / 20.0
            h20_p = max(highs[p - 19:p + 1])
            ret3_p = (cp - closes[p - 3]) / max(1e-6, closes[p - 3]) * 100.0
            ret5_p = (cp - closes[p - 5]) / max(1e-6, closes[p - 5]) * 100.0
            atr14_pct = (sum(tr[p - 13:p + 1]) / 14.0) / cp * 100.0

            # RSI14 causal on T-1
            gains, losses = 0.0, 0.0
            for j in range(p - 13, p + 1):
                diff = closes[j] - closes[j - 1]
                if diff > 0: gains += diff
                else: losses -= diff
            rsi14_p = 100.0 - (100.0 / (1.0 + gains / max(1e-6, losses)))

            red_streak = 0
            for j in range(p, max(0, p - 5), -1):
                if closes[j] < closes[j - 1]:
                    red_streak += 1
                else:
                    break

            open_p = b900["o"]
            iep_gap = (open_p - cp) / cp * 100.0
            tick_pct = bei_tick_size(open_p) / open_p * 100.0

            gross902 = (b900["c"] - open_p) / open_p * 100.0
            net40 = gross902 - FEE_STD
            net60 = gross902 - FEE_CONS
            spike2m = (b900["h"] - open_p) / open_p * 100.0
            b902 = slots.get("09:02")
            b904 = slots.get("09:04")
            gross904 = ((b902["c"] - open_p) / open_p * 100.0) if b902 else gross902
            gross906 = ((b904["c"] - open_p) / open_p * 100.0) if b904 else gross904

            all_dates_set.add(d_str)
            dataset.append({
                "date": d_str, "ticker": tk, "cp": cp, "open": open_p,
                "tb_p": tb_p, "chg_p": chg_p, "gap_p": gap_p, "ibs_p": ibs_p,
                "rvol_p": rvol_p, "cmf20_p": cmf20_p, "obv_up5": obv_up5,
                "above_ma20": cp > sma20_p, "near_h20": cp >= 0.97 * h20_p,
                "ret3_p": ret3_p, "ret5_p": ret5_p, "atr14_pct": atr14_pct,
                "rsi14_p": rsi14_p, "red_streak": red_streak,
                "fill_p": bs.is_fillable_non_ara(cp, chg_p),
                "ksei_inst": k_inst, "ihsg_reg": ihsg_reg.get(bars[p]["date"], True),
                "sp_ret": prev_sp_ret(d_str), "iep_gap": iep_gap, "tick_pct": tick_pct,
                "gross902": gross902, "net40": net40, "net60": net60,
                "gross904": gross904, "gross906": gross906, "spike2m": spike2m,
            })

    all_dates = sorted(all_dates_set)
    split = len(all_dates) // 2
    is_dates = set(all_dates[:split])
    oos_dates = set(all_dates[split:])
    return dataset, all_dates, is_dates, oos_dates, len(intraday_2m)


def eval_subset(sub: list, is_dates: set, oos_dates: set, exit_key: str = "gross902") -> dict | None:
    n = len(sub)
    if n < 15:
        return None
    is_sub = [r for r in sub if r["date"] in is_dates]
    oos_sub = [r for r in sub if r["date"] in oos_dates]

    def _m(rows):
        m = len(rows)
        if m == 0:
            return (0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        nets40 = [r[exit_key] - FEE_STD for r in rows]
        nets60 = [r[exit_key] - FEE_CONS for r in rows]
        wg = sum(1 for r in rows if r[exit_key] > 0) / m * 100.0
        w40 = sum(1 for v in nets40 if v > 0) / m * 100.0
        w60 = sum(1 for v in nets60 if v > 0) / m * 100.0
        gp = sum(v for v in nets40 if v > 0)
        gl = abs(sum(v for v in nets40 if v < 0))
        pf = min(99.99, gp / gl) if gl > 1e-9 else (99.99 if gp > 0 else 0.0)
        cum = sum(nets40)
        avg = cum / m
        h1 = sum(1 for r in rows if r["spike2m"] >= 1.0) / m * 100.0
        w904 = sum(1 for r in rows if (r["gross904"] - FEE_STD) > 0) / m * 100.0
        return (m, round(wg, 1), round(w40, 1), round(w60, 1), round(avg, 2), round(cum, 2), round(pf, 2), round(h1, 1), round(w904, 1))

    am = _m(sub)
    im = _m(is_sub)
    om = _m(oos_sub)
    return {
        "all_n": am[0], "wr_gross": am[1], "wr_net40": am[2], "wr_net60": am[3],
        "avg_net40": am[4], "cum_net40": am[5], "pf_net40": am[6],
        "is_n": im[0], "is_wr": im[2], "is_pf": im[6],
        "oos_n": om[0], "oos_wr": om[2], "oos_pf": om[6], "oos_avg": om[4],
        "hit1_pct": am[7], "wr_904": am[8],
    }


def save_rows(rows_to_insert: list):
    con = db.get_conn()
    con.executemany("""
        INSERT OR REPLACE INTO preopen_mega_results
        (strat_id, wave, family, params_json, all_n, wr_gross, wr_net40, wr_net60,
         avg_net40, cum_net40, pf_net40, is_n, is_wr, is_pf, oos_n, oos_wr, oos_pf,
         oos_avg, hit1_pct, wr_904, updated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows_to_insert)
    con.commit()
    con.close()


def run_wave(wave_num: int):
    init_db()
    dataset, all_dates, is_dates, oos_dates, n_stocks = build_dataset()
    now_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M WITA")
    print(f"=== PRE-OPENING MEGA WAVE {wave_num} | {n_stocks} stocks | {len(dataset)} obs | {len(all_dates)} days ===")

    batch = []
    tested = 0

    def rec(sid, fam, params, sub, exit_key="gross902"):
        nonlocal tested
        tested += 1
        st = eval_subset(sub, is_dates, oos_dates, exit_key=exit_key)
        if st is None:
            return
        batch.append((
            sid, wave_num, fam, json.dumps(params),
            st["all_n"], st["wr_gross"], st["wr_net40"], st["wr_net60"],
            st["avg_net40"], st["cum_net40"], st["pf_net40"],
            st["is_n"], st["is_wr"], st["is_pf"],
            st["oos_n"], st["oos_wr"], st["oos_pf"], st["oos_avg"],
            st["hit1_pct"], st["wr_904"], now_str,
        ))

    if wave_num == 1:
        # 640 strategies: Panic Flush & Gap-Down Snapback (IEP < 0%)
        grid = list(itertools.product(
            [(-8.0, -2.0), (-6.0, -1.5), (-5.0, -1.0), (-4.0, -0.5), (-3.0, -0.3)],  # iep_range (5)
            [0.0, 1.2, 1.8, 2.5],               # rvol_min (4)
            [100.0, 55.0, 45.0, 35.0],          # rsi14_max (4)
            ["ANY", "LT500", "MID500_2000", "GT2000"],  # price_tier (4)
            [5.0, 25.0],                        # tb_min (2) -> 5*4*4*4*2 = 640
        ))
        for i, ((g1, g2), rv, rsi_m, pt, tb_m) in enumerate(grid, 1):
            sub = [r for r in dataset
                   if g1 <= r["iep_gap"] <= g2 and r["rvol_p"] >= rv and r["rsi14_p"] <= rsi_m and r["tb_p"] >= tb_m
                   and (pt == "ANY" or (pt == "LT500" and r["cp"] < 500) or (pt == "MID500_2000" and 500 <= r["cp"] <= 2000) or (pt == "GT2000" and r["cp"] > 2000))]
            rec(f"PO_W1_FLUSH_{i:03d}", "Panic_Flush_Snapback",
                {"iep": [g1, g2], "rvol": rv, "rsi_max": rsi_m, "price": pt, "tb": tb_m}, sub)

    elif wave_num == 2:
        # 640 strategies: Oversold / Prev-Red Rebound + Green IEP Burst
        grid = list(itertools.product(
            [(0.3, 2.0), (1.0, 3.5), (1.5, 5.0), (2.0, 6.0), (0.5, 4.0)],  # iep_up (5)
            ["RET5_M3", "RET5_M5", "RED_PREV", "RED2_STREAK"],             # oversold (4)
            [0.0, 1.3, 2.0, 3.0],                                          # rvol_min (4)
            ["ANY", "LT500", "MID500_2000", "GT2000"],                     # price (4)
            [10.0, 40.0],                                                  # tb_min (2) -> 5*4*4*4*2 = 640
        ))
        for i, ((g1, g2), ov, rv, pt, tb_m) in enumerate(grid, 1):
            sub = [r for r in dataset
                   if g1 <= r["iep_gap"] <= g2 and r["rvol_p"] >= rv and r["tb_p"] >= tb_m
                   and ((ov == "RET5_M3" and r["ret5_p"] <= -3.0) or (ov == "RET5_M5" and r["ret5_p"] <= -5.0)
                        or (ov == "RED_PREV" and r["chg_p"] <= -1.0) or (ov == "RED2_STREAK" and r["red_streak"] >= 2))
                   and (pt == "ANY" or (pt == "LT500" and r["cp"] < 500) or (pt == "MID500_2000" and 500 <= r["cp"] <= 2000) or (pt == "GT2000" and r["cp"] > 2000))]
            rec(f"PO_W2_OVERSOLD_{i:03d}", "Oversold_IEP_Burst",
                {"iep": [g1, g2], "oversold": ov, "rvol": rv, "price": pt, "tb": tb_m}, sub)

    elif wave_num == 3:
        # 640 strategies: Momentum Continuation (IBS, CMF20, OBV, Near-High) + Healthy IEP
        grid = list(itertools.product(
            [(0.2, 1.5), (0.5, 3.0), (1.0, 4.0), (2.0, 6.0), (-2.0, 0.0)],  # iep (5)
            [60, 75, 85, 92],               # ibs_min (4)
            [1.0, 2.0, 3.0, 4.0],           # rvol_min (4)
            [-1.0, 0.05],                   # cmf_min (2)
            [True, False],                  # fill_only (2)
            [10.0, 30.0],                   # tb_min (2) -> 5*4*4*2*2*2 = 640
        ))
        for i, ((g1, g2), ibs_m, rv, cmf_m, fo, tb_m) in enumerate(grid, 1):
            sub = [r for r in dataset
                   if g1 <= r["iep_gap"] <= g2 and r["ibs_p"] >= ibs_m and r["rvol_p"] >= rv
                   and r["cmf20_p"] >= cmf_m and r["tb_p"] >= tb_m and (not fo or r["fill_p"])]
            rec(f"PO_W3_MOM_{i:03d}", "Momentum_Continuation",
                {"iep": [g1, g2], "ibs": ibs_m, "rvol": rv, "cmf": cmf_m, "fill": fo, "tb": tb_m}, sub)

    elif wave_num == 4:
        # 640 strategies: Overnight Macro (SP500/IHSG) + KSEI Inst + ATR% & Tick Microstructure
        grid = list(itertools.product(
            [(-6.0, -1.5), (-3.0, -0.5), (0.5, 3.0), (2.0, 6.0)],  # iep (4)
            ["ANY", "SP_UP", "SP_DN", "IHSG_OPEN"],                # macro (4)
            ["ANY", "KSEI_POS", "KSEI_STRONG"],                    # ksei (3 -> make 4: add ABOVE_MA20)
            [0.0, 3.0, 5.0, 7.0],                                  # atr14_min (4)
            ["ANY", "TICK_SMALL", "TICK_LARGE"],                   # tick_pct (3 -> make 2: <=0.5% vs >0.5%)
            [10.0, 30.0],                                          # tb_min (2)
        ))
        # Exact 640 grid: 5 * 4 * 4 * 4 * 2 = 640
        grid = list(itertools.product(
            [(-6.0, -1.5), (-3.0, -0.5), (-1.5, 0.0), (0.5, 3.0), (2.0, 6.0)],  # iep (5)
            ["ANY", "SP_UP", "SP_DN", "IHSG_OPEN"],                              # macro (4)
            ["ANY", "KSEI_POS", "MA20_UP", "OBV_UP"],                            # inst/trend (4)
            [0.0, 3.0, 5.0, 7.5],                                                # atr14_min (4)
            [10.0, 35.0],                                                        # tb_min (2) -> 640
        ))
        for i, ((g1, g2), mac, trd, atr_m, tb_m) in enumerate(grid, 1):
            sub = [r for r in dataset
                   if g1 <= r["iep_gap"] <= g2 and r["atr14_pct"] >= atr_m and r["tb_p"] >= tb_m
                   and (mac == "ANY" or (mac == "SP_UP" and r["sp_ret"] > 0.2) or (mac == "SP_DN" and r["sp_ret"] < -0.2) or (mac == "IHSG_OPEN" and r["ihsg_reg"]))
                   and (trd == "ANY" or (trd == "KSEI_POS" and r["ksei_inst"] >= 0.3) or (trd == "MA20_UP" and r["above_ma20"]) or (trd == "OBV_UP" and r["obv_up5"]))]
            rec(f"PO_W4_MACRO_{i:03d}", "Macro_KSEI_Volatility",
                {"iep": [g1, g2], "macro": mac, "trend": trd, "atr_min": atr_m, "tb": tb_m}, sub)

    elif wave_num == 5:
        # 640 strategies: Multi-Exit (09:02 vs 09:04 vs 09:06) + Hybrid Best Patterns + Top-K Daily
        grid = list(itertools.product(
            [(-6.0, -2.0), (-4.0, -1.0), (-2.5, -0.5), (1.5, 5.0), (2.0, 6.0)],  # iep (5)
            ["ANY", "RET5_M4", "RVOL2", "ATR4"],                                 # setup (4)
            ["ANY", "LT500", "MID500_2000", "GT2000"],                           # price (4)
            ["gross902", "gross904", "gross906", "gross902"],                    # exit (4 -> use 2 exits x 2 liq x 2 top_k)
        ))
        # Clean 640 exact: 5 * 4 * 4 * 2 * 2 * 2 = 640
        grid = list(itertools.product(
            [(-6.0, -2.0), (-4.0, -1.0), (-2.5, -0.5), (1.5, 5.0), (2.0, 6.0)],  # iep (5)
            ["ANY", "RET5_M4", "RVOL2", "ATR4"],                                 # setup (4)
            ["ANY", "LT500", "MID500_2000", "GT2000"],                           # price (4)
            ["gross902", "gross904"],                                            # exit_slot (2)
            [10.0, 35.0],                                                        # tb_min (2)
            [0, 2],                                                              # top_k per day (0=all, 2=top2 by |iep_gap|) (2) -> 640
        ))
        for i, ((g1, g2), stp, pt, exk, tb_m, top_k) in enumerate(grid, 1):
            sub = [r for r in dataset
                   if g1 <= r["iep_gap"] <= g2 and r["tb_p"] >= tb_m
                   and (stp == "ANY" or (stp == "RET5_M4" and r["ret5_p"] <= -4.0) or (stp == "RVOL2" and r["rvol_p"] >= 2.0) or (stp == "ATR4" and r["atr14_pct"] >= 4.0))
                   and (pt == "ANY" or (pt == "LT500" and r["cp"] < 500) or (pt == "MID500_2000" and 500 <= r["cp"] <= 2000) or (pt == "GT2000" and r["cp"] > 2000))]
            if top_k > 0 and sub:
                by_d = defaultdict(list)
                for r in sub:
                    by_d[r["date"]].append(r)
                picked = []
                for d_k in sorted(by_d.keys()):
                    arr = sorted(by_d[d_k], key=lambda x: (abs(x["iep_gap"]), x["rvol_p"]), reverse=True)
                    picked.extend(arr[:top_k])
                sub = picked
            rec(f"PO_W5_EXIT_{i:03d}", f"MultiExit_{exk}",
                {"iep": [g1, g2], "setup": stp, "price": pt, "exit": exk, "tb": tb_m, "top_k": top_k}, sub, exit_key=exk)

    save_rows(batch)
    wf_ok = [b for b in batch if b[13] >= 1.1 and b[16] >= 1.1 and b[11] >= 5 and b[14] >= 5]
    wf_ok.sort(key=lambda x: (x[6], x[10]), reverse=True)
    print(f"Wave {wave_num} DONE: tested={tested}, saved(>15tr)={len(batch)}, WF_PASS={len(wf_ok)}")
    for b in wf_ok[:5]:
        print(f"  TOP WF: {b[0]} | N={b[4]} | WR_G={b[5]}% WR_Net40={b[6]}% PF={b[10]} Avg={b[8]:+.2f}% | IS:{b[12]}%/PF{b[13]} | OOS:{b[15]}%/PF{b[16]} | {b[3]}")

    if wave_num == 5:
        generate_hall_of_fame(n_stocks, len(dataset), all_dates)


def generate_hall_of_fame(n_stocks: int, n_obs: int, all_dates: list):
    con = db.get_conn()
    total_saved = con.execute("SELECT COUNT(*) FROM preopen_mega_results").fetchone()[0]
    wf_rows = con.execute("""
        SELECT strat_id, wave, family, all_n, wr_gross, wr_net40, wr_net60, avg_net40, cum_net40, pf_net40,
               is_n, is_wr, is_pf, oos_n, oos_wr, oos_pf, oos_avg, hit1_pct, wr_904, params_json
        FROM preopen_mega_results
        WHERE is_pf >= 1.15 AND oos_pf >= 1.15 AND is_n >= 6 AND oos_n >= 6 AND all_n >= 20
        ORDER BY wr_net40 DESC, pf_net40 DESC
        LIMIT 30
    """).fetchall()
    top_pf = con.execute("""
        SELECT strat_id, wave, family, all_n, wr_gross, wr_net40, avg_net40, pf_net40, is_wr, is_pf, oos_wr, oos_pf, params_json
        FROM preopen_mega_results
        WHERE is_pf >= 1.15 AND oos_pf >= 1.15 AND is_n >= 6 AND oos_n >= 6 AND all_n >= 20
        ORDER BY pf_net40 DESC, wr_net40 DESC
        LIMIT 15
    """).fetchall()
    con.close()

    now_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M WITA")
    lines = [
        "# Hall of Fame: 3.200 Strategi Pre-Opening (Match 08:58 WIB → Sell 09:02 WIB)",
        "",
        f"- **Tanggal Selesai:** `{now_str}`",
        f"- **Data Riil Intraday:** Bar **2-menit** Yahoo Finance untuk **`{n_stocks}` saham likuid BEI**, **`{len(all_dates)}` hari bursa** (`{all_dates[0]}` s/d `{all_dates[-1]}`), total **`{n_obs}` observasi**.",
        f"- **Total Kombinasi Diuji:** `3.200` strategi (`5` wave × `640`) | **Valid (`>=15` trade tersimpan):** `{total_saved}` | **Lolos Walk-Forward Ketat (`IS PF >= 1,15` & `OOS PF >= 1,15`, `N >= 20`):** **`{len(wf_rows)}`** (top 30 ditampilkan).",
        "",
        "## 1. Top 20 Juara Walk-Forward Berdasarkan Akurasi Bersih (Fee 0,40%)",
        "",
        "| # | ID | Wave | Family | Trade | WR Gross | **WR Net (-0,4%)** | WR (-0,6%) | Avg Net | PF | IS WR/PF | OOS WR/PF | Parameter |",
        "|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for idx, r in enumerate(wf_rows[:20], 1):
        lines.append(
            f"| {idx} | `{r[0]}` | W{r[1]} | {r[2]} | {r[3]} | {r[4]:.1f}% | **{r[5]:.1f}%** | {r[6]:.1f}% | "
            f"{r[7]:+.2f}% | **{r[9]:.2f}** | {r[11]:.1f}%/{r[12]:.2f} | {r[14]:.1f}%/{r[15]:.2f} | `{r[19]}` |"
        )

    lines += [
        "",
        "## 2. Top 10 Juara Walk-Forward Berdasarkan Profit Factor Tertinggi",
        "",
        "| # | ID | Family | Trade | WR Net | Avg Net | **PF** | IS WR/PF | OOS WR/PF | Parameter |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for idx, r in enumerate(top_pf[:10], 1):
        lines.append(
            f"| {idx} | `{r[0]}` | {r[2]} | {r[3]} | {r[5]:.1f}% | {r[6]:+.2f}% | **{r[7]:.2f}** | {r[8]:.1f}%/{r[9]:.2f} | {r[10]:.1f}%/{r[11]:.2f} | `{r[12]}` |"
        )

    md_path = os.path.join(REPORTS_DIR, "preopen_mega_3200_hall_of_fame.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    con = db.get_conn()
    con.execute("""
        INSERT OR REPLACE INTO backtest_experiments (exp_id, title, created_at, summary_json, md_path)
        VALUES (?, ?, ?, ?, ?)
    """, (
        "preopen_mega_3200_hall_of_fame",
        "Mega 3,200 Strategi Pre-Opening Match 08:58 -> Sell 09:02 WIB",
        now_str,
        json.dumps({"stocks": n_stocks, "obs": n_obs, "total_saved": total_saved, "wf_top10": [dict(r) for r in wf_rows[:10]]}),
        md_path,
    ))
    con.commit()
    con.close()
    print(f"Hall of Fame saved -> {md_path} & quant_100.db!")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", type=int, required=True, choices=[1, 2, 3, 4, 5])
    args = ap.parse_args()
    run_wave(args.wave)
