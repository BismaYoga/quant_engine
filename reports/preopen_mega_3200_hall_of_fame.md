# Hall of Fame: 3.200 Strategi Pre-Opening (Match 08:58 WIB → Sell 09:02 WIB)

- **Tanggal Selesai:** `2026-12-03 03:26 WITA`
- **Data Riil Intraday:** Bar **2-menit** Yahoo Finance untuk **`242` saham likuid BEI**, **`31` hari bursa** (`2026-10-21` s/d `2026-12-02`), total **`6868` observasi**.
- **Total Kombinasi Diuji:** `3.200` strategi (`5` wave × `640`) | **Valid (`>=15` trade tersimpan):** `2386` | **Lolos Walk-Forward Ketat (`IS PF >= 1,15` & `OOS PF >= 1,15`, `N >= 20`):** **`30`** (top 30 ditampilkan).

## 1. Top 20 Juara Walk-Forward Berdasarkan Akurasi Bersih (Fee 0,40%)

| # | ID | Wave | Family | Trade | WR Gross | **WR Net (-0,4%)** | WR (-0,6%) | Avg Net | PF | IS WR/PF | OOS WR/PF | Parameter |
|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | `PO_W3_MOM_403` | W3 | Momentum_Continuation | 20 | 80.0% | **80.0%** | 75.0% | +2.42% | **8.28** | 90.0%/70.06 | 70.0%/4.33 | `{"iep": [2.0, 6.0], "ibs": 60, "rvol": 3.0, "cmf": -1.0, "fill": false, "tb": 10.0}` |
| 2 | `PO_W3_MOM_159` | W3 | Momentum_Continuation | 21 | 71.4% | **71.4%** | 57.1% | +0.76% | **2.28** | 80.0%/6.78 | 63.6%/1.18 | `{"iep": [0.5, 3.0], "ibs": 60, "rvol": 4.0, "cmf": 0.05, "fill": false, "tb": 10.0}` |
| 3 | `PO_W5_EXIT_125` | W5 | MultiExit_gross904 | 41 | 68.3% | **68.3%** | 53.7% | +0.24% | **1.54** | 72.4%/1.69 | 58.3%/1.22 | `{"iep": [-6.0, -2.0], "setup": "ATR4", "price": "GT2000", "exit": "gross904", "tb": 10.0, "top_k": 0}` |
| 4 | `PO_W3_MOM_283` | W3 | Momentum_Continuation | 22 | 68.2% | **68.2%** | 63.6% | +1.37% | **3.13** | 69.2%/7.35 | 66.7%/1.67 | `{"iep": [1.0, 4.0], "ibs": 60, "rvol": 4.0, "cmf": -1.0, "fill": false, "tb": 10.0}` |
| 5 | `PO_W5_EXIT_118` | W5 | MultiExit_gross904 | 28 | 67.9% | **67.9%** | 64.3% | +0.44% | **1.68** | 70.6%/1.58 | 63.6%/1.79 | `{"iep": [-6.0, -2.0], "setup": "ATR4", "price": "MID500_2000", "exit": "gross904", "tb": 10.0, "top_k": 2}` |
| 6 | `PO_W5_EXIT_022` | W5 | MultiExit_gross904 | 31 | 67.7% | **67.7%** | 61.3% | +0.43% | **1.70** | 70.6%/1.58 | 64.3%/1.81 | `{"iep": [-6.0, -2.0], "setup": "ANY", "price": "MID500_2000", "exit": "gross904", "tb": 10.0, "top_k": 2}` |
| 7 | `PO_W3_MOM_153` | W3 | Momentum_Continuation | 27 | 66.7% | **66.7%** | 55.6% | +0.85% | **2.94** | 68.4%/3.87 | 62.5%/1.95 | `{"iep": [0.5, 3.0], "ibs": 60, "rvol": 4.0, "cmf": -1.0, "fill": true, "tb": 10.0}` |
| 8 | `PO_W3_MOM_156` | W3 | Momentum_Continuation | 24 | 66.7% | **66.7%** | 54.2% | +0.68% | **2.45** | 64.7%/3.33 | 71.4%/1.42 | `{"iep": [0.5, 3.0], "ibs": 60, "rvol": 4.0, "cmf": -1.0, "fill": false, "tb": 30.0}` |
| 9 | `PO_W4_MACRO_079` | W4 | Macro_KSEI_Volatility | 23 | 65.2% | **65.2%** | 52.2% | +0.50% | **2.12** | 75.0%/1.66 | 54.5%/2.62 | `{"iep": [-6.0, -1.5], "macro": "SP_DN", "trend": "KSEI_POS", "atr_min": 7.5, "tb": 10.0}` |
| 10 | `PO_W4_MACRO_077` | W4 | Macro_KSEI_Volatility | 24 | 62.5% | **62.5%** | 50.0% | +0.47% | **2.04** | 69.2%/1.55 | 54.5%/2.62 | `{"iep": [-6.0, -1.5], "macro": "SP_DN", "trend": "KSEI_POS", "atr_min": 5.0, "tb": 10.0}` |
| 11 | `PO_W4_MACRO_030` | W4 | Macro_KSEI_Volatility | 48 | 64.6% | **62.5%** | 52.1% | +0.31% | **1.76** | 65.6%/2.37 | 56.2%/1.16 | `{"iep": [-6.0, -1.5], "macro": "ANY", "trend": "OBV_UP", "atr_min": 5.0, "tb": 35.0}` |
| 12 | `PO_W1_FLUSH_106` | W1 | Panic_Flush_Snapback | 23 | 60.9% | **60.9%** | 52.2% | +0.31% | **1.45** | 64.7%/1.28 | 50.0%/2.29 | `{"iep": [-8.0, -2.0], "rvol": 2.5, "rsi_max": 55.0, "price": "ANY", "tb": 25.0}` |
| 13 | `PO_W2_OVERSOLD_539` | W2 | Oversold_IEP_Burst | 25 | 60.0% | **60.0%** | 56.0% | +0.82% | **2.49** | 61.1%/3.27 | 57.1%/1.57 | `{"iep": [0.5, 4.0], "oversold": "RET5_M3", "rvol": 3.0, "price": "LT500", "tb": 10.0}` |
| 14 | `PO_W4_MACRO_032` | W4 | Macro_KSEI_Volatility | 37 | 62.2% | **59.5%** | 51.4% | +0.18% | **1.39** | 60.9%/1.37 | 57.1%/1.42 | `{"iep": [-6.0, -1.5], "macro": "ANY", "trend": "OBV_UP", "atr_min": 7.5, "tb": 35.0}` |
| 15 | `PO_W5_EXIT_034` | W5 | MultiExit_gross902 | 32 | 59.4% | **59.4%** | 53.1% | +0.81% | **2.68** | 70.0%/2.94 | 41.7%/2.36 | `{"iep": [-6.0, -2.0], "setup": "RET5_M4", "price": "ANY", "exit": "gross902", "tb": 10.0, "top_k": 2}` |
| 16 | `PO_W4_MACRO_010` | W4 | Macro_KSEI_Volatility | 31 | 61.3% | **58.1%** | 48.4% | +0.20% | **1.46** | 56.0%/1.18 | 66.7%/8.05 | `{"iep": [-6.0, -1.5], "macro": "ANY", "trend": "KSEI_POS", "atr_min": 0.0, "tb": 35.0}` |
| 17 | `PO_W4_MACRO_012` | W4 | Macro_KSEI_Volatility | 31 | 61.3% | **58.1%** | 48.4% | +0.20% | **1.46** | 56.0%/1.18 | 66.7%/8.05 | `{"iep": [-6.0, -1.5], "macro": "ANY", "trend": "KSEI_POS", "atr_min": 3.0, "tb": 35.0}` |
| 18 | `PO_W4_MACRO_028` | W4 | Macro_KSEI_Volatility | 57 | 61.4% | **57.9%** | 47.4% | +0.25% | **1.62** | 61.1%/2.05 | 52.4%/1.19 | `{"iep": [-6.0, -1.5], "macro": "ANY", "trend": "OBV_UP", "atr_min": 3.0, "tb": 35.0}` |
| 19 | `PO_W1_FLUSH_074` | W1 | Panic_Flush_Snapback | 38 | 60.5% | **57.9%** | 52.6% | +0.31% | **1.52** | 60.7%/1.40 | 50.0%/1.93 | `{"iep": [-8.0, -2.0], "rvol": 1.8, "rsi_max": 55.0, "price": "ANY", "tb": 25.0}` |
| 20 | `PO_W5_EXIT_057` | W5 | MultiExit_gross902 | 26 | 57.7% | **57.7%** | 46.2% | +0.45% | **2.00** | 63.2%/2.30 | 42.9%/1.19 | `{"iep": [-6.0, -2.0], "setup": "RET5_M4", "price": "GT2000", "exit": "gross902", "tb": 10.0, "top_k": 0}` |

## 2. Top 10 Juara Walk-Forward Berdasarkan Profit Factor Tertinggi

| # | ID | Family | Trade | WR Net | Avg Net | **PF** | IS WR/PF | OOS WR/PF | Parameter |
|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| 1 | `PO_W3_MOM_403` | Momentum_Continuation | 20 | 80.0% | +2.42% | **8.28** | 90.0%/70.06 | 70.0%/4.33 | `{"iep": [2.0, 6.0], "ibs": 60, "rvol": 3.0, "cmf": -1.0, "fill": false, "tb": 10.0}` |
| 2 | `PO_W3_MOM_283` | Momentum_Continuation | 22 | 68.2% | +1.37% | **3.13** | 69.2%/7.35 | 66.7%/1.67 | `{"iep": [1.0, 4.0], "ibs": 60, "rvol": 4.0, "cmf": -1.0, "fill": false, "tb": 10.0}` |
| 3 | `PO_W3_MOM_153` | Momentum_Continuation | 27 | 66.7% | +0.85% | **2.94** | 68.4%/3.87 | 62.5%/1.95 | `{"iep": [0.5, 3.0], "ibs": 60, "rvol": 4.0, "cmf": -1.0, "fill": true, "tb": 10.0}` |
| 4 | `PO_W5_EXIT_034` | MultiExit_gross902 | 32 | 59.4% | +0.81% | **2.68** | 70.0%/2.94 | 41.7%/2.36 | `{"iep": [-6.0, -2.0], "setup": "RET5_M4", "price": "ANY", "exit": "gross902", "tb": 10.0, "top_k": 2}` |
| 5 | `PO_W2_OVERSOLD_539` | Oversold_IEP_Burst | 25 | 60.0% | +0.82% | **2.49** | 61.1%/3.27 | 57.1%/1.57 | `{"iep": [0.5, 4.0], "oversold": "RET5_M3", "rvol": 3.0, "price": "LT500", "tb": 10.0}` |
| 6 | `PO_W3_MOM_156` | Momentum_Continuation | 24 | 66.7% | +0.68% | **2.45** | 64.7%/3.33 | 71.4%/1.42 | `{"iep": [0.5, 3.0], "ibs": 60, "rvol": 4.0, "cmf": -1.0, "fill": false, "tb": 30.0}` |
| 7 | `PO_W3_MOM_159` | Momentum_Continuation | 21 | 71.4% | +0.76% | **2.28** | 80.0%/6.78 | 63.6%/1.18 | `{"iep": [0.5, 3.0], "ibs": 60, "rvol": 4.0, "cmf": 0.05, "fill": false, "tb": 10.0}` |
| 8 | `PO_W3_MOM_273` | Momentum_Continuation | 27 | 55.6% | +0.79% | **2.17** | 55.6%/2.55 | 55.6%/1.78 | `{"iep": [1.0, 4.0], "ibs": 60, "rvol": 3.0, "cmf": -1.0, "fill": true, "tb": 10.0}` |
| 9 | `PO_W2_OVERSOLD_281` | Oversold_IEP_Burst | 28 | 57.1% | +0.77% | **2.15** | 54.5%/1.61 | 66.7%/4.15 | `{"iep": [1.5, 5.0], "oversold": "RET5_M3", "rvol": 3.0, "price": "ANY", "tb": 10.0}` |
| 10 | `PO_W4_MACRO_079` | Macro_KSEI_Volatility | 23 | 65.2% | +0.50% | **2.12** | 75.0%/1.66 | 54.5%/2.62 | `{"iep": [-6.0, -1.5], "macro": "SP_DN", "trend": "KSEI_POS", "atr_min": 7.5, "tb": 10.0}` |