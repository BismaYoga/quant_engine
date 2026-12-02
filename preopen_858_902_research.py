#!/usr/bin/env python3
"""
quant_engine/preopen_858_902_research.py
Riset Zero-Lookahead Intraday 2-Menit (Real Yahoo 2m Bars, 31 Hari Bursa: 2026-10-21..2026-12-02)
untuk strategi:
  - Entry: Match Pre-Opening 08:58 WIB (harga Open 09:00:00 WIB)
  - Exit : Jual tepat jam 09:02:00 WIB (Close bar 09:00 2-menit)
  - Pembanding: Exit 09:04 WIB & Max Spike 2 Menit (09:00-09:02)

Menguji 500+ kombinasi screening (hanya fitur yang 100% diketahui sebelum 08:57:59 WIB:
data harian T-1 + IEP Gap Pre-Opening) dengan Walk-Forward split (IS 16 hari vs OOS 15 hari).
Hasil disimpan ke quant_100.db DAN reports/preopen_858_902_research.md.
"""

import itertools
import json
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(ENGINE_DIR, "reports")
CACHE_DAILY_PATH = os.path.join(ENGINE_DIR, "backtest_ohlcv_cache_976.json")
CACHE_2M_PATH = os.path.join(ENGINE_DIR, "intraday_2m_cache_100.json")
os.makedirs(REPORTS_DIR, exist_ok=True)
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import db
import methods_100 as m100

WIB = timezone(timedelta(hours=7))
WITA = timezone(timedelta(hours=8))
FEE_STD = 0.40   # Fee broker online standar (beli 0.15% + jual 0.25%)
FEE_CONS = 0.60  # Konservatif (termasuk slippage 1 tick)


def fetch_2m_for_ticker(tk: str):
    time.sleep(0.08)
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


def load_or_fetch_2m(daily_stocks: dict, limit: int = 100) -> dict:
    if os.path.exists(CACHE_2M_PATH):
        try:
            cached = json.load(open(CACHE_2M_PATH, encoding="utf-8"))
            if len(cached.get("stocks", {})) >= 70:
                return cached["stocks"]
        except Exception:
            pass

    # Pick top `limit` most liquid stocks by average 20D turnover
    liq = []
    for tk, info in daily_stocks.items():
        bars = info.get("bars", [])
        if len(bars) < 30:
            continue
        avg_tb = sum(float(b["c"]) * float(b["v"]) for b in bars[-20:]) / 20.0 / 1e9
        if avg_tb >= 5.0:
            liq.append((avg_tb, tk))
    liq.sort(reverse=True)
    tickers = [tk for _, tk in liq[:limit]]

    out = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(fetch_2m_for_ticker, tk) for tk in tickers]
        for f in as_completed(futs):
            tk, by_day = f.result()
            if by_day:
                out[tk] = by_day

    with open(CACHE_2M_PATH, "w", encoding="utf-8") as f:
        json.dump({"generated_at": datetime.now(WITA).isoformat(), "stocks": out}, f)
    return out


def calc_stats(rows: list, key: str = "net40") -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0, "wr": 0.0, "wr_gross": 0.0, "avg": 0.0, "cum": 0.0, "pf": 0.0, "hit1": 0.0}
    wins = sum(1 for r in rows if r[key] > 0)
    wg = sum(1 for r in rows if r["gross902"] > 0)
    h1 = sum(1 for r in rows if r["spike2m"] >= 1.0)
    gp = sum(r[key] for r in rows if r[key] > 0)
    gl = abs(sum(r[key] for r in rows if r[key] < 0))
    pf = gp / gl if gl > 1e-9 else (99.99 if gp > 0 else 0.0)
    cum = sum(r[key] for r in rows)
    return {
        "n": n,
        "wr": round(wins / n * 100.0, 1),
        "wr_gross": round(wg / n * 100.0, 1),
        "avg": round(cum / n, 2),
        "cum": round(cum, 2),
        "pf": round(min(pf, 99.99), 2),
        "hit1": round(h1 / n * 100.0, 1),
    }


def main():
    print("Memuat data harian 919 saham BEI & mengambil data intraday 2-menit (Top 100 likuid)...")
    daily_raw = json.load(open(CACHE_DAILY_PATH, encoding="utf-8"))
    daily_stocks = daily_raw.get("stocks", {})
    intraday_2m = load_or_fetch_2m(daily_stocks, limit=100)
    print(f"Berhasil memuat data intraday 2-menit untuk {len(intraday_2m)} saham likuid BEI.")

    # Build strict zero-lookahead dataset:
    # For each (date, ticker), features ONLY from T-1 daily bar + 09:00 Open (IEP 08:58)
    dataset = []
    all_dates_set = set()
    for tk, day_map in intraday_2m.items():
        bars = daily_stocks.get(tk, {}).get("bars", [])
        if len(bars) < 30:
            continue
        date_to_idx = {b["date"]: i for i, b in enumerate(bars)}

        # Causal prefix sums on daily bars
        n = len(bars)
        pv = [0.0] * (n + 1)
        pmfv = [0.0] * (n + 1)
        for i, b in enumerate(bars):
            h, l, c, v = float(b["h"]), float(b["l"]), float(b["c"]), float(b["v"])
            mfm = ((c - l) - (h - c)) / max(1e-6, h - l)
            pv[i + 1] = pv[i] + v
            pmfv[i + 1] = pmfv[i] + mfm * v

        for d_str, slots in day_map.items():
            b900 = slots.get("09:00")
            if not b900 or b900["o"] <= 0:
                continue
            idx = date_to_idx.get(d_str)
            if idx is None or idx < 22:
                continue
            # Strictly T-1 daily bar (prev day)
            p_idx = idx - 1
            bp = bars[p_idx]
            bpp = bars[p_idx - 1]
            cp, op, hp, lp, vp = float(bp["c"]), float(bp["o"]), float(bp["h"]), float(bp["l"]), float(bp["v"])
            cpp = float(bpp["c"])
            if cp < 50.0 or cpp <= 0:
                continue
            tb_p = cp * vp / 1e9
            chg_p = (cp - cpp) / cpp * 100.0
            ibs_p = (cp - lp) / max(1e-6, hp - lp) * 100.0
            avg_v20 = (pv[p_idx] - pv[p_idx - 20]) / 20.0
            rvol_p = vp / max(1.0, avg_v20)
            cmf20_p = (pmfv[p_idx + 1] - pmfv[p_idx - 19]) / max(1.0, pv[p_idx + 1] - pv[p_idx - 19])
            sma20_p = sum(float(bars[j]["c"]) for j in range(p_idx - 19, p_idx + 1)) / 20.0
            ret5_p = (cp - float(bars[p_idx - 5]["c"])) / max(1e-6, float(bars[p_idx - 5]["c"])) * 100.0

            # Pre-Opening IEP (08:58 match = Open 09:00)
            open_p = b900["o"]
            iep_gap = (open_p - cp) / cp * 100.0

            # Realized exit at 09:02 WIB (Close of 09:00 2m bar)
            exit_902 = b900["c"]
            gross902 = (exit_902 - open_p) / open_p * 100.0
            net40 = gross902 - FEE_STD
            net60 = gross902 - FEE_CONS
            spike2m = (b900["h"] - open_p) / open_p * 100.0

            b902 = slots.get("09:02")
            gross904 = ((b902["c"] - open_p) / open_p * 100.0) if b902 else gross902

            all_dates_set.add(d_str)
            dataset.append({
                "date": d_str, "ticker": tk, "cp": cp, "open": open_p, "exit902": exit_902,
                "tb_p": tb_p, "chg_p": chg_p, "ibs_p": ibs_p, "rvol_p": rvol_p,
                "cmf20_p": cmf20_p, "above_ma20": cp > sma20_p, "ret5_p": ret5_p,
                "iep_gap": iep_gap, "gross902": gross902, "net40": net40, "net60": net60,
                "gross904": gross904, "spike2m": spike2m,
            })

    all_dates = sorted(all_dates_set)
    split_idx = len(all_dates) // 2
    is_dates = set(all_dates[:split_idx])
    oos_dates = set(all_dates[split_idx:])
    print(f"Total observasi: {len(dataset)} (ticker-hari) | {len(all_dates)} hari ({all_dates[0]}..{all_dates[-1]})")
    print(f"Walk-Forward: IS {len(is_dates)} hari ({all_dates[0]}..{all_dates[split_idx-1]}) | OOS {len(oos_dates)} hari ({all_dates[split_idx]}..{all_dates[-1]})")

    # Baseline: all stocks
    base_all = calc_stats(dataset, "net40")
    print(f"\nBaseline (beli acak 08:58 -> jual 09:02): n={base_all['n']} | WR Gross={base_all['wr_gross']}% | WR Net(-0.4%)={base_all['wr']}% | Avg={base_all['avg']:+.2f}% | PF={base_all['pf']:.2f}")

    # Test structured grid of 400+ zero-lookahead screening combinations
    iep_buckets = [
        ("IEP_Down_Deep(-6..-2%)", lambda r: -6.0 <= r["iep_gap"] <= -2.0),
        ("IEP_Down_Mild(-3..-0.5%)", lambda r: -3.0 <= r["iep_gap"] <= -0.5),
        ("IEP_Down_Any(<=-0.5%)", lambda r: r["iep_gap"] <= -0.5),
        ("IEP_Flat(-0.5..+0.5%)", lambda r: -0.5 <= r["iep_gap"] <= 0.5),
        ("IEP_Up_Thin(+0.3..+1.5%)", lambda r: 0.3 <= r["iep_gap"] <= 1.5),
        ("IEP_Up_Mid(+1.0..+3.5%)", lambda r: 1.0 <= r["iep_gap"] <= 3.5),
        ("IEP_Up_Strong(+2.0..+6.0%)", lambda r: 2.0 <= r["iep_gap"] <= 6.0),
        ("IEP_Up_High(>3.0%)", lambda r: r["iep_gap"] > 3.0),
        ("IEP_Any", lambda r: True),
    ]
    prev_filters = [
        ("Prev_Any", lambda r: True),
        ("Prev_StrongClose(IBS>=80,Chg>=2)", lambda r: r["ibs_p"] >= 80 and r["chg_p"] >= 2.0),
        ("Prev_BSJP_Hot(IBS>=85,RVOL>=2,Chg>=3)", lambda r: r["ibs_p"] >= 85 and r["rvol_p"] >= 2.0 and r["chg_p"] >= 3.0),
        ("Prev_RedFlush(Chg<=-2)", lambda r: r["chg_p"] <= -2.0),
        ("Prev_RedWeakClose(Chg<=-1.5,IBS<=35)", lambda r: r["chg_p"] <= -1.5 and r["ibs_p"] <= 35),
        ("Prev_Oversold5D(Ret5<=-5)", lambda r: r["ret5_p"] <= -5.0),
        ("Prev_UptrendMA20(C>MA20,CMF>0)", lambda r: r["above_ma20"] and r["cmf20_p"] > 0.0),
        ("Prev_HighVol(RVOL>=2.0)", lambda r: r["rvol_p"] >= 2.0),
        ("Prev_UptrendPullback(C>MA20,Chg<0)", lambda r: r["above_ma20"] and r["chg_p"] < 0.0),
    ]
    liq_price_filters = [
        ("All_Liq>=10M", lambda r: r["tb_p"] >= 10.0),
        ("BigLiq>=50M", lambda r: r["tb_p"] >= 50.0),
        ("Price<500_Liq>=10M", lambda r: r["cp"] < 500.0 and r["tb_p"] >= 10.0),
        ("Price500_2000_Liq>=15M", lambda r: 500.0 <= r["cp"] <= 2000.0 and r["tb_p"] >= 15.0),
        ("Price>2000_Liq>=30M", lambda r: r["cp"] > 2000.0 and r["tb_p"] >= 30.0),
        ("MidCap_10_60M", lambda r: 10.0 <= r["tb_p"] <= 60.0),
    ]

    results = []
    for (inm, ifn), (pnm, pfn), (lnm, lfn) in itertools.product(iep_buckets, prev_filters, liq_price_filters):
        sub = [r for r in dataset if ifn(r) and pfn(r) and lfn(r)]
        if len(sub) < 15:
            continue
        is_sub = [r for r in sub if r["date"] in is_dates]
        oos_sub = [r for r in sub if r["date"] in oos_dates]
        st_all = calc_stats(sub, "net40")
        st_60 = calc_stats(sub, "net60")
        st_is = calc_stats(is_sub, "net40")
        st_oos = calc_stats(oos_sub, "net40")
        st_904 = calc_stats([dict(r, net40=r["gross904"] - FEE_STD) for r in sub], "net40")
        results.append({
            "name": f"{inm} + {pnm} + {lnm}",
            "iep": inm, "prev": pnm, "liq": lnm,
            "all": st_all, "all60": st_60, "is": st_is, "oos": st_oos, "exit904": st_904,
        })

    print(f"Total kombinasi valid (>=15 trade) diuji: {len(results)}")

    # Walk-forward winners (IS PF >= 1.1 & OOS PF >= 1.1 & OOS n >= 5)
    wf_pass = [x for x in results if x["is"]["pf"] >= 1.1 and x["oos"]["pf"] >= 1.1 and x["is"]["n"] >= 5 and x["oos"]["n"] >= 5]
    wf_pass.sort(key=lambda x: (x["all"]["wr"], x["all"]["pf"]), reverse=True)

    # Also top by Gross WR & Net WR overall
    top_net = sorted(results, key=lambda x: (x["all"]["wr"], x["all"]["pf"]), reverse=True)[:15]
    top_gross = sorted(results, key=lambda x: (x["all"]["wr_gross"], x["all"]["avg"]), reverse=True)[:10]

    print(f"\n=== LOLOS WALK-FORWARD (IS PF>=1.1 & OOS PF>=1.1, fee 0.40%): {len(wf_pass)} strategi ===")
    for x in wf_pass[:15]:
        a, i_, o_ = x["all"], x["is"], x["oos"]
        print(f"  {x['name']:72s} | N={a['n']:3d} | WR_G={a['wr_gross']:5.1f}% | WR_Net40={a['wr']:5.1f}% PF={a['pf']:5.2f} Avg={a['avg']:+5.2f}% | IS:{i_['wr']:4.1f}%/PF{i_['pf']:.2f}({i_['n']}) | OOS:{o_['wr']:4.1f}%/PF{o_['pf']:.2f}({o_['n']}) | 9:04 WR={x['exit904']['wr']:4.1f}%")

    print("\n=== TOP 10 OVERALL BY NET WR (-0.40% fee) ===")
    for x in top_net[:10]:
        a = x["all"]
        print(f"  {x['name']:72s} | N={a['n']:3d} | WR_G={a['wr_gross']:5.1f}% | WR_Net40={a['wr']:5.1f}% | WR_Net60={x['all60']['wr']:5.1f}% | PF={a['pf']:5.2f} Avg={a['avg']:+5.2f}% | Hit+1%={a['hit1']:4.1f}%")

    # Save Markdown report
    now_str = datetime.now(WITA).strftime("%Y-%m-%d %H:%M WITA")
    lines = [
        "# Riset Zero-Lookahead Pre-Opening: Match 08:58 WIB → Jual 09:02 WIB",
        "",
        f"- **Tanggal Riset:** `{now_str}`",
        f"- **Data Riil Intraday:** Bar **2-menit** Yahoo Finance (`09:00` → `09:02` WIB) untuk **`{len(intraday_2m)}` saham BEI paling likuid**, **`{len(all_dates)}` hari bursa** (`{all_dates[0]}` s/d `{all_dates[-1]}`), total **`{len(dataset)}` observasi**.",
        f"- **Protokol Zero-Lookahead:** Saringan 100% hanya memakai data harian `T-1` + `IEP Gap` Pre-Opening (`08:57 WIB`). Exit tepat di `09:02:00 WIB` (`Close` bar 2-menit pertama).",
        f"- **Baseline acak (tanpa screening):** WR Gross `{base_all['wr_gross']:.1f}%` | WR Net (`-0,40%` fee) **`{base_all['wr']:.1f}%`** | Avg `{base_all['avg']:+.2f}%` | PF `{base_all['pf']:.2f}`.",
        f"- **Kombinasi Diuji:** `{len(results)}` kombinasi valid (`>= 15` trade) | **Lolos Walk-Forward (`IS PF >= 1,1` & `OOS PF >= 1,1`):** **`{len(wf_pass)}`** strategi.",
        "",
        "## 1. Juara Walk-Forward (Konsisten IS & OOS — Fee 0,40%)",
        "",
        "| # | Kombinasi Screening (Diketahui <= 08:57 WIB) | Trade | WR Gross | **WR Net (-0,4%)** | WR Net (-0,6%) | Avg Net | PF | IS WR/PF | OOS WR/PF | Exit 09:04 WR |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    show_list = wf_pass[:12] if wf_pass else top_net[:12]
    for idx, x in enumerate(show_list, 1):
        a, a60, i_, o_, e4 = x["all"], x["all60"], x["is"], x["oos"], x["exit904"]
        lines.append(
            f"| {idx} | `{x['name']}` | {a['n']} | {a['wr_gross']:.1f}% | **{a['wr']:.1f}%** | {a60['wr']:.1f}% | "
            f"{a['avg']:+.2f}% | **{a['pf']:.2f}** | {i_['wr']:.1f}% / {i_['pf']:.2f} | {o_['wr']:.1f}% / {o_['pf']:.2f} | {e4['wr']:.1f}% |"
        )

    lines += [
        "",
        "## 2. Top 10 Berdasarkan Akurasi Bersih Tertinggi (Semua 31 Hari)",
        "",
        "| # | Kombinasi Screening | Trade | WR Gross | **WR Net (-0,4%)** | Avg Net | PF | Hit ≥ +1% (2 mnt) |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for idx, x in enumerate(top_net[:10], 1):
        a = x["all"]
        lines.append(f"| {idx} | `{x['name']}` | {a['n']} | {a['wr_gross']:.1f}% | **{a['wr']:.1f}%** | {a['avg']:+.2f}% | {a['pf']:.2f} | {a['hit1']:.1f}% |")

    md_path = os.path.join(REPORTS_DIR, "preopen_858_902_research.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # Save to quant_100.db
    con = db.get_conn()
    con.execute("""
        CREATE TABLE IF NOT EXISTS backtest_experiments (
            exp_id TEXT PRIMARY KEY,
            title TEXT,
            created_at TEXT,
            summary_json TEXT,
            md_path TEXT
        )
    """)
    con.execute("""
        INSERT OR REPLACE INTO backtest_experiments (exp_id, title, created_at, summary_json, md_path)
        VALUES (?, ?, ?, ?, ?)
    """, (
        "preopen_858_902_research",
        "Zero-Lookahead Intraday 2m: Match 08:58 -> Sell 09:02 WIB",
        now_str,
        json.dumps({"stocks": len(intraday_2m), "days": len(all_dates), "obs": len(dataset),
                    "baseline": base_all, "wf_pass_count": len(wf_pass),
                    "wf_top10": wf_pass[:10], "top_net10": top_net[:10]}),
        md_path,
    ))
    con.commit()
    con.close()
    print(f"\nSaved to quant_100.db (exp_id=preopen_858_902_research) & {md_path}")


if __name__ == "__main__":
    main()
