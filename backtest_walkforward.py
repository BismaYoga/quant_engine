#!/usr/bin/env python3
"""
quant_engine/backtest_walkforward.py — Strict Zero-Lookahead Walk-Forward Backtest
Simulasi hari demi hari dari 1 Oktober 2026 sampai 2 Desember 2026:
  - Pada tanggal T, hanya memakai data <= T (100% bebas lookahead bias).
  - Menjalankan seluruh 100 metode untuk memilih Top 5 per metode.
  - Mengungkap tanggal T+1 untuk mengukur:
      (1) Open Return (Pre-Opening Gap: Open[T+1] vs Close[T])
      (2) High Return (Max Intraday Upside: High[T+1] vs Close[T])
      (3) Close Return (Full Day: Close[T+1] vs Close[T])
  - Method #100 (Adaptive Champion) hanya belajar dari evaluasi hari < T (strict causal).
"""

import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_976.json")
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import macro as macro_mod
import methods_100 as m100
import runner as runner_mod

WITA = timezone(timedelta(hours=8))


def ts_to_date(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=WITA).strftime("%Y-%m-%d")


def fetch_all_history(max_stocks: int = 1000, force_refresh: bool = False) -> dict:
    if not force_refresh and os.path.exists(CACHE_PATH):
        age = time.time() - os.path.getmtime(CACHE_PATH)
        if age < 6 * 3600:
            print(f"[Cache] Loading historical OHLCV from {CACHE_PATH}", flush=True)
            return json.load(open(CACHE_PATH, encoding="utf-8"))

    emitens = json.load(open(m100.EMITENS_PATH, encoding="utf-8"))
    pe_pbv = json.load(open(m100.PE_PBV_PATH, encoding="utf-8"))
    universe = emitens[:max_stocks]
    print(f"[Fetch] Downloading 9mo daily OHLCV for ALL {len(universe)} BEI stocks + {len(macro_mod.MACRO_SYMBOLS)} global macro...", flush=True)

    stocks_data = {}
    done_cnt = 0
    def _fetch_stock(em):
        tk = em["ticker"].upper().strip()
        time.sleep(0.22)
        res = m100.fetch_yahoo(f"{tk}.JK", "9mo", "1d")
        bars, _ = m100.parse_bars(res)
        if len(bars) < 60:
            return None
        by_d = {}
        for b in bars:
            dstr = ts_to_date(b["t"])
            b["date"] = dstr
            by_d[dstr] = b
        ordered = [by_d[d] for d in sorted(by_d.keys())]
        return tk, {"emiten": em, "bars": ordered}

    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(_fetch_stock, em) for em in universe]
        for f in as_completed(futs):
            done_cnt += 1
            r = f.result()
            if r:
                stocks_data[r[0]] = r[1]
            if done_cnt % 150 == 0 or done_cnt == len(universe):
                print(f"  [Fetch] {done_cnt}/{len(universe)} fetched ({len(stocks_data)} valid)...", flush=True)

    macro_data = {}
    def _fetch_macro(name, sym):
        time.sleep(0.1)
        res = m100.fetch_yahoo(sym, "9mo", "1d")
        bars, _ = m100.parse_bars(res)
        by_d = {}
        for b in bars:
            dstr = ts_to_date(b["t"])
            by_d[dstr] = b["c"]
        return name, by_d

    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(_fetch_macro, n, sym) for n, sym in macro_mod.MACRO_SYMBOLS.items()]
        for f in as_completed(futs):
            n, by_d = f.result()
            if by_d:
                macro_data[n] = by_d

    payload = {"stocks": stocks_data, "macro": macro_data, "pe_pbv": pe_pbv}
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    print(f"[Fetch] Saved {len(stocks_data)} stocks + {len(macro_data)} macro series to cache.", flush=True)
    return payload


def build_macro_asof(macro_hist: dict, asof_date: str) -> dict:
    def get_ret(name: str):
        series = macro_hist.get(name, {})
        dates = [d for d in sorted(series.keys()) if d <= asof_date]
        if len(dates) < 2:
            return 0.0, 0.0, 18.0
        c_now = series[dates[-1]]
        c_prev = series[dates[-2]]
        c_5 = series[dates[-6]] if len(dates) >= 6 else series[dates[0]]
        chg = (c_now - c_prev) / max(1e-6, c_prev) * 100.0
        ret5 = (c_now - c_5) / max(1e-6, c_5) * 100.0
        return chg, ret5, c_now

    sp_c, _, _ = get_ret("SP500")
    nq_c, _, _ = get_ret("NASDAQ")
    dw_c, _, _ = get_ret("DOW")
    _, _, vix_p = get_ret("VIX")
    nk_c, _, _ = get_ret("NIKKEI")
    hs_c, _, _ = get_ret("HSI")
    ks_c, _, _ = get_ret("KOSPI")
    wt_c, _, _ = get_ret("WTI_OIL")
    br_c, _, _ = get_ret("BRENT_OIL")
    gd_c, _, _ = get_ret("GOLD")
    cp_c, _, _ = get_ret("COPPER")
    fx_c, _, _ = get_ret("USDIDR")
    ih_c, ih_5, _ = get_ret("IHSG")

    us_s = (sp_c + nq_c + dw_c) / 3.0 * 25.0
    vix_s = (18.0 - vix_p) * 3.0
    asia_s = (nk_c + hs_c + ks_c) / 3.0 * 25.0
    oil_s = (wt_c + br_c) / 2.0 * 20.0
    met_s = (gd_c + cp_c) / 2.0 * 20.0
    fx_s = -fx_c * 35.0
    glob = max(-100.0, min(100.0, us_s * 0.45 + asia_s * 0.30 + vix_s * 0.25))
    dom = max(-100.0, min(100.0, ih_c * 25.0 + fx_s * 0.4))
    return {
        "scores": {
            "us_score": us_s, "vix_score": vix_s, "asia_score": asia_s,
            "oil_score": oil_s, "metal_score": met_s, "fx_score": fx_s,
            "global_risk_on": glob, "domestic_score": dom,
            "ihsg_chg": ih_c, "ihsg_5d": ih_5,
        }
    }


def score_100_daily_asof(tk: str, em: dict, dbars: list, pe_pbv: dict, macro: dict, adaptive_weights: dict, sec_avg_map: dict):
    """Strict causal 100-method scorer using ONLY bars <= T (zero lookahead)."""
    if len(dbars) < 55:
        return None
    last = dbars[-1]
    prev = dbars[-2]
    price = last["c"]
    prev_c = prev["c"]
    if price < 50 or prev_c <= 0:
        return None
    chg = (price - prev_c) / prev_c * 100.0
    turnover_b = (price * last["v"]) / 1e9
    if turnover_b < 2.0:
        return None

    dc = [b["c"] for b in dbars]
    dv = [b["v"] for b in dbars]
    hod, lod = last["h"], last["l"]
    day_rng = max(1e-6, hod - lod)
    ibs = (price - lod) / day_rng * 100.0
    dist_hod = (hod - price) / max(1e-6, hod) * 100.0
    typical = (hod + lod + price) / 3.0
    above_vwap_proxy = (price - typical) / max(1e-6, typical) * 100.0

    # Moving averages
    de5 = m100.ema_series(dc, 5)
    de9 = m100.ema_series(dc, 9)
    de15 = m100.ema_series(dc, 15)
    de20 = m100.ema_series(dc, 20)
    sma20 = m100.sma(dc, 20)
    sma50 = m100.sma(dc, 50)
    sma100 = m100.sma(dc, min(100, len(dc)))
    d_atr = m100.calc_atr(dbars, 14)
    d_atr_pct = (d_atr / price * 100.0) if price > 0 else 2.0
    adx14, pdi14, mdi14 = m100.calc_adx_di(dbars, 14)

    # Ichimoku
    tenkan = (max(b["h"] for b in dbars[-9:]) + min(b["l"] for b in dbars[-9:])) / 2.0
    kijun = (max(b["h"] for b in dbars[-26:]) + min(b["l"] for b in dbars[-26:])) / 2.0
    span_a = (tenkan + kijun) / 2.0
    span_b = (max(b["h"] for b in dbars[-52:]) + min(b["l"] for b in dbars[-52:])) / 2.0
    kumo_top = max(span_a, span_b)

    # Aroon & Vortex
    win25 = dbars[-25:]
    hi_i = max(range(len(win25)), key=lambda i: win25[i]["h"])
    lo_i = min(range(len(win25)), key=lambda i: win25[i]["l"])
    aroon_osc = ((hi_i - lo_i) / 24.0) * 100.0
    vmp = sum(abs(dbars[i]["h"] - dbars[i - 1]["l"]) for i in range(len(dbars) - 14, len(dbars)))
    vmm = sum(abs(dbars[i]["l"] - dbars[i - 1]["h"]) for i in range(len(dbars) - 14, len(dbars)))
    vortex_diff = (vmp - vmm) / max(1e-6, vmp + vmm) * 100.0

    # Oscillators
    rsi14 = m100.calc_rsi(dc, 14)
    rsi7 = m100.calc_rsi(dc, 7)
    rsi2 = m100.calc_rsi(dc, 2)
    stk, std = m100.calc_stoch(dbars, 14, 3)
    rsi_hist = [m100.calc_rsi(dc[:i], 14) for i in range(len(dc) - 14, len(dc) + 1)]
    srsi = ((rsi_hist[-1] - min(rsi_hist)) / max(1e-6, max(rsi_hist) - min(rsi_hist)) * 100.0)
    hh14, ll14 = max(b["h"] for b in dbars[-14:]), min(b["l"] for b in dbars[-14:])
    will_r = ((hh14 - price) / max(1e-6, hh14 - ll14) * -100.0)
    tps20 = [(b["h"] + b["l"] + b["c"]) / 3.0 for b in dbars[-20:]]
    tp_m = sum(tps20) / 20.0
    md20 = sum(abs(x - tp_m) for x in tps20) / 20.0
    cci20 = (tps20[-1] - tp_m) / (0.015 * md20) if md20 > 0 else 0.0
    roc3 = (price - dc[-4]) / max(1e-6, dc[-4]) * 100.0
    roc5 = (price - dc[-6]) / max(1e-6, dc[-6]) * 100.0
    roc20 = (price - dc[-21]) / max(1e-6, dc[-21]) * 100.0
    mids = [(b["h"] + b["l"]) / 2.0 for b in dbars]
    ao = (m100.sma(mids, 5) - m100.sma(mids, 34)) / max(1e-6, price) * 100.0
    _, _, d_mh, d_mhp = m100.calc_macd(dc)

    # Volume & Money Flow
    avg_dv20 = sum(dv[-21:-1]) / 20.0
    avg_dv5 = sum(dv[-6:-1]) / 5.0
    rvol = last["v"] / max(1.0, avg_dv20)
    vol_accel5 = last["v"] / max(1.0, avg_dv5)

    obv, ad, vpt = [0.0], [0.0], [0.0]
    for i in range(1, len(dbars)):
        obv.append(obv[-1] + (dbars[i]["v"] if dbars[i]["c"] > dbars[i - 1]["c"] else -dbars[i]["v"] if dbars[i]["c"] < dbars[i - 1]["c"] else 0.0))
        ri = dbars[i]["h"] - dbars[i]["l"]
        mfm = ((dbars[i]["c"] - dbars[i]["l"]) - (dbars[i]["h"] - dbars[i]["c"])) / ri if ri > 0 else 0.0
        ad.append(ad[-1] + mfm * dbars[i]["v"])
        vpt.append(vpt[-1] + dbars[i]["v"] * ((dbars[i]["c"] - dbars[i - 1]["c"]) / max(1e-6, dbars[i - 1]["c"])))
    cmf_num = sum((((b["c"] - b["l"]) - (b["h"] - b["c"])) / max(1e-6, b["h"] - b["l"])) * b["v"] for b in dbars[-20:])
    cmf_den = sum(b["v"] for b in dbars[-20:])
    cmf20 = cmf_num / max(1.0, cmf_den)
    pmf = sum(((dbars[i]["h"] + dbars[i]["l"] + dbars[i]["c"]) / 3.0) * dbars[i]["v"] for i in range(len(dbars) - 14, len(dbars)) if dbars[i]["c"] >= dbars[i - 1]["c"])
    nmf = sum(((dbars[i]["h"] + dbars[i]["l"] + dbars[i]["c"]) / 3.0) * dbars[i]["v"] for i in range(len(dbars) - 14, len(dbars)) if dbars[i]["c"] < dbars[i - 1]["c"])
    mfi14 = 100.0 if nmf == 0 else 100.0 - (100.0 / (1.0 + pmf / nmf))
    force_idx = (price - prev_c) * last["v"] / max(1.0, price * avg_dv20)
    down_v10 = [dbars[i]["v"] for i in range(len(dbars) - 11, len(dbars) - 1) if dbars[i]["c"] < dbars[i - 1]["c"]]
    pp_ratio = (last["v"] / max(1.0, max(down_v10) if down_v10 else avg_dv20)) if chg > 0 else 0.0

    # Breakout & Quant stats
    h20 = max(b["h"] for b in dbars[-21:-1])
    h55 = max(b["h"] for b in dbars[-56:-1]) if len(dbars) >= 56 else h20
    h120 = max(b["h"] for b in dbars)
    bb_std = math.sqrt(sum((x - sma20) ** 2 for x in dc[-20:]) / 20.0)
    bb_pct_b = (price - (sma20 - 2 * bb_std)) / max(1e-6, 4 * bb_std)
    bb_w = (4 * bb_std) / max(1e-6, sma20)
    prev_std = math.sqrt(sum((x - m100.sma(dc[:-10], 20)) ** 2 for x in dc[-30:-10]) / 20.0) if len(dc) >= 35 else bb_std
    vcp = prev_std / max(1e-6, bb_std)

    rets20 = [(dc[i] - dc[i - 1]) / max(1e-6, dc[i - 1]) for i in range(len(dc) - 20, len(dc))]
    mr20 = sum(rets20) / len(rets20)
    sr20 = math.sqrt(sum((r - mr20) ** 2 for r in rets20) / len(rets20))
    dn20 = [r for r in rets20 if r < 0]
    ds20 = math.sqrt(sum(r * r for r in dn20) / max(1, len(dn20)))
    sharpe20 = (mr20 / max(1e-6, sr20)) * math.sqrt(252)
    sortino20 = (mr20 / max(1e-6, ds20)) * math.sqrt(252)
    z20 = (price - sma20) / max(1e-6, bb_std)
    hurst = m100.calc_hurst(dc[-40:])
    skew20 = sum(((r - mr20) / max(1e-6, sr20)) ** 3 for r in rets20) / len(rets20)

    ms = macro["scores"]
    sec = em.get("sector", "")
    val = pe_pbv.get(tk, {})
    pe, pbv, pe_mean = val.get("pe"), val.get("pbv"), val.get("peMean")
    clamp = m100.clamp

    # 100 exact method IDs matching methods_100.py
    s = {}
    s["001_Intraday_VWAP_Control"] = clamp(50 + above_vwap_proxy * 25)
    s["002_VWAP_Sweet_Band"] = clamp(100 - abs(above_vwap_proxy - 0.8) * 35) if above_vwap_proxy > 0 else 15.0
    s["003_Anchored_VWAP_S2"] = clamp(50 + ((price - last["o"]) / max(1e-6, last["o"]) * 100.0) * 15)
    s["004_ORB_15m_Breakout"] = clamp(50 + ((price - prev["h"]) / max(1e-6, prev["h"]) * 100.0) * 15)
    s["005_ORB_30m_Breakout"] = clamp(50 + ((price - max(prev["h"], dbars[-3]["h"])) / max(1e-6, prev["h"]) * 100.0) * 15)
    s["006_S2_Volume_Accel"] = clamp(vol_accel5 * 30)
    green_5d = sum(b["v"] for b in dbars[-5:] if b["c"] >= b["o"]) / max(1.0, sum(b["v"] for b in dbars[-5:])) * 100.0
    s["007_Intraday_BuyVol_Ratio"] = clamp(green_5d)
    s["008_Intraday_IBS_Strength"] = clamp(ibs)
    s["009_HOD_Proximity_Squeeze"] = clamp(100 - dist_hod * 20)
    s["010_Last30m_Closing_Drive"] = clamp(50 + chg * 10 + (15 if last["l"] >= prev["l"] else -10))

    s["011_5m_EMA9_EMA21"] = clamp(50 + ((de5[-1] - de15[-1]) / max(1e-6, price) * 100.0) * 20)
    s["012_15m_EMA9_EMA21"] = clamp(50 + ((de9[-1] - de20[-1]) / max(1e-6, price) * 100.0) * 18)
    s["013_1H_EMA_Trend"] = clamp(50 + ((price - de9[-1]) / max(1e-6, price) * 100.0) * 16)
    s["014_5m_RSI_SweetSpot"] = clamp(100 - abs(rsi7 - 62) * 2.3)
    s["015_15m_RSI_Momentum"] = clamp(100 - abs(rsi14 - 62) * 2.5)
    s["016_5m_MACD_Accel"] = clamp(50 + roc3 * 8 + (15 if d_mh > d_mhp else -10))
    s["017_15m_MACD_Bullish"] = clamp(50 + (d_mh / max(1e-6, price) * 1000) * 10 + (15 if d_mh > 0 else -10))
    s["018_5m_Supertrend_Bull"] = 85.0 if price > ((hod + lod) / 2.0 - 2.0 * d_atr) and price >= prev["c"] else 25.0
    s["019_15m_ADX_BullTrend"] = clamp(adx14 * 1.8 + (25 if pdi14 > mdi14 else -25))
    h5 = max(b["h"] for b in dbars[-6:-1])
    s["020_1H_Breakout_Prox"] = clamp(100 - ((h5 - price) / max(1e-6, h5) * 100.0) * 15)

    s["021_Daily_EMA9_SMA20"] = clamp(50 + ((de9[-1] - sma20) / max(1e-6, sma20) * 100.0) * 12)
    s["022_Daily_Price_SMA50"] = clamp(50 + ((price - sma50) / max(1e-6, sma50) * 100.0) * 5)
    s["023_Daily_Price_SMA100"] = clamp(50 + ((price - sma100) / max(1e-6, sma100) * 100.0) * 3.5)
    s["024_Ichimoku_Tenkan_Kijun"] = clamp(50 + ((tenkan - kijun) / max(1e-6, kijun) * 100.0) * 10)
    s["025_Ichimoku_Above_Kumo"] = clamp(50 + ((price - kumo_top) / max(1e-6, kumo_top) * 100.0) * 6)
    s["026_Daily_Supertrend"] = clamp(50 + ((price - ((hod + lod) / 2.0 - 2.5 * d_atr)) / max(1e-6, d_atr)) * 12)
    s["027_Parabolic_SAR_Proxy"] = clamp(50 + ((price - min(b["l"] for b in dbars[-5:])) / max(1e-6, d_atr)) * 15)
    s["028_LinReg20_Slope"] = clamp(50 + m100.calc_linreg_slope(dc[-20:]) * 60)
    s["029_Aroon_Oscillator"] = clamp(50 + aroon_osc * 0.5)
    s["030_Vortex_Bullish"] = clamp(50 + vortex_diff * 2.5)

    s["031_Wilder_RSI14_Sweet"] = clamp(100 - abs(rsi14 - 60) * 2.5)
    s["032_Connors_RSI2_DipBuy"] = clamp((100 - rsi2) * 0.8 + (20 if price > sma50 else 0)) if chg > -2 else 20.0
    s["033_Stochastic_Bullish"] = clamp(stk * 0.7 + (20 if stk > std else -10))
    s["034_StochRSI_Momentum"] = clamp(srsi * 0.8 + 10)
    s["035_WilliamsR_Power"] = clamp(100 + will_r)
    s["036_CCI20_Bullish"] = clamp(100 - abs(cci20 - 100) * 0.5)
    s["037_ROC5_Momentum"] = clamp(50 + roc5 * 4.0)
    s["038_ROC20_Momentum"] = clamp(50 + roc20 * 2.5)
    s["039_Awesome_Oscillator"] = clamp(50 + ao * 12)
    s["040_MACD_Hist_Expanding"] = clamp(50 + (d_mh / max(1e-6, price) * 1000) * 8 + (18 if d_mh > d_mhp else -12))

    s["041_Daily_RVOL"] = clamp(rvol * 35)
    obv_ma10 = m100.sma(obv, 10) or 1.0
    s["042_OBV_Breakout"] = clamp(50 + ((obv[-1] - obv_ma10) / max(1.0, abs(obv_ma10))) * 100)
    s["043_CMF20_SmartMoney"] = clamp(50 + cmf20 * 180)
    s["044_MFI14_Inflow"] = clamp(100 - abs(mfi14 - 65) * 2.2)
    s["045_AD_Line_Slope5D"] = clamp(50 + ((ad[-1] - ad[-6]) / max(1.0, avg_dv20 * 5)) * 80)
    s["046_VPT_Slope5D"] = clamp(50 + ((vpt[-1] - vpt[-6]) / max(1.0, avg_dv20 * 0.2)) * 40)
    s["047_Elder_Force_Index"] = clamp(50 + force_idx * 400)
    emv_v = (((hod + lod) - (prev["h"] + prev["l"])) / 2.0) / max(1e-6, d_atr)
    s["048_Ease_Of_Movement"] = clamp(50 + emv_v * 25)
    s["049_Klinger_Proxy"] = clamp(50 + (rvol - 1.0) * 20 + (20 if chg > 0 else -20))
    s["050_Liquidity_InstGrade"] = clamp(math.log10(max(1.0, turnover_b)) * 45)

    s["051_Donchian_20D_Breakout"] = clamp(50 + ((price - h20) / max(1e-6, h20) * 100.0) * 12)
    s["052_Turtle_55D_Breakout"] = clamp(50 + ((price - h55) / max(1e-6, h55) * 100.0) * 8)
    s["053_Minervini_VCP"] = clamp(vcp * 40 + (25 if price > sma50 and chg > 0 else 0))
    ranges7 = [b["h"] - b["l"] for b in dbars[-8:-1]]
    nr7_r = (sum(ranges7) / len(ranges7)) / max(1e-6, ranges7[-1])
    s["054_NR7_Breakout"] = clamp(nr7_r * 35 + (25 if chg > 1.0 else 0))
    ins = prev["h"] < dbars[-3]["h"] and prev["l"] > dbars[-3]["l"]
    s["055_InsideBar_Breakout"] = 90.0 if (ins and price > prev["h"]) else clamp(45 + chg * 3)
    s["056_Marubozu_Engulfing"] = clamp(ibs * 0.6 + (35 if price > last["o"] and price > prev["h"] else 10))
    lw = (min(last["o"], price) - lod) / day_rng * 100.0
    s["057_Hammer_PinBar_Reversal"] = clamp(lw * 0.9 + (25 if chg > 0 else 0))
    s["058_HH_HL_Structure"] = 85.0 if (hod > prev["h"] and lod >= prev["l"]) else 35.0
    gap = (last["o"] - prev_c) / prev_c * 100.0
    s["059_GapUp_Hold"] = clamp(50 + gap * 15 + (20 if price >= last["o"] else -15))
    s["060_ONeil_Pocket_Pivot"] = clamp(pp_ratio * 38)

    s["061_BB_Squeeze_Expansion"] = clamp((1.0 / max(0.03, bb_w)) * 8 + (25 if price > sma20 else -15))
    s["062_Keltner_Breakout"] = clamp(50 + ((price - (de20[-1] + d_atr)) / max(1e-6, d_atr)) * 25)
    s["063_Bollinger_PctB"] = clamp(bb_pct_b * 85) if bb_pct_b <= 1.15 else clamp(100 - (bb_pct_b - 1.15) * 60)
    s["064_ATR_Sweet_Spot"] = clamp(100 - abs(d_atr_pct - 3.5) * 18)
    s["065_Return_ZScore_20D"] = clamp(50 + z20 * 22) if z20 <= 2.5 else 40.0
    s["066_Hurst_Trending"] = clamp((hurst - 0.35) * 160)
    s["067_Sharpe_20D"] = clamp(50 + sharpe20 * 12)
    s["068_Sortino_20D"] = clamp(50 + sortino20 * 10)
    s["069_VolAdj_Momentum"] = clamp(50 + (roc5 / max(0.5, d_atr_pct)) * 18)
    s["070_Positive_Skewness"] = clamp(50 + skew20 * 25)

    s["071_WallStreet_Overnight"] = clamp(50 + ms["us_score"] * 0.5 + chg * 4)
    s["072_Global_VIX_RiskOn"] = clamp(50 + ms["vix_score"] + (15 if chg > 0 else -10))
    s["073_Asia_Morning_Flow"] = clamp(50 + ms["asia_score"] * 0.5 + chg * 4)
    fx_sens = ms["fx_score"] if tk in m100.BANK_TICKERS else (-ms["fx_score"] * 0.5 if tk in (m100.COAL_TICKERS | m100.CPO_TICKERS | m100.METAL_TICKERS) else ms["fx_score"] * 0.3)
    s["074_USDIDR_FX_Alignment"] = clamp(50 + fx_sens + chg * 3)
    s["075_Oil_Commodity_Proxy"] = clamp(60 + ms["oil_score"] * 0.8 + chg * 5) if tk in m100.OIL_TICKERS else 40.0
    s["076_Metal_Gold_Proxy"] = clamp(60 + ms["metal_score"] * 0.8 + chg * 5) if tk in m100.METAL_TICKERS else 40.0
    s["077_Coal_Energy_Leader"] = clamp(60 + roc5 * 3 + chg * 5) if tk in m100.COAL_TICKERS else 40.0
    s["078_CPO_Agri_Proxy"] = clamp(60 + roc5 * 3 + chg * 5) if tk in m100.CPO_TICKERS else 40.0
    s["079_Global_Macro_Regime"] = clamp(50 + ms["global_risk_on"] * 0.4 + (chg - ms["ihsg_chg"]) * 8)
    sec_avg = sec_avg_map.get(sec, 0.0)
    s["080_Sector_Rotation_Leader"] = clamp(50 + sec_avg * 10 + (chg - sec_avg) * 8)

    s["081_Domestic_IHSG_Macro"] = clamp(50 + ms["domestic_score"] * 0.3 + (chg - ms["ihsg_chg"]) * 10)
    s["082_News_Catalyst_Proxy"] = clamp(40 + rvol * 18 + max(0, chg) * 5)
    s["083_CorpAction_Quality"] = clamp(55 + (20 if tk in (m100.BANK_TICKERS | m100.COAL_TICKERS | m100.CPO_TICKERS) else 0) + (15 if turnover_b >= 20 else 0))
    s["084_Anti_ARA_Risk_Filter"] = clamp(95 - abs(chg - 4.0) * 7) if 0.5 <= chg <= 14.0 else 20.0
    s["085_Valuation_PE_Score"] = clamp(100 - pe * 3.0) if (isinstance(pe, (int, float)) and 0 < pe <= 30) else 35.0
    s["086_PE_vs_HistoricalMean"] = clamp(50 + ((pe_mean - pe) / max(1.0, pe_mean) * 100.0)) if (isinstance(pe, (int, float)) and isinstance(pe_mean, (int, float)) and pe > 0 and pe_mean > 0) else 45.0
    s["087_PBV_Discount"] = clamp(100 - pbv * 20) if (isinstance(pbv, (int, float)) and 0 < pbv <= 4.5) else 45.0
    s["088_52W_High_Proximity"] = clamp(100 - ((h120 - price) / max(1e-6, h120) * 100.0) * 2.5)
    s["089_Alpha_vs_IHSG_Today"] = clamp(50 + (chg - ms["ihsg_chg"]) * 10)
    s["090_Mansfield_RS_5D"] = clamp(50 + (roc5 - ms["ihsg_5d"]) * 6)

    s["091_Combo_PreOpen_Overnight"] = (s["008_Intraday_IBS_Strength"] * 0.3 + s["071_WallStreet_Overnight"] * 0.25 + s["089_Alpha_vs_IHSG_Today"] * 0.25 + s["041_Daily_RVOL"] * 0.2)
    s["092_Combo_Midday_ORB_Flow"] = (s["005_ORB_30m_Breakout"] * 0.3 + s["007_Intraday_BuyVol_Ratio"] * 0.25 + s["012_15m_EMA9_EMA21"] * 0.25 + s["043_CMF20_SmartMoney"] * 0.2)
    s["093_Combo_Closing_Sniper"] = (s["001_Intraday_VWAP_Control"] * 0.25 + s["006_S2_Volume_Accel"] * 0.25 + s["009_HOD_Proximity_Squeeze"] * 0.25 + s["010_Last30m_Closing_Drive"] * 0.25)
    s["094_Combo_Minervini_SEPA"] = (s["053_Minervini_VCP"] * 0.3 + s["060_ONeil_Pocket_Pivot"] * 0.3 + s["022_Daily_Price_SMA50"] * 0.2 + s["090_Mansfield_RS_5D"] * 0.2)
    s["095_Combo_Turtle_SmartMoney"] = (s["051_Donchian_20D_Breakout"] * 0.3 + s["043_CMF20_SmartMoney"] * 0.25 + s["041_Daily_RVOL"] * 0.25 + s["042_OBV_Breakout"] * 0.2)
    s["096_Combo_GARP_Momentum"] = (s["085_Valuation_PE_Score"] * 0.3 + s["031_Wilder_RSI14_Sweet"] * 0.25 + s["040_MACD_Hist_Expanding"] * 0.25 + s["050_Liquidity_InstGrade"] * 0.2)
    s["097_Combo_HighSharpe_Trend"] = (s["067_Sharpe_20D"] * 0.3 + s["066_Hurst_Trending"] * 0.25 + s["025_Ichimoku_Above_Kumo"] * 0.25 + s["068_Sortino_20D"] * 0.2)
    s["098_Combo_Pullback_Uptrend"] = (s["032_Connors_RSI2_DipBuy"] * 0.35 + s["022_Daily_Price_SMA50"] * 0.25 + s["057_Hammer_PinBar_Reversal"] * 0.2 + s["084_Anti_ARA_Risk_Filter"] * 0.2)

    base_keys = sorted(s.keys())
    s["099_Consensus_All_98"] = sum(s[k] for k in base_keys) / len(base_keys)
    if adaptive_weights:
        ws = sum(adaptive_weights.get(k, 1.0) for k in base_keys)
        s["100_Adaptive_Slot_Champion"] = sum(s[k] * adaptive_weights.get(k, 1.0) for k in base_keys) / max(1e-6, ws)
    else:
        s["100_Adaptive_Slot_Champion"] = s["099_Consensus_All_98"]

    return {"ticker": tk, "price": price, "turnover_b": turnover_b, "scores": s}


def run_walkforward(start_date: str = "2026-10-01", end_date: str = "2026-12-02", max_stocks: int = 1000):
    data = fetch_all_history(max_stocks=max_stocks)
    stocks = data["stocks"]
    macro_hist = data["macro"]
    pe_pbv = data["pe_pbv"]

    # Build sorted trading dates from IHSG
    all_dates = sorted(d for d in macro_hist.get("IHSG", {}).keys() if start_date <= d <= end_date)
    print(f"[Walk-Forward] Testing {len(all_dates)-1} sequential trading-day pairs from {all_dates[0]} to {all_dates[-1]} across {len(stocks)} stocks...", flush=True)

    # Pre-index each stock's bars by date
    stock_date_idx = {}
    for tk, info in stocks.items():
        stock_date_idx[tk] = {b["date"]: idx for idx, b in enumerate(info["bars"])}

    # Accumulators per method: open_rets, high_rets, close_rets, wins
    stats = {}
    causal_weights = {}

    for day_i in range(len(all_dates) - 1):
        d_today = all_dates[day_i]
        d_next = all_dates[day_i + 1]
        macro_today = build_macro_asof(macro_hist, d_today)

        # Compute causal sector avg chg on d_today
        sec_chgs = {}
        for tk, info in stocks.items():
            idx = stock_date_idx[tk].get(d_today)
            if idx and idx >= 1:
                b0, b1 = info["bars"][idx - 1], info["bars"][idx]
                if b0["c"] > 0:
                    sec_chgs.setdefault(info["emiten"].get("sector", ""), []).append((b1["c"] - b0["c"]) / b0["c"] * 100.0)
        sec_avg = {k: sum(v) / len(v) for k, v in sec_chgs.items() if v}

        # Score all stocks strictly as of d_today
        scored = []
        for tk, info in stocks.items():
            idx = stock_date_idx[tk].get(d_today)
            idx_next = stock_date_idx[tk].get(d_next)
            if idx is None or idx_next is None or idx < 55:
                continue
            slice_bars = info["bars"][:idx + 1]  # STRICT <= d_today
            res = score_100_daily_asof(tk, info["emiten"], slice_bars, pe_pbv, macro_today, causal_weights, sec_avg)
            if res:
                b_next = info["bars"][idx_next]
                res["next_open"] = b_next["o"]
                res["next_high"] = b_next["h"]
                res["next_close"] = b_next["c"]
                scored.append(res)

        if len(scored) < 10:
            continue

        method_ids = sorted(scored[0]["scores"].keys())
        for mid in method_ids:
            ranked = sorted(scored, key=lambda x: (x["scores"][mid], x["turnover_b"]), reverse=True)[:5]
            st = stats.setdefault(mid, {"days": 0, "picks": 0, "open_wins": 0, "high_wins": 0, "close_wins": 0, "open_rets": [], "high_rets": [], "close_rets": []})
            st["days"] += 1
            for r in ranked:
                ep = r["price"]
                ro = (r["next_open"] - ep) / ep * 100.0
                rh = (r["next_high"] - ep) / ep * 100.0
                rc = (r["next_close"] - ep) / ep * 100.0
                st["picks"] += 1
                if ro > 0: st["open_wins"] += 1
                if rh >= 1.0: st["high_wins"] += 1  # >= +1% intraday target hit
                if rc > 0: st["close_wins"] += 1
                st["open_rets"].append(ro)
                st["high_rets"].append(rh)
                st["close_rets"].append(rc)

        # Update causal weights strictly from past days <= d_today for tomorrow's Adaptive Champion (#100)
        if day_i >= 4:
            ranked_m = sorted(
                [(mid, sum(st["close_rets"][-50:]) / max(1, len(st["close_rets"][-50:]))) for mid, st in stats.items() if mid < "099"],
                key=lambda x: x[1], reverse=True
            )
            causal_weights = {}
            for rk, (mid, avg_r) in enumerate(ranked_m):
                causal_weights[mid] = 2.5 if (rk < 10 and avg_r > 0) else (1.0 if avg_r >= 0 else 0.4)

    # Summarize all 100 methods
    summary = []
    for mid, st in stats.items():
        n = max(1, st["picks"])
        summary.append({
            "method_id": mid,
            "days": st["days"],
            "picks": n,
            "open_wr": round(st["open_wins"] / n * 100.0, 1),
            "open_avg": round(sum(st["open_rets"]) / n, 3),
            "high_1pct_wr": round(st["high_wins"] / n * 100.0, 1),
            "high_avg": round(sum(st["high_rets"]) / n, 3),
            "close_wr": round(st["close_wins"] / n * 100.0, 1),
            "close_avg": round(sum(st["close_rets"]) / n, 3),
            "cum_close_pct": round(sum(st["close_rets"]) / 5.0, 2),  # equal-weight portfolio sum
        })

    by_close = sorted(summary, key=lambda x: (x["close_avg"], x["close_wr"]), reverse=True)
    by_open = sorted(summary, key=lambda x: (x["open_avg"], x["open_wr"]), reverse=True)
    by_high = sorted(summary, key=lambda x: (x["high_avg"], x["high_1pct_wr"]), reverse=True)

    out_json = os.path.join(REPORTS_DIR, "walkforward_round1_oct_dec_2026.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"period": f"{all_dates[0]} -> {all_dates[-1]}", "days": len(all_dates) - 1, "stocks": len(stocks), "by_close": by_close, "by_open": by_open, "by_high": by_high}, f, indent=2)

    print(f"\n=== WALK-FORWARD ROUND 1 ({all_dates[0]} -> {all_dates[-1]}, {len(all_dates)-1} hari bursa, {len(stocks)} saham) ===")
    print("\n--- TOP 10 METODE: NEXT-DAY CLOSE RETURN (T -> Close T+1) ---")
    for i, r in enumerate(by_close[:10], 1):
        print(f"{i:2d}. {r['method_id']:30s} | CloseAvg: {r['close_avg']:+.3f}% (WR:{r['close_wr']:4.1f}%) | HighAvg: {r['high_avg']:+.2f}% (>=1%:{r['high_1pct_wr']:4.1f}%) | OpenAvg: {r['open_avg']:+.3f}% | Cum: {r['cum_close_pct']:+.1f}%")

    print("\n--- TOP 5 METODE: PRE-OPENING GAP (T -> Open T+1) ---")
    for i, r in enumerate(by_open[:5], 1):
        print(f"{i:2d}. {r['method_id']:30s} | OpenAvg: {r['open_avg']:+.3f}% (WR:{r['open_wr']:4.1f}%) | CloseAvg: {r['close_avg']:+.3f}%")

    print("\n--- TOP 5 METODE: INTRADAY MAX UPSIDE (T -> High T+1) ---")
    for i, r in enumerate(by_high[:5], 1):
        print(f"{i:2d}. {r['method_id']:30s} | HighAvg: {r['high_avg']:+.3f}% (Hit>=1%: {r['high_1pct_wr']:4.1f}%) | CloseAvg: {r['close_avg']:+.3f}%")

    print("\n--- BOTTOM 5 METODE (TERLEMAH — KANDIDAT REVISI DI ROUND 2) ---")
    for i, r in enumerate(by_close[-5:], 1):
        print(f"{i:2d}. {r['method_id']:30s} | CloseAvg: {r['close_avg']:+.3f}% (WR:{r['close_wr']:4.1f}%) | Cum: {r['cum_close_pct']:+.1f}%")


if __name__ == "__main__":
    run_walkforward()
