#!/usr/bin/env python3
"""
quant_engine/methods_100.py — 100 Distinct Quantitative, Technical, Macro & Hybrid Methods
Setiap metode menghasilkan skor kontinu (0..100) sehingga Top 5 per metode benar-benar unik.
"""

import json
import math
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

EMITENS_PATH = "/root/.openclaw/workspace/PS_AI/data/emitens.json"
PE_PBV_PATH = "/root/.openclaw/workspace/PS_AI/data/pe_pbv.json"

_lock = threading.Lock()
_cooldown_until = 0.0
_hc = 0

OIL_TICKERS = {"MEDC", "ENRG", "AKRA", "PGAS", "ELSA", "RAJA", "LEAD", "BULL", "SHIP"}
METAL_TICKERS = {"ANTM", "MDKA", "BRMS", "AMMN", "INCO", "NCKL", "MBMA", "TINS", "PSAB", "ARCI", "DKFT", "HRUM"}
COAL_TICKERS = {"PTBA", "ADRO", "AADI", "ADMR", "ITMG", "INDY", "DOID", "BSSR", "BYAN", "GEMS", "TOBA", "MBAP", "MYOH", "ABMM"}
CPO_TICKERS = {"SSMS", "AALI", "LSIP", "DSNG", "TAPG", "SIMP", "SGRO", "STAA", "BWPT", "CSRA", "JARR"}
BANK_TICKERS = {"BBCA", "BBRI", "BMRI", "BBNI", "BBTN", "BRIS", "BDMN", "BNGA", "NISP", "BTPS", "ARTO", "PNBN", "MEGA"}


def _wait_cooldown():
    while True:
        with _lock:
            rem = _cooldown_until - time.time()
        if rem > 0:
            time.sleep(min(rem, 2.0))
        else:
            break


def _set_cooldown(sec: float):
    global _cooldown_until
    with _lock:
        _cooldown_until = max(_cooldown_until, time.time() + sec)


def fetch_yahoo(symbol: str, rng: str, interval: str, retries: int = 3):
    global _hc
    hosts = ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]
    for attempt in range(retries):
        _wait_cooldown()
        with _lock:
            host = hosts[_hc % 2]
            _hc += 1
        url = f"https://{host}/v8/finance/chart/{symbol}?range={rng}&interval={interval}"
        try:
            proc = subprocess.run(
                [
                    "curl", "-4", "-sS", "--max-time", "11",
                    "-w", "\n%{http_code}",
                    "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36",
                    url,
                ],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=14,
            )
            parts = proc.stdout.rsplit("\n", 1)
            body, code = parts[0], parts[1].strip() if len(parts) == 2 else "000"
            if code == "429":
                _set_cooldown(3.5 * (attempt + 1))
                continue
            if code != "200":
                return None
            res = json.loads(body).get("chart", {}).get("result")
            return res[0] if res else None
        except Exception:
            time.sleep(0.8)
    return None


def parse_bars(res):
    if not res:
        return [], {}
    meta = res.get("meta", {})
    ts = res.get("timestamp", [])
    q = res.get("indicators", {}).get("quote", [{}])[0]
    opens, highs, lows, closes, vols = (
        q.get("open", []), q.get("high", []), q.get("low", []), q.get("close", []), q.get("volume", [])
    )
    bars = []
    for i in range(len(ts)):
        if i < len(closes) and closes[i] is not None and highs[i] is not None and lows[i] is not None:
            bars.append({
                "t": ts[i],
                "o": float(opens[i] if i < len(opens) and opens[i] is not None else closes[i]),
                "h": float(highs[i]),
                "l": float(lows[i]),
                "c": float(closes[i]),
                "v": float(vols[i] if i < len(vols) and vols[i] is not None else 0.0),
            })
    return bars, meta


def clamp(x, lo=0.0, hi=100.0):
    return max(lo, min(hi, float(x)))


def sma(vals, n):
    return sum(vals[-n:]) / n if len(vals) >= n else None


def ema_series(vals, n):
    if len(vals) < n:
        return []
    k = 2.0 / (n + 1)
    out = [sum(vals[:n]) / n]
    for v in vals[n:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def calc_rsi(vals, n=14):
    if len(vals) < n + 1:
        return 50.0
    gains = [max(vals[i] - vals[i - 1], 0.0) for i in range(1, len(vals))]
    losses = [max(vals[i - 1] - vals[i], 0.0) for i in range(1, len(vals))]
    ag = sum(gains[:n]) / n
    al = sum(losses[:n]) / n
    for i in range(n, len(gains)):
        ag = (ag * (n - 1) + gains[i]) / n
        al = (al * (n - 1) + losses[i]) / n
    return 100.0 if al == 0 else 100.0 - (100.0 / (1.0 + ag / al))


def calc_macd(vals):
    if len(vals) < 35:
        return 0.0, 0.0, 0.0, 0.0
    e12, e26 = ema_series(vals, 12), ema_series(vals, 26)
    off = len(e12) - len(e26)
    ml = [e12[i + off] - e26[i] for i in range(len(e26))]
    sl = ema_series(ml, 9)
    if len(sl) < 2:
        return 0.0, 0.0, 0.0, 0.0
    return ml[-1], sl[-1], ml[-1] - sl[-1], ml[-2] - sl[-2]


def calc_atr(bars, n=14):
    if len(bars) < n + 1:
        return 0.0
    trs = [
        max(bars[i]["h"] - bars[i]["l"], abs(bars[i]["h"] - bars[i - 1]["c"]), abs(bars[i]["l"] - bars[i - 1]["c"]))
        for i in range(1, len(bars))
    ]
    return sum(trs[-n:]) / n


def calc_stoch(bars, k_p=14, d_p=3):
    if len(bars) < k_p + d_p:
        return 50.0, 50.0
    ks = []
    for i in range(len(bars) - d_p, len(bars)):
        win = bars[i - k_p + 1:i + 1]
        hh, ll = max(b["h"] for b in win), min(b["l"] for b in win)
        ks.append(((bars[i]["c"] - ll) / (hh - ll) * 100.0) if hh > ll else 50.0)
    return ks[-1], sum(ks) / len(ks)


def calc_adx_di(bars, n=14):
    if len(bars) < n * 2:
        return 15.0, 20.0, 20.0
    trs, pdm, mdm = [], [], []
    for i in range(1, len(bars)):
        h, l, pc = bars[i]["h"], bars[i]["l"], bars[i - 1]["c"]
        up, dn = h - bars[i - 1]["h"], bars[i - 1]["l"] - l
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
        pdm.append(up if up > dn and up > 0 else 0.0)
        mdm.append(dn if dn > up and dn > 0 else 0.0)
    atr_s = sum(trs[-n:]) / n
    if atr_s == 0:
        return 0.0, 0.0, 0.0
    pdi = (sum(pdm[-n:]) / n) / atr_s * 100.0
    mdi = (sum(mdm[-n:]) / n) / atr_s * 100.0
    dx = abs(pdi - mdi) / (pdi + mdi) * 100.0 if (pdi + mdi) > 0 else 0.0
    return dx, pdi, mdi


def calc_linreg_slope(vals):
    n = len(vals)
    if n < 5:
        return 0.0
    xm = (n - 1) / 2.0
    ym = sum(vals) / n
    num = sum((i - xm) * (vals[i] - ym) for i in range(n))
    den = sum((i - xm) ** 2 for i in range(n))
    return (num / den) / max(1e-6, ym) * 100.0 if den > 0 else 0.0


def calc_hurst(vals):
    """Estimasi cepat Hurst Exponent (H > 0.5 = trending, H < 0.5 = mean-reverting)."""
    if len(vals) < 25:
        return 0.5
    rets = [(vals[i] - vals[i - 1]) / max(1e-6, vals[i - 1]) for i in range(1, len(vals))]
    mean_r = sum(rets) / len(rets)
    dev = [r - mean_r for r in rets]
    cum = []
    s = 0.0
    for d in dev:
        s += d
        cum.append(s)
    R = max(cum) - min(cum)
    S = math.sqrt(sum(d * d for d in dev) / len(dev))
    if S <= 1e-9 or R <= 1e-9:
        return 0.5
    return clamp(math.log(R / S) / math.log(len(rets)), 0.1, 0.95)


def resample_bars(bars, factor: int):
    out = []
    for i in range(0, len(bars), factor):
        chunk = bars[i:i + factor]
        if not chunk:
            continue
        out.append({
            "t": chunk[-1]["t"],
            "o": chunk[0]["o"],
            "h": max(b["h"] for b in chunk),
            "l": min(b["l"] for b in chunk),
            "c": chunk[-1]["c"],
            "v": sum(b["v"] for b in chunk),
        })
    return out


def compute_100_methods_for_stock(
    em: dict,
    pe_pbv: dict,
    macro: dict,
    adaptive_weights: dict,
    sector_avg_chg: dict,
):
    t = em["ticker"].upper().strip()
    time.sleep(0.12)
    res_d = fetch_yahoo(f"{t}.JK", "6mo", "1d")
    time.sleep(0.12)
    res_m = fetch_yahoo(f"{t}.JK", "5d", "5m")

    dbars, dmeta = parse_bars(res_d)
    mbars_all, mmeta = parse_bars(res_m)
    if len(dbars) < 55 or len(mbars_all) < 15:
        return None

    # Isolate today's 5m bars (last trading day in mbars_all)
    last_day_ts = mbars_all[-1]["t"]
    day_start = last_day_ts - (last_day_ts % 86400) - 28800  # rough same WIB/WITA session
    mbars = [b for b in mbars_all if b["t"] >= last_day_ts - 36000]
    if len(mbars) < 8:
        mbars = mbars_all[-24:]

    price = float(mmeta.get("regularMarketPrice") or mbars[-1]["c"])
    prev_c = float(mmeta.get("chartPreviousClose") or mmeta.get("previousClose") or dbars[-2]["c"])
    if prev_c <= 0 or price < 50:
        return None
    chg_live = (price - prev_c) / prev_c * 100.0

    cum_v = sum(b["v"] for b in mbars)
    hod = max(b["h"] for b in mbars)
    lod = min(b["l"] for b in mbars)
    live_turnover_b = (price * cum_v) / 1e9
    if live_turnover_b < 2.0:
        return None

    # Intraday VWAP & anchored VWAP (mid-session)
    vwap_s, cpv, cv = [], 0.0, 0.0
    for b in mbars:
        tp = (b["h"] + b["l"] + b["c"]) / 3.0
        cpv += tp * b["v"]
        cv += b["v"]
        vwap_s.append(cpv / cv if cv > 0 else b["c"])
    vwap = vwap_s[-1]
    above_vwap_pct = (price - vwap) / vwap * 100.0 if vwap > 0 else 0.0
    mid_idx = max(1, len(mbars) // 2)
    av_cpv = sum(((b["h"] + b["l"] + b["c"]) / 3.0) * b["v"] for b in mbars[mid_idx:])
    av_cv = sum(b["v"] for b in mbars[mid_idx:])
    avwap_s2 = av_cpv / av_cv if av_cv > 0 else vwap

    orb15 = max(b["h"] for b in mbars[:3])
    orb30 = max(b["h"] for b in mbars[:6])
    rec6 = mbars[-6:]
    earl = mbars[:-6] if len(mbars) > 8 else mbars[:4]
    ret_30m = (mbars[-1]["c"] - mbars[-6]["c"]) / mbars[-6]["c"] * 100.0 if len(mbars) >= 6 and mbars[-6]["c"] > 0 else 0.0
    s2_vol_accel = (sum(b["v"] for b in rec6) / max(1, len(rec6))) / max(1.0, sum(b["v"] for b in earl) / len(earl))
    green_vol = sum(b["v"] for b in mbars if b["c"] >= b["o"])
    buy_vol_pct = (green_vol / cum_v * 100.0) if cum_v > 0 else 50.0
    day_rng = max(1e-6, hod - lod)
    ibs_intra = (price - lod) / day_rng * 100.0
    dist_hod = (hod - price) / hod * 100.0 if hod > 0 else 0.0
    low_last6 = min(b["l"] for b in rec6)
    low_prev6 = min(b["l"] for b in mbars[-12:-6]) if len(mbars) >= 12 else lod

    # Multi-timeframe (5m, 15m, 1H)
    m5_c = [b["c"] for b in mbars_all]
    m15_bars = resample_bars(mbars_all, 3)
    m15_c = [b["c"] for b in m15_bars]
    h1_bars = resample_bars(mbars_all, 12)
    h1_c = [b["c"] for b in h1_bars]

    e9_5m, e21_5m = ema_series(m5_c, 9), ema_series(m5_c, 21)
    e9_15m, e21_15m = ema_series(m15_c, 9), ema_series(m15_c, 21)
    e20_1h = ema_series(h1_c, 10)
    rsi_5m = calc_rsi(m5_c, 14)
    rsi_15m = calc_rsi(m15_c, 14)
    _, _, mh_5m, mhp_5m = calc_macd(m5_c)
    _, _, mh_15m, mhp_15m = calc_macd(m15_c)
    adx_15m, pdi_15m, mdi_15m = calc_adx_di(m15_bars, 14)
    atr_5m = calc_atr(mbars_all, 10)
    st_5m_bull = price > ((mbars[-1]["h"] + mbars[-1]["l"]) / 2.0 - 2.0 * atr_5m)

    # Daily indicators
    dc = [b["c"] for b in dbars]
    dv = [b["v"] for b in dbars]
    de9, de20 = ema_series(dc, 9), ema_series(dc, 20)
    sma20 = sma(dc, 20)
    sma50 = sma(dc, 50)
    sma100 = sma(dc, min(100, len(dc)))
    d_atr = calc_atr(dbars, 14)
    d_atr_pct = (d_atr / price * 100.0) if price > 0 else 2.0

    tenkan = (max(b["h"] for b in dbars[-9:]) + min(b["l"] for b in dbars[-9:])) / 2.0
    kijun = (max(b["h"] for b in dbars[-26:]) + min(b["l"] for b in dbars[-26:])) / 2.0
    span_a = (tenkan + kijun) / 2.0
    span_b = (max(b["h"] for b in dbars[-52:]) + min(b["l"] for b in dbars[-52:])) / 2.0
    kumo_top = max(span_a, span_b)

    # Aroon (25) & Vortex (14)
    win25 = dbars[-25:]
    hi_idx = max(range(len(win25)), key=lambda i: win25[i]["h"])
    lo_idx = min(range(len(win25)), key=lambda i: win25[i]["l"])
    aroon_osc = ((hi_idx - lo_idx) / 24.0) * 100.0
    vmp = sum(abs(dbars[i]["h"] - dbars[i - 1]["l"]) for i in range(len(dbars) - 14, len(dbars)))
    vmm = sum(abs(dbars[i]["l"] - dbars[i - 1]["h"]) for i in range(len(dbars) - 14, len(dbars)))
    vortex_diff = (vmp - vmm) / max(1e-6, vmp + vmm) * 100.0

    # Oscillators
    rsi14 = calc_rsi(dc, 14)
    rsi2 = calc_rsi(dc, 2)
    stk, std = calc_stoch(dbars, 14, 3)
    rsi_hist = [calc_rsi(dc[:i], 14) for i in range(len(dc) - 14, len(dc) + 1)]
    srsi = ((rsi_hist[-1] - min(rsi_hist)) / max(1e-6, max(rsi_hist) - min(rsi_hist)) * 100.0)
    hh14, ll14 = max(b["h"] for b in dbars[-14:]), min(b["l"] for b in dbars[-14:])
    will_r = ((hh14 - price) / max(1e-6, hh14 - ll14) * -100.0)
    tps20 = [(b["h"] + b["l"] + b["c"]) / 3.0 for b in dbars[-20:]]
    tp_m = sum(tps20) / 20.0
    md20 = sum(abs(x - tp_m) for x in tps20) / 20.0
    cci20 = (tps20[-1] - tp_m) / (0.015 * md20) if md20 > 0 else 0.0
    roc5 = (price - dc[-6]) / max(1e-6, dc[-6]) * 100.0
    roc20 = (price - dc[-21]) / max(1e-6, dc[-21]) * 100.0
    mids = [(b["h"] + b["l"]) / 2.0 for b in dbars]
    ao = (sma(mids, 5) - sma(mids, 34)) / max(1e-6, price) * 100.0
    _, _, d_mh, d_mhp = calc_macd(dc)

    # Volume & Money Flow
    avg_dv20 = sum(dv[-21:-1]) / 20.0
    rvol = cum_v / max(1.0, avg_dv20)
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
    force_idx = (price - dbars[-2]["c"]) * cum_v / max(1.0, price * avg_dv20)
    # Pocket Pivot: up day volume > max down day volume of last 10 days
    down_vols_10 = [dbars[i]["v"] for i in range(len(dbars) - 11, len(dbars) - 1) if dbars[i]["c"] < dbars[i - 1]["c"]]
    max_dn_v10 = max(down_vols_10) if down_vols_10 else avg_dv20
    pocket_pivot_ratio = (cum_v / max(1.0, max_dn_v10)) if chg_live > 0 else 0.0

    # Price Action & Quant Stats
    h20 = max(b["h"] for b in dbars[-21:-1])
    h55 = max(b["h"] for b in dbars[-56:-1]) if len(dbars) >= 56 else h20
    h120 = max(b["h"] for b in dbars)
    bb_std = math.sqrt(sum((x - sma20) ** 2 for x in dc[-20:]) / 20.0)
    bb_pct_b = (price - (sma20 - 2 * bb_std)) / max(1e-6, 4 * bb_std)
    bb_width_now = (4 * bb_std) / max(1e-6, sma20)
    prev_std = math.sqrt(sum((x - sma(dc[:-10], 20)) ** 2 for x in dc[-30:-10]) / 20.0) if len(dc) >= 35 else bb_std
    vcp_contraction = prev_std / max(1e-6, bb_std)  # >1 = volatility contracting before breakout

    rets20 = [(dc[i] - dc[i - 1]) / max(1e-6, dc[i - 1]) for i in range(len(dc) - 20, len(dc))]
    mean_r20 = sum(rets20) / len(rets20)
    std_r20 = math.sqrt(sum((r - mean_r20) ** 2 for r in rets20) / len(rets20))
    down_r20 = [r for r in rets20 if r < 0]
    down_std = math.sqrt(sum(r * r for r in down_r20) / max(1, len(down_r20)))
    sharpe20 = (mean_r20 / max(1e-6, std_r20)) * math.sqrt(252)
    sortino20 = (mean_r20 / max(1e-6, down_std)) * math.sqrt(252)
    zscore20 = (price - sma20) / max(1e-6, bb_std)
    hurst = calc_hurst(dc[-40:])
    skew20 = sum(((r - mean_r20) / max(1e-6, std_r20)) ** 3 for r in rets20) / len(rets20)

    # Macro & Fundamental inputs
    ms = macro["scores"]
    sec = em.get("sector", "")
    val = pe_pbv.get(t, {})
    pe = val.get("pe")
    pbv = val.get("pbv")
    pe_mean = val.get("peMean")

    # === COMPUTE ALL 100 METHODS (Continuous 0..100 Scores) ===
    s = {}
    # Pilar 1: Intraday Microstructure (001-010)
    s["001_Intraday_VWAP_Control"] = clamp(50 + above_vwap_pct * 15)
    s["002_VWAP_Sweet_Band"] = clamp(100 - abs(above_vwap_pct - 1.2) * 22) if above_vwap_pct > 0 else 15.0
    s["003_Anchored_VWAP_S2"] = clamp(50 + ((price - avwap_s2) / max(1e-6, avwap_s2) * 100.0) * 18)
    s["004_ORB_15m_Breakout"] = clamp(50 + ((price - orb15) / max(1e-6, orb15) * 100.0) * 15)
    s["005_ORB_30m_Breakout"] = clamp(50 + ((price - orb30) / max(1e-6, orb30) * 100.0) * 15)
    s["006_S2_Volume_Accel"] = clamp(s2_vol_accel * 30)
    s["007_Intraday_BuyVol_Ratio"] = clamp(buy_vol_pct)
    s["008_Intraday_IBS_Strength"] = clamp(ibs_intra)
    s["009_HOD_Proximity_Squeeze"] = clamp(100 - dist_hod * 20)
    s["010_Last30m_Closing_Drive"] = clamp(50 + ret_30m * 16 + (10 if low_last6 >= low_prev6 else -10))

    # Pilar 2: Multi-Timeframe 5m/15m/1H (011-020)
    s["011_5m_EMA9_EMA21"] = clamp(50 + ((e9_5m[-1] - e21_5m[-1]) / max(1e-6, price) * 100.0) * 35) if (e9_5m and e21_5m) else 50.0
    s["012_15m_EMA9_EMA21"] = clamp(50 + ((e9_15m[-1] - e21_15m[-1]) / max(1e-6, price) * 100.0) * 30) if (e9_15m and e21_15m) else 50.0
    s["013_1H_EMA_Trend"] = clamp(50 + ((price - e20_1h[-1]) / max(1e-6, price) * 100.0) * 20) if e20_1h else 50.0
    s["014_5m_RSI_SweetSpot"] = clamp(100 - abs(rsi_5m - 64) * 2.5)
    s["015_15m_RSI_Momentum"] = clamp(100 - abs(rsi_15m - 62) * 2.5)
    s["016_5m_MACD_Accel"] = clamp(50 + (mh_5m / max(1e-6, price) * 1000) * 20 + (15 if mh_5m > mhp_5m else -10))
    s["017_15m_MACD_Bullish"] = clamp(50 + (mh_15m / max(1e-6, price) * 1000) * 18 + (15 if mh_15m > mhp_15m else -10))
    s["018_5m_Supertrend_Bull"] = 85.0 if st_5m_bull else 20.0
    s["019_15m_ADX_BullTrend"] = clamp(adx_15m * 1.8 + (25 if pdi_15m > mdi_15m else -25))
    h1_hi = max(b["h"] for b in h1_bars[-6:]) if len(h1_bars) >= 6 else hod
    s["020_1H_Breakout_Prox"] = clamp(100 - ((h1_hi - price) / max(1e-6, h1_hi) * 100.0) * 18)

    # Pilar 3: Daily Trend & Regime (021-030)
    s["021_Daily_EMA9_SMA20"] = clamp(50 + ((de9[-1] - sma20) / max(1e-6, sma20) * 100.0) * 12)
    s["022_Daily_Price_SMA50"] = clamp(50 + ((price - sma50) / max(1e-6, sma50) * 100.0) * 5)
    s["023_Daily_Price_SMA100"] = clamp(50 + ((price - sma100) / max(1e-6, sma100) * 100.0) * 3.5)
    s["024_Ichimoku_Tenkan_Kijun"] = clamp(50 + ((tenkan - kijun) / max(1e-6, kijun) * 100.0) * 10)
    s["025_Ichimoku_Above_Kumo"] = clamp(50 + ((price - kumo_top) / max(1e-6, kumo_top) * 100.0) * 6)
    s["026_Daily_Supertrend"] = clamp(50 + ((price - ((dbars[-1]["h"] + dbars[-1]["l"]) / 2.0 - 2.5 * d_atr)) / max(1e-6, d_atr)) * 12)
    s["027_Parabolic_SAR_Proxy"] = clamp(50 + ((price - min(b["l"] for b in dbars[-5:])) / max(1e-6, d_atr)) * 15)
    s["028_LinReg20_Slope"] = clamp(50 + calc_linreg_slope(dc[-20:]) * 60)
    s["029_Aroon_Oscillator"] = clamp(50 + aroon_osc * 0.5)
    s["030_Vortex_Bullish"] = clamp(50 + vortex_diff * 2.5)

    # Pilar 4: Daily Oscillators (031-040)
    s["031_Wilder_RSI14_Sweet"] = clamp(100 - abs(rsi14 - 60) * 2.5)
    s["032_Connors_RSI2_DipBuy"] = clamp((100 - rsi2) * 0.8 + (20 if price > sma50 else 0)) if chg_live > 0 else 20.0
    s["033_Stochastic_Bullish"] = clamp(stk * 0.7 + (20 if stk > std else -10))
    s["034_StochRSI_Momentum"] = clamp(srsi * 0.8 + 10)
    s["035_WilliamsR_Power"] = clamp(100 + will_r)
    s["036_CCI20_Bullish"] = clamp(100 - abs(cci20 - 100) * 0.5)
    s["037_ROC5_Momentum"] = clamp(50 + roc5 * 4.0)
    s["038_ROC20_Momentum"] = clamp(50 + roc20 * 2.5)
    s["039_Awesome_Oscillator"] = clamp(50 + ao * 12)
    s["040_MACD_Hist_Expanding"] = clamp(50 + (d_mh / max(1e-6, price) * 1000) * 8 + (18 if d_mh > d_mhp else -12))

    # Pilar 5: Volume & Smart Money (041-050)
    s["041_Daily_RVOL"] = clamp(rvol * 35)
    s["042_OBV_Breakout"] = clamp(50 + ((obv[-1] - sma(obv, 10)) / max(1.0, abs(sma(obv, 10)))) * 100) if sma(obv, 10) else 50.0
    s["043_CMF20_SmartMoney"] = clamp(50 + cmf20 * 180)
    s["044_MFI14_Inflow"] = clamp(100 - abs(mfi14 - 65) * 2.2)
    s["045_AD_Line_Slope5D"] = clamp(50 + ((ad[-1] - ad[-6]) / max(1.0, avg_dv20 * 5)) * 80)
    s["046_VPT_Slope5D"] = clamp(50 + ((vpt[-1] - vpt[-6]) / max(1.0, avg_dv20 * 0.2)) * 40)
    s["047_Elder_Force_Index"] = clamp(50 + force_idx * 400)
    emv_val = (((dbars[-1]["h"] + dbars[-1]["l"]) - (dbars[-2]["h"] + dbars[-2]["l"])) / 2.0) / max(1e-6, d_atr)
    s["048_Ease_Of_Movement"] = clamp(50 + emv_val * 25)
    s["049_Klinger_Proxy"] = clamp(50 + (rvol - 1.0) * 20 + (20 if chg_live > 0 else -20))
    s["050_Liquidity_InstGrade"] = clamp(math.log10(max(1.0, live_turnover_b)) * 45)

    # Pilar 6: Price Action & Institutional Patterns (051-060)
    s["051_Donchian_20D_Breakout"] = clamp(50 + ((price - h20) / max(1e-6, h20) * 100.0) * 12)
    s["052_Turtle_55D_Breakout"] = clamp(50 + ((price - h55) / max(1e-6, h55) * 100.0) * 8)
    s["053_Minervini_VCP"] = clamp(vcp_contraction * 40 + (25 if price > sma50 and chg_live > 0 else 0))
    ranges7 = [b["h"] - b["l"] for b in dbars[-8:-1]]
    nr7_ratio = (sum(ranges7) / len(ranges7)) / max(1e-6, ranges7[-1]) if ranges7 else 1.0
    s["054_NR7_Breakout"] = clamp(nr7_ratio * 35 + (25 if chg_live > 1.0 else 0))
    inside_prev = dbars[-2]["h"] < dbars[-3]["h"] and dbars[-2]["l"] > dbars[-3]["l"]
    s["055_InsideBar_Breakout"] = 90.0 if (inside_prev and price > dbars[-2]["h"]) else clamp(45 + chg_live * 3)
    s["056_Marubozu_Engulfing"] = clamp(ibs_intra * 0.6 + (35 if price > mbars[0]["o"] and price > dbars[-2]["h"] else 10))
    lower_wick = (min(mbars[0]["o"], price) - lod) / day_rng * 100.0
    s["057_Hammer_PinBar_Reversal"] = clamp(lower_wick * 0.9 + (25 if chg_live > 0 else 0))
    hh_hl = (dbars[-1]["h"] > dbars[-2]["h"]) and (dbars[-1]["l"] >= dbars[-2]["l"])
    s["058_HH_HL_Structure"] = 85.0 if hh_hl else 35.0
    gap_pct = (mbars[0]["o"] - prev_c) / prev_c * 100.0
    s["059_GapUp_Hold"] = clamp(50 + gap_pct * 15 + (20 if price >= mbars[0]["o"] else -15))
    s["060_ONeil_Pocket_Pivot"] = clamp(pocket_pivot_ratio * 38)

    # Pilar 7: Quant & Statistical Risk-Adjusted (061-070)
    s["061_BB_Squeeze_Expansion"] = clamp((1.0 / max(0.03, bb_width_now)) * 8 + (25 if price > sma20 else -15))
    s["062_Keltner_Breakout"] = clamp(50 + ((price - (de20[-1] + d_atr)) / max(1e-6, d_atr)) * 25)
    s["063_Bollinger_PctB"] = clamp(bb_pct_b * 85) if bb_pct_b <= 1.15 else clamp(100 - (bb_pct_b - 1.15) * 60)
    s["064_ATR_Sweet_Spot"] = clamp(100 - abs(d_atr_pct - 3.5) * 18)
    s["065_Return_ZScore_20D"] = clamp(50 + zscore20 * 22) if zscore20 <= 2.5 else 40.0
    s["066_Hurst_Trending"] = clamp((hurst - 0.35) * 160)
    s["067_Sharpe_20D"] = clamp(50 + sharpe20 * 12)
    s["068_Sortino_20D"] = clamp(50 + sortino20 * 10)
    s["069_VolAdj_Momentum"] = clamp(50 + (roc5 / max(0.5, d_atr_pct)) * 18)
    s["070_Positive_Skewness"] = clamp(50 + skew20 * 25)

    # Pilar 8: Global Macro, Commodities & Cross-Market (071-080)
    s["071_WallStreet_Overnight"] = clamp(50 + ms["us_score"] * 0.5 + chg_live * 4)
    s["072_Global_VIX_RiskOn"] = clamp(50 + ms["vix_score"] + (15 if chg_live > 0 else -10))
    s["073_Asia_Morning_Flow"] = clamp(50 + ms["asia_score"] * 0.5 + chg_live * 4)
    fx_sens = ms["fx_score"] if t in BANK_TICKERS else (-ms["fx_score"] * 0.5 if t in (COAL_TICKERS | CPO_TICKERS | METAL_TICKERS) else ms["fx_score"] * 0.3)
    s["074_USDIDR_FX_Alignment"] = clamp(50 + fx_sens + chg_live * 3)
    s["075_Oil_Commodity_Proxy"] = clamp(60 + ms["oil_score"] * 0.8 + chg_live * 5) if t in OIL_TICKERS else 40.0
    s["076_Metal_Gold_Proxy"] = clamp(60 + ms["metal_score"] * 0.8 + chg_live * 5) if t in METAL_TICKERS else 40.0
    s["077_Coal_Energy_Leader"] = clamp(60 + roc5 * 3 + chg_live * 5) if t in COAL_TICKERS else 40.0
    s["078_CPO_Agri_Proxy"] = clamp(60 + roc5 * 3 + chg_live * 5) if t in CPO_TICKERS else 40.0
    s["079_Global_Macro_Regime"] = clamp(50 + ms["global_risk_on"] * 0.4 + (chg_live - ms["ihsg_chg"]) * 8)
    sec_avg = sector_avg_chg.get(sec, 0.0)
    s["080_Sector_Rotation_Leader"] = clamp(50 + sec_avg * 10 + (chg_live - sec_avg) * 8)

    # Pilar 9: Domestic Sentiment, Fundamentals & Relative Strength (081-090)
    s["081_Domestic_IHSG_Macro"] = clamp(50 + ms["domestic_score"] * 0.3 + (chg_live - ms["ihsg_chg"]) * 10)
    s["082_News_Catalyst_Proxy"] = clamp(40 + rvol * 18 + max(0, chg_live) * 5)  # abnormal vol + move = news catalyst proxy
    s["083_CorpAction_Quality"] = clamp(55 + (20 if t in (BANK_TICKERS | COAL_TICKERS | CPO_TICKERS) else 0) + (15 if live_turnover_b >= 20 else 0))
    s["084_Anti_ARA_Risk_Filter"] = clamp(95 - abs(chg_live - 4.0) * 7) if 0.5 <= chg_live <= 14.0 else 20.0
    s["085_Valuation_PE_Score"] = clamp(100 - pe * 3.0) if (isinstance(pe, (int, float)) and 0 < pe <= 30) else 35.0
    s["086_PE_vs_HistoricalMean"] = clamp(50 + ((pe_mean - pe) / max(1.0, pe_mean) * 100.0)) if (isinstance(pe, (int, float)) and isinstance(pe_mean, (int, float)) and pe > 0 and pe_mean > 0) else 45.0
    s["087_PBV_Discount"] = clamp(100 - pbv * 20) if (isinstance(pbv, (int, float)) and 0 < pbv <= 4.5) else 45.0
    s["088_52W_High_Proximity"] = clamp(100 - ((h120 - price) / max(1e-6, h120) * 100.0) * 2.5)
    s["089_Alpha_vs_IHSG_Today"] = clamp(50 + (chg_live - ms["ihsg_chg"]) * 10)
    s["090_Mansfield_RS_5D"] = clamp(50 + (roc5 - ms["ihsg_5d"]) * 6)

    # Pilar 10: Hybrid Specialist Combos & Adaptive Meta-Models (091-100)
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

    # Method 100: Adaptive Slot Champion (uses historical DB weights per slot!)
    if adaptive_weights:
        w_sum = 0.0
        v_sum = 0.0
        for k in base_keys:
            w = adaptive_weights.get(k, 1.0)
            w_sum += w
            v_sum += s[k] * w
        s["100_Adaptive_Slot_Champion"] = v_sum / max(1e-6, w_sum)
    else:
        # Warm-up default: emphasize specialist combos + liquidity + anti-ARA
        s["100_Adaptive_Slot_Champion"] = (
            s["099_Consensus_All_98"] * 0.50
            + s["093_Combo_Closing_Sniper"] * 0.20
            + s["091_Combo_PreOpen_Overnight"] * 0.15
            + s["084_Anti_ARA_Risk_Filter"] * 0.15
        )

    assert len(s) == 100, f"Expected 100 methods, got {len(s)}"

    return {
        "ticker": t,
        "name": em.get("name", t),
        "sector": sec,
        "price": round(price, 2),
        "chg_live": round(chg_live, 2),
        "vwap": round(vwap, 1),
        "hod": round(hod, 1),
        "lod": round(lod, 1),
        "live_turnover_b": round(live_turnover_b, 1),
        "rvol": round(rvol, 2),
        "pe": pe,
        "scores": {k: round(v, 2) for k, v in s.items()},
    }
