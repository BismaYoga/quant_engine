#!/usr/bin/env python3
"""
quant_engine/macro.py — Live Global & National Macro Sentiment Collector
Mengambil data live Wall Street, VIX, US 10Y Yield, Bursa Asia, Komoditas
(Minyak, Emas, Tembaga), USD/IDR, DXY, dan IHSG via curl -4 (Yahoo Finance).
"""

import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

MACRO_SYMBOLS = {
    # Wall Street (US Overnight)
    "SP500": "^GSPC",
    "NASDAQ": "^IXIC",
    "DOW": "^DJI",
    "VIX": "^VIX",
    "US10Y": "^TNX",
    # Asia
    "NIKKEI": "^N225",
    "HSI": "^HSI",
    "KOSPI": "^KS11",
    # Commodities
    "WTI_OIL": "CL=F",
    "BRENT_OIL": "BZ=F",
    "GOLD": "GC=F",
    "COPPER": "HG=F",
    # FX & Domestic
    "USDIDR": "IDR=X",
    "DXY": "DX-Y.NYB",
    "IHSG": "^JKSE",
}


def fetch_quote(symbol: str, retries: int = 2):
    hosts = ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]
    for attempt in range(retries):
        host = hosts[attempt % 2]
        url = f"https://{host}/v8/finance/chart/{symbol}?range=5d&interval=1d"
        try:
            proc = subprocess.run(
                [
                    "curl", "-4", "-sS", "--max-time", "10",
                    "-w", "\n%{http_code}",
                    "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36",
                    url,
                ],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=13,
            )
            parts = proc.stdout.rsplit("\n", 1)
            body, code = parts[0], parts[1].strip() if len(parts) == 2 else "000"
            if code != "200":
                time.sleep(1.0)
                continue
            res = json.loads(body).get("chart", {}).get("result")
            if not res:
                return None
            r0 = res[0]
            meta = r0.get("meta", {})
            closes = [c for c in r0.get("indicators", {}).get("quote", [{}])[0].get("close", []) if c is not None]
            price = float(meta.get("regularMarketPrice") or (closes[-1] if closes else 0))
            prev = float(closes[-2]) if len(closes) >= 2 else float(meta.get("chartPreviousClose") or meta.get("previousClose") or price)
            chg_pct = ((price - prev) / prev * 100.0) if prev > 0 else 0.0
            ret_5d = ((price - closes[0]) / closes[0] * 100.0) if len(closes) >= 2 and closes[0] > 0 else chg_pct
            return {"price": round(price, 3), "chg_pct": round(chg_pct, 2), "ret_5d": round(ret_5d, 2)}
        except Exception:
            time.sleep(0.8)
    return None


def collect_macro_sentiment() -> dict:
    raw = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(fetch_quote, sym): name for name, sym in MACRO_SYMBOLS.items()}
        for f in as_completed(futs):
            name = futs[f]
            res = f.result()
            if res:
                raw[name] = res

    def g(k, field="chg_pct", default=0.0):
        return raw.get(k, {}).get(field, default)

    # Composite sentiment scores (-100 to +100)
    us_score = (g("SP500") + g("NASDAQ") + g("DOW")) / 3.0 * 25.0
    vix_val = g("VIX", "price", 18.0)
    vix_score = (18.0 - vix_val) * 3.0  # lower VIX = risk-on
    asia_score = (g("NIKKEI") + g("HSI") + g("KOSPI")) / 3.0 * 25.0
    oil_score = (g("WTI_OIL") + g("BRENT_OIL")) / 2.0 * 20.0
    metal_score = (g("GOLD") + g("COPPER")) / 2.0 * 20.0
    usdidr_chg = g("USDIDR")
    fx_score = -usdidr_chg * 35.0  # Rupiah menguat (USD/IDR turun) = positif BEI
    ihsg_chg = g("IHSG")
    ihsg_5d = g("IHSG", "ret_5d")

    global_risk_on = round(max(-100.0, min(100.0, (us_score * 0.45 + asia_score * 0.30 + vix_score * 0.25))), 1)
    domestic_score = round(max(-100.0, min(100.0, ihsg_chg * 25.0 + fx_score * 0.4)), 1)

    regime = "RISK-ON" if global_risk_on >= 12 else "RISK-OFF" if global_risk_on <= -12 else "NEUTRAL"

    summary = (
        f"Global {regime} (Score {global_risk_on:+.1f}) | "
        f"US: S&P {g('SP500'):+.2f}%, Nasdaq {g('NASDAQ'):+.2f}%, VIX {vix_val:.1f} | "
        f"Asia: Nikkei {g('NIKKEI'):+.2f}%, HSI {g('HSI'):+.2f}% | "
        f"Komoditas: Oil {g('BRENT_OIL'):+.2f}%, Gold {g('GOLD'):+.2f}%, Copper {g('COPPER'):+.2f}% | "
        f"USD/IDR {g('USDIDR','price',0):,.0f} ({usdidr_chg:+.2f}%) | "
        f"IHSG {g('IHSG','price',0):,.1f} ({ihsg_chg:+.2f}%, 5D {ihsg_5d:+.2f}%)"
    )

    return {
        "quotes": raw,
        "scores": {
            "us_score": round(us_score, 2),
            "vix_score": round(vix_score, 2),
            "asia_score": round(asia_score, 2),
            "oil_score": round(oil_score, 2),
            "metal_score": round(metal_score, 2),
            "fx_score": round(fx_score, 2),
            "global_risk_on": global_risk_on,
            "domestic_score": domestic_score,
            "ihsg_chg": ihsg_chg,
            "ihsg_5d": ihsg_5d,
        },
        "regime": regime,
        "summary": summary,
    }


if __name__ == "__main__":
    m = collect_macro_sentiment()
    print(m["summary"])
