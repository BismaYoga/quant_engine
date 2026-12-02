# Uji Day Trading (0 Risiko Overnight) pada Saham Institusi KSEI

- **Waktu Analisis:** `2026-12-02 23:29:44 WITA`
- **Bagian A (8 Bulan, Mar–Nov 2026):** Day Trade `Open -> Close` pada Watchlist Akumulasi Institusi KSEI (`Δ Inst >= +0.3%`, Likuid `>= Rp 10M`, biaya `0.60%`).
- **Bagian B (60 Hari Intraday 15-Menit Asli, `15` saham Institusi KSEI):** `ORB-15`, `VWAP Pullback`, & `Morning Flush Reversal` (biaya `0.45%` round-trip, konservatif SL dicek sebelum TP).

## Bagian A — Day Trade Harian (Open -> Close, 8 Bulan Mar–Nov 2026)

| Metode Day Trade | Win Rate Net | Avg Net | Cum Net | **Profit Factor** | Trade |
|---|---:|---:|---:|---:|---:|
| `DT01_KSEI_GapDown_BuyOpen` | **44.8%** | -0.13% | -14.0% | **0.92** | 105 |
| `DT06_KSEI_HighVol_Cont` | **25.6%** | -0.96% | -86.7% | **0.70** | 90 |
| `DT02_KSEI_GapUp_BuyOpen` | **31.0%** | -1.12% | -597.9% | **0.50** | 533 |
| `DT03_KSEI_PrevRed_Rebound` | **38.6%** | -1.07% | -315.1% | **0.42** | 295 |
| `DT04_KSEI_PrevRed_TP2_SL3` | **45.8%** | -0.90% | -266.8% | **0.37** | 295 |
| `DT05_KSEI_GapDown_TP2_SL3` | **45.7%** | -1.07% | -112.6% | **0.35** | 105 |

## Bagian B — Day Trade Intraday 15-Menit Asli (60 Hari Terakhir, 15 Saham Institusi KSEI)

| Metode Intraday 15m | Win Rate Net | Avg Net | Cum Net | **Profit Factor** | Trade |
|---|---:|---:|---:|---:|---:|
| `INT05_ORB15_EOD_NoTP` | **24.2%** | -0.70% | -193.7% | **0.42** | 277 |
| `INT03_VWAP_Pullback_TP1.5` | **34.7%** | -0.60% | -257.6% | **0.33** | 430 |
| `INT02_ORB15_TP2.0_SL1.5` | **27.8%** | -0.79% | -219.3% | **0.31** | 277 |
| `INT01_ORB15_TP1.5_SL1.5` | **31.8%** | -0.80% | -220.6% | **0.28** | 277 |
| `INT04_MorningDip_Reclaim` | **30.6%** | -0.86% | -156.7% | **0.24** | 183 |