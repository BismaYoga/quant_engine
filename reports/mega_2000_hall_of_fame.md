# MEGA QUANT MARATHON — Hall of Fame (4,032 Strategi Walk-Forward BEI)

- **Waktu Kompilasi Akhir:** `2026-12-03 01:16:59 WITA`
- **Total Strategi Diuji:** **`4,032`** metode across 7 keluarga strategi
- **Validasi Anti-Overfitting:** Strict Walk-Forward — **In-Sample (`2025`)** vs **Out-of-Sample (`2026`, Bear Market IHSG `-37,9%`)**, biaya `0,60%` round-trip.

## 1. Ringkasan per Wave / Keluarga Strategi

| Wave | Keluarga Strategi | Diuji | **Lolos IS & OOS (PF≥1.1)** | Max OOS PF | Max OOS Cum |
|---:|---|---:|---:|---:|---:|
| 1 | `BSJP_NonARA` | 320 | **122** | 22.28 | +141.6% |
| 2 | `DT0D_GapDown_Reversal` | 640 | **0** | 0.79 | -63.9% |
| 3 | `DT0D_GapUp_Momentum` | 640 | **0** | 1.22 | +37.1% |
| 4 | `DT0D_MeanReversion` | 640 | **0** | 0.81 | -47.7% |
| 5 | `DT0D_Bandarmologi` | 640 | **0** | 0.72 | -17.0% |
| 6 | `DT0D_Tier_ATR_Sniper` | 640 | **0** | 0.74 | -53.1% |
| 7 | `BSJP_T1_HeadToHead` | 512 | **156** | 7.37 | +798.5% |

## 2. Top 25 Hall of Fame Keseluruhan (Lolos Train 2025 + OOS 2026)

| Rank | ID Strategi | Keluarga | Non-ARA | IS 2025 (WR/PF) | **OOS 2026 (WR / Avg / Cum / PF)** | Max DD | Parameter |
|---:|---|---|---|---:|---|---:|---|
| 1 | `W7_BSJP_T1_090` | BSJP_T1_HeadToHead | ARA-OK | 76.4% / PF 9.17 (144tr) | **72.0% / +4.22% / +661.8% / PF 7.37** (157tr) | -23.2% | `{"setup": "GAP_HOLD", "fill": false, "regime": false, "rvol": 3.0, "ibs": 90, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 2 | `W7_BSJP_T1_122` | BSJP_T1_HeadToHead | ARA-OK | 76.4% / PF 9.17 (144tr) | **72.0% / +4.22% / +661.8% / PF 7.37** (157tr) | -23.2% | `{"setup": "GAP_HOLD", "fill": false, "regime": true, "rvol": 3.0, "ibs": 90, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 3 | `W1_BSJP_FILL_186` | BSJP_NonARA | Ya | 57.5% / PF 4.20 (40tr) | **62.5% / +2.03% / +113.6% / PF 9.99** (56tr) | -5.6% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 5.0, "regime": false, "cmf": 0.05}` |
| 4 | `W1_BSJP_FILL_188` | BSJP_NonARA | Ya | 57.5% / PF 4.20 (40tr) | **62.5% / +2.03% / +113.6% / PF 9.99** (56tr) | -5.6% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 5.0, "regime": true, "cmf": 0.05}` |
| 5 | `W1_BSJP_FILL_094` | BSJP_NonARA | Ya | 47.8% / PF 3.09 (46tr) | **71.4% / +3.19% / +134.0% / PF 12.16** (42tr) | -6.3% | `{"gap": 1.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": 0.05}` |
| 6 | `W1_BSJP_FILL_096` | BSJP_NonARA | Ya | 47.8% / PF 3.09 (46tr) | **71.4% / +3.19% / +134.0% / PF 12.16** (42tr) | -6.3% | `{"gap": 1.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": 0.05}` |
| 7 | `W1_BSJP_FILL_190` | BSJP_NonARA | Ya | 50.0% / PF 3.31 (30tr) | **75.0% / +3.01% / +108.4% / PF 22.28** (36tr) | -6.4% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": 0.05}` |
| 8 | `W1_BSJP_FILL_192` | BSJP_NonARA | Ya | 50.0% / PF 3.31 (30tr) | **75.0% / +3.01% / +108.4% / PF 22.28** (36tr) | -6.4% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": 0.05}` |
| 9 | `W1_BSJP_FILL_189` | BSJP_NonARA | Ya | 52.9% / PF 3.42 (34tr) | **70.0% / +2.68% / +107.1% / PF 16.53** (40tr) | -6.4% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": -1.0}` |
| 10 | `W1_BSJP_FILL_191` | BSJP_NonARA | Ya | 52.9% / PF 3.42 (34tr) | **70.0% / +2.68% / +107.1% / PF 16.53** (40tr) | -6.4% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": -1.0}` |
| 11 | `W1_BSJP_FILL_093` | BSJP_NonARA | Ya | 48.1% / PF 3.09 (52tr) | **66.0% / +2.82% / +132.4% / PF 10.41** (47tr) | -6.3% | `{"gap": 1.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": -1.0}` |
| 12 | `W1_BSJP_FILL_095` | BSJP_NonARA | Ya | 48.1% / PF 3.09 (52tr) | **66.0% / +2.82% / +132.4% / PF 10.41** (47tr) | -6.3% | `{"gap": 1.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": -1.0}` |
| 13 | `W7_BSJP_T1_074` | BSJP_T1_HeadToHead | ARA-OK | 74.4% / PF 8.31 (168tr) | **70.3% / +3.64% / +673.2% / PF 6.20** (185tr) | -27.1% | `{"setup": "GAP_HOLD", "fill": false, "regime": false, "rvol": 1.5, "ibs": 90, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 14 | `W7_BSJP_T1_106` | BSJP_T1_HeadToHead | ARA-OK | 74.4% / PF 8.31 (168tr) | **70.3% / +3.64% / +673.2% / PF 6.20** (185tr) | -27.1% | `{"setup": "GAP_HOLD", "fill": false, "regime": true, "rvol": 1.5, "ibs": 90, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 15 | `W1_BSJP_FILL_166` | BSJP_NonARA | Ya | 44.4% / PF 2.48 (36tr) | **72.5% / +2.41% / +96.4% / PF 12.19** (40tr) | -7.3% | `{"gap": 1.5, "ibs": 85, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": 0.05}` |
| 16 | `W1_BSJP_FILL_168` | BSJP_NonARA | Ya | 44.4% / PF 2.48 (36tr) | **72.5% / +2.41% / +96.4% / PF 12.19** (40tr) | -7.3% | `{"gap": 1.5, "ibs": 85, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": 0.05}` |
| 17 | `W7_BSJP_T1_082` | BSJP_T1_HeadToHead | ARA-OK | 74.0% / PF 7.25 (154tr) | **71.0% / +3.62% / +611.0% / PF 6.51** (169tr) | -18.2% | `{"setup": "GAP_HOLD", "fill": false, "regime": false, "rvol": 3.0, "ibs": 80, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 18 | `W7_BSJP_T1_114` | BSJP_T1_HeadToHead | ARA-OK | 74.0% / PF 7.25 (154tr) | **71.0% / +3.62% / +611.0% / PF 6.51** (169tr) | -18.2% | `{"setup": "GAP_HOLD", "fill": false, "regime": true, "rvol": 3.0, "ibs": 80, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 19 | `W1_BSJP_FILL_286` | BSJP_NonARA | Ya | 54.5% / PF 2.38 (22tr) | **74.2% / +3.10% / +96.0% / PF 20.03** (31tr) | -13.6% | `{"gap": 2.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": 0.05}` |
| 20 | `W1_BSJP_FILL_288` | BSJP_NonARA | Ya | 54.5% / PF 2.38 (22tr) | **74.2% / +3.10% / +96.0% / PF 20.03** (31tr) | -13.6% | `{"gap": 2.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": 0.05}` |
| 21 | `W1_BSJP_FILL_282` | BSJP_NonARA | Ya | 58.1% / PF 2.57 (31tr) | **65.3% / +2.32% / +113.8% / PF 11.55** (49tr) | -17.4% | `{"gap": 2.0, "ibs": 90, "rvol": 3.5, "tb": 5.0, "regime": false, "cmf": 0.05}` |
| 22 | `W1_BSJP_FILL_284` | BSJP_NonARA | Ya | 58.1% / PF 2.57 (31tr) | **65.3% / +2.32% / +113.8% / PF 11.55** (49tr) | -17.4% | `{"gap": 2.0, "ibs": 90, "rvol": 3.5, "tb": 5.0, "regime": true, "cmf": 0.05}` |
| 23 | `W1_BSJP_FILL_258` | BSJP_NonARA | Ya | 51.4% / PF 2.54 (37tr) | **65.4% / +2.16% / +112.6% / PF 10.89** (52tr) | -17.8% | `{"gap": 2.0, "ibs": 85, "rvol": 3.5, "tb": 5.0, "regime": false, "cmf": 0.05}` |
| 24 | `W1_BSJP_FILL_260` | BSJP_NonARA | Ya | 51.4% / PF 2.54 (37tr) | **65.4% / +2.16% / +112.6% / PF 10.89** (52tr) | -17.8% | `{"gap": 2.0, "ibs": 85, "rvol": 3.5, "tb": 5.0, "regime": true, "cmf": 0.05}` |
| 25 | `W1_BSJP_FILL_285` | BSJP_NonARA | Ya | 59.3% / PF 2.61 (27tr) | **68.6% / +2.70% / +94.6% / PF 14.82** (35tr) | -14.2% | `{"gap": 2.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": -1.0}` |

## 3. Top 20 Terbaik BSJP Sore -> Besok (T+1 Open / Close — Lolos IS & OOS)

| Rank | ID Strategi | Keluarga | IS 2025 (WR/PF) | **OOS 2026 (WR / Avg / Cum / PF)** | Max DD | Parameter |
|---:|---|---|---:|---|---:|---|
| 1 | `W7_BSJP_T1_090` | BSJP_T1_HeadToHead | 76.4% / PF 9.17 (144tr) | **72.0% / +4.22% / +661.8% / PF 7.37** (157tr) | -23.2% | `{"setup": "GAP_HOLD", "fill": false, "regime": false, "rvol": 3.0, "ibs": 90, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 2 | `W7_BSJP_T1_122` | BSJP_T1_HeadToHead | 76.4% / PF 9.17 (144tr) | **72.0% / +4.22% / +661.8% / PF 7.37** (157tr) | -23.2% | `{"setup": "GAP_HOLD", "fill": false, "regime": true, "rvol": 3.0, "ibs": 90, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 3 | `W1_BSJP_FILL_186` | BSJP_NonARA | 57.5% / PF 4.20 (40tr) | **62.5% / +2.03% / +113.6% / PF 9.99** (56tr) | -5.6% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 5.0, "regime": false, "cmf": 0.05}` |
| 4 | `W1_BSJP_FILL_188` | BSJP_NonARA | 57.5% / PF 4.20 (40tr) | **62.5% / +2.03% / +113.6% / PF 9.99** (56tr) | -5.6% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 5.0, "regime": true, "cmf": 0.05}` |
| 5 | `W1_BSJP_FILL_094` | BSJP_NonARA | 47.8% / PF 3.09 (46tr) | **71.4% / +3.19% / +134.0% / PF 12.16** (42tr) | -6.3% | `{"gap": 1.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": 0.05}` |
| 6 | `W1_BSJP_FILL_096` | BSJP_NonARA | 47.8% / PF 3.09 (46tr) | **71.4% / +3.19% / +134.0% / PF 12.16** (42tr) | -6.3% | `{"gap": 1.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": 0.05}` |
| 7 | `W1_BSJP_FILL_190` | BSJP_NonARA | 50.0% / PF 3.31 (30tr) | **75.0% / +3.01% / +108.4% / PF 22.28** (36tr) | -6.4% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": 0.05}` |
| 8 | `W1_BSJP_FILL_192` | BSJP_NonARA | 50.0% / PF 3.31 (30tr) | **75.0% / +3.01% / +108.4% / PF 22.28** (36tr) | -6.4% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": 0.05}` |
| 9 | `W1_BSJP_FILL_189` | BSJP_NonARA | 52.9% / PF 3.42 (34tr) | **70.0% / +2.68% / +107.1% / PF 16.53** (40tr) | -6.4% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": -1.0}` |
| 10 | `W1_BSJP_FILL_191` | BSJP_NonARA | 52.9% / PF 3.42 (34tr) | **70.0% / +2.68% / +107.1% / PF 16.53** (40tr) | -6.4% | `{"gap": 1.5, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": -1.0}` |
| 11 | `W1_BSJP_FILL_093` | BSJP_NonARA | 48.1% / PF 3.09 (52tr) | **66.0% / +2.82% / +132.4% / PF 10.41** (47tr) | -6.3% | `{"gap": 1.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": -1.0}` |
| 12 | `W1_BSJP_FILL_095` | BSJP_NonARA | 48.1% / PF 3.09 (52tr) | **66.0% / +2.82% / +132.4% / PF 10.41** (47tr) | -6.3% | `{"gap": 1.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": -1.0}` |
| 13 | `W7_BSJP_T1_074` | BSJP_T1_HeadToHead | 74.4% / PF 8.31 (168tr) | **70.3% / +3.64% / +673.2% / PF 6.20** (185tr) | -27.1% | `{"setup": "GAP_HOLD", "fill": false, "regime": false, "rvol": 1.5, "ibs": 90, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 14 | `W7_BSJP_T1_106` | BSJP_T1_HeadToHead | 74.4% / PF 8.31 (168tr) | **70.3% / +3.64% / +673.2% / PF 6.20** (185tr) | -27.1% | `{"setup": "GAP_HOLD", "fill": false, "regime": true, "rvol": 1.5, "ibs": 90, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 15 | `W1_BSJP_FILL_166` | BSJP_NonARA | 44.4% / PF 2.48 (36tr) | **72.5% / +2.41% / +96.4% / PF 12.19** (40tr) | -7.3% | `{"gap": 1.5, "ibs": 85, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": 0.05}` |
| 16 | `W1_BSJP_FILL_168` | BSJP_NonARA | 44.4% / PF 2.48 (36tr) | **72.5% / +2.41% / +96.4% / PF 12.19** (40tr) | -7.3% | `{"gap": 1.5, "ibs": 85, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": 0.05}` |
| 17 | `W7_BSJP_T1_082` | BSJP_T1_HeadToHead | 74.0% / PF 7.25 (154tr) | **71.0% / +3.62% / +611.0% / PF 6.51** (169tr) | -18.2% | `{"setup": "GAP_HOLD", "fill": false, "regime": false, "rvol": 3.0, "ibs": 80, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 18 | `W7_BSJP_T1_114` | BSJP_T1_HeadToHead | 74.0% / PF 7.25 (154tr) | **71.0% / +3.62% / +611.0% / PF 6.51** (169tr) | -18.2% | `{"setup": "GAP_HOLD", "fill": false, "regime": true, "rvol": 3.0, "ibs": 80, "tb": 5.0, "exit": "t1_open", "top_k": 2}` |
| 19 | `W1_BSJP_FILL_286` | BSJP_NonARA | 54.5% / PF 2.38 (22tr) | **74.2% / +3.10% / +96.0% / PF 20.03** (31tr) | -13.6% | `{"gap": 2.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": false, "cmf": 0.05}` |
| 20 | `W1_BSJP_FILL_288` | BSJP_NonARA | 54.5% / PF 2.38 (22tr) | **74.2% / +3.10% / +96.0% / PF 20.03** (31tr) | -13.6% | `{"gap": 2.0, "ibs": 90, "rvol": 3.5, "tb": 15.0, "regime": true, "cmf": 0.05}` |

## 4. Top 25 Terbaik Day Trade 0-Hari (Dari 3,200 Metode Beli Open -> Jual Hari yang Sama)

| Rank | ID Strategi | IS 2025 (WR/PF) | **OOS 2026 (WR / Avg / Cum / PF)** | Max DD | Parameter |
|---:|---|---:|---|---:|---|
| 1 | `W3_DT_GAPUP_291` | 35.7% / PF 0.72 (70tr) | **40.0% / +0.57% / +37.1% / PF 1.22** (65tr) | -102.0% | `{"gap": [1.0, 3.0], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 15.0, "sl": null, "tp": null, "top_k": 1}` |
| 2 | `W3_DT_GAPUP_311` | 35.7% / PF 0.72 (70tr) | **40.0% / +0.57% / +37.1% / PF 1.22** (65tr) | -102.0% | `{"gap": [1.0, 3.0], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 15.0, "sl": null, "tp": null, "top_k": 1}` |
| 3 | `W3_DT_GAPUP_292` | 40.0% / PF 0.80 (70tr) | **43.1% / +0.40% / +26.1% / PF 1.16** (65tr) | -110.1% | `{"gap": [1.0, 3.0], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 15.0, "sl": null, "tp": null, "top_k": 2}` |
| 4 | `W3_DT_GAPUP_312` | 40.0% / PF 0.80 (70tr) | **43.1% / +0.40% / +26.1% / PF 1.16** (65tr) | -110.1% | `{"gap": [1.0, 3.0], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 15.0, "sl": null, "tp": null, "top_k": 2}` |
| 5 | `W3_DT_GAPUP_451` | 40.0% / PF 0.95 (55tr) | **45.5% / -0.02% / -1.1% / PF 0.99** (55tr) | -102.3% | `{"gap": [1.5, 4.5], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 15.0, "sl": null, "tp": null, "top_k": 1}` |
| 6 | `W3_DT_GAPUP_471` | 40.0% / PF 0.95 (55tr) | **45.5% / -0.02% / -1.1% / PF 0.99** (55tr) | -102.3% | `{"gap": [1.5, 4.5], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 15.0, "sl": null, "tp": null, "top_k": 1}` |
| 7 | `W3_DT_GAPUP_452` | 41.8% / PF 0.93 (55tr) | **43.6% / -0.14% / -7.7% / PF 0.96** (55tr) | -98.3% | `{"gap": [1.5, 4.5], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 15.0, "sl": null, "tp": null, "top_k": 2}` |
| 8 | `W3_DT_GAPUP_472` | 41.8% / PF 0.93 (55tr) | **43.6% / -0.14% / -7.7% / PF 0.96** (55tr) | -98.3% | `{"gap": [1.5, 4.5], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 15.0, "sl": null, "tp": null, "top_k": 2}` |
| 9 | `W3_DT_GAPUP_131` | 31.1% / PF 0.52 (103tr) | **35.4% / -0.14% / -11.2% / PF 0.95** (82tr) | -170.3% | `{"gap": [0.5, 2.0], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 15.0, "sl": null, "tp": null, "top_k": 1}` |
| 10 | `W3_DT_GAPUP_151` | 31.1% / PF 0.52 (103tr) | **35.4% / -0.14% / -11.2% / PF 0.95** (82tr) | -170.3% | `{"gap": [0.5, 2.0], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 15.0, "sl": null, "tp": null, "top_k": 1}` |
| 11 | `W3_DT_GAPUP_132` | 34.0% / PF 0.56 (103tr) | **36.6% / -0.26% / -21.4% / PF 0.89** (82tr) | -163.1% | `{"gap": [0.5, 2.0], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 15.0, "sl": null, "tp": null, "top_k": 2}` |
| 12 | `W3_DT_GAPUP_152` | 34.0% / PF 0.56 (103tr) | **36.6% / -0.26% / -21.4% / PF 0.89** (82tr) | -163.1% | `{"gap": [0.5, 2.0], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 15.0, "sl": null, "tp": null, "top_k": 2}` |
| 13 | `W3_DT_GAPUP_442` | 37.7% / PF 0.80 (69tr) | **38.4% / -0.43% / -31.1% / PF 0.88** (73tr) | -111.6% | `{"gap": [1.5, 4.5], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 5.0, "sl": null, "tp": null, "top_k": 2}` |
| 14 | `W3_DT_GAPUP_462` | 37.7% / PF 0.80 (69tr) | **38.4% / -0.43% / -31.1% / PF 0.88** (73tr) | -111.6% | `{"gap": [1.5, 4.5], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 5.0, "sl": null, "tp": null, "top_k": 2}` |
| 15 | `W3_DT_GAPUP_281` | 31.0% / PF 0.63 (84tr) | **37.5% / -0.41% / -33.1% / PF 0.87** (80tr) | -175.0% | `{"gap": [1.0, 3.0], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 5.0, "sl": null, "tp": null, "top_k": 1}` |
| 16 | `W3_DT_GAPUP_301` | 31.0% / PF 0.63 (84tr) | **37.5% / -0.41% / -33.1% / PF 0.87** (80tr) | -175.0% | `{"gap": [1.0, 3.0], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 5.0, "sl": null, "tp": null, "top_k": 1}` |
| 17 | `W3_DT_GAPUP_441` | 34.8% / PF 0.82 (69tr) | **38.4% / -0.65% / -47.6% / PF 0.84** (73tr) | -146.7% | `{"gap": [1.5, 4.5], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 5.0, "sl": null, "tp": null, "top_k": 1}` |
| 18 | `W3_DT_GAPUP_461` | 34.8% / PF 0.82 (69tr) | **38.4% / -0.65% / -47.6% / PF 0.84** (73tr) | -146.7% | `{"gap": [1.5, 4.5], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 5.0, "sl": null, "tp": null, "top_k": 1}` |
| 19 | `W4_DT_REV_251` | 36.0% / PF 0.70 (164tr) | **38.9% / -0.36% / -47.7% / PF 0.81** (131tr) | -158.6% | `{"setup": "RED3_STREAK", "ma50": true, "regime": false, "gap": [-3.0, 0.5], "tb": 15.0, "sl": null, "tp": null, "top_k": 1}` |
| 20 | `W4_DT_REV_291` | 36.0% / PF 0.70 (164tr) | **38.9% / -0.36% / -47.7% / PF 0.81** (131tr) | -158.6% | `{"setup": "RED3_STREAK", "ma50": true, "regime": true, "gap": [-3.0, 0.5], "tb": 15.0, "sl": null, "tp": null, "top_k": 1}` |
| 21 | `W3_DT_GAPUP_282` | 35.7% / PF 0.73 (84tr) | **40.0% / -0.60% / -48.0% / PF 0.81** (80tr) | -139.6% | `{"gap": [1.0, 3.0], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 5.0, "sl": null, "tp": null, "top_k": 2}` |
| 22 | `W3_DT_GAPUP_302` | 35.7% / PF 0.73 (84tr) | **40.0% / -0.60% / -48.0% / PF 0.81** (80tr) | -139.6% | `{"gap": [1.0, 3.0], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 5.0, "sl": null, "tp": null, "top_k": 2}` |
| 23 | `W3_DT_GAPUP_121` | 30.5% / PF 0.51 (118tr) | **35.5% / -0.57% / -61.1% / PF 0.80** (107tr) | -261.0% | `{"gap": [0.5, 2.0], "rvol": 2.5, "ibs": 85, "regime": false, "tb": 5.0, "sl": null, "tp": null, "top_k": 1}` |
| 24 | `W3_DT_GAPUP_141` | 30.5% / PF 0.51 (118tr) | **35.5% / -0.57% / -61.1% / PF 0.80** (107tr) | -261.0% | `{"gap": [0.5, 2.0], "rvol": 2.5, "ibs": 85, "regime": true, "tb": 5.0, "sl": null, "tp": null, "top_k": 1}` |
| 25 | `W2_DT_GAPDN_532` | 42.2% / PF 0.60 (102tr) | **43.3% / -0.48% / -63.9% / PF 0.79** (134tr) | -185.4% | `{"gap": [-5.0, -1.5], "ma20": false, "regime": false, "cmf": 0.1, "tb": 15.0, "sl": null, "tp": null, "top_k": 2}` |