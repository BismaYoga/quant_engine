# Walk-Forward Round 3 — Out-of-Sample Split (Okt vs Nov 2026)

- **Uji Anti-Overfitting:** Membandingkan konsistensi WR Oktober (`open_wr` col) vs November (`close_wr` col). Kolom `WR (%)` menampilkan **Worst-Month WR** (`min(Okt, Nov)`).

| Rank | Strategi | Trades | WR (%) | Intraday >=+1% | Avg Ret | Kumulatif | Profit Factor | Max DD |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `S07_HighATR_Momentum_Top2_TP1.5` | 75 | 76.3% | 80.0% | +3.39% | +138.98% | 12.42 | -3.25% |
| 2 | `S01_GapUpHold_Top2_TP1` | 84 | 75.0% | 77.2% | +2.86% | +122.01% | 4.50 | -4.00% |
| 3 | `S10_UltraLiquid_GapHold_Top1_TP1` | 39 | 68.4% | 74.2% | +1.82% | +71.16% | 2.81 | -8.17% |
| 4 | `S08_HammerReversal_T3_TP2` | 80 | 45.0% | 65.0% | +0.98% | +41.50% | 1.12 | -20.00% |
| 5 | `S11_ConnorsRSI2_T5_TP2` | 48 | 44.4% | 67.2% | -1.31% | -39.12% | 0.33 | -27.14% |
| 6 | `S06_3RedDays_Support_T3_TP1.5` | 29 | 39.1% | 78.6% | -0.75% | -19.60% | 0.12 | -21.63% |
| 7 | `S04_ConnorsRSI2_Uptrend_T3_TP1.5` | 52 | 37.5% | 66.0% | -1.24% | -41.93% | 0.15 | -32.71% |
| 8 | `S02_GapUpHold_Regime_Top2_TP1.5` | 14 | 0.0% | 42.9% | +0.69% | +9.69% | 0.00 | -4.00% |
| 9 | `S03_MultiPillar4_Top2_TP1.5` | 14 | 0.0% | 42.9% | +0.28% | +3.88% | 0.00 | -1.00% |
| 10 | `S05_ConnorsRSI2_Regime_T3_TP2` | 6 | 0.0% | 33.4% | +0.33% | +3.22% | 0.00 | -1.51% |
| 11 | `S09_Breakout20D_VolSurge_T3_TP2` | 14 | 0.0% | 35.7% | -0.71% | -9.95% | 0.00 | -9.95% |
| 12 | `S12_Baseline_CloseOnly_Top2` | 14 | 0.0% | 39.3% | -0.79% | -11.07% | 0.00 | -11.34% |

## Catatan & Insight
- Paling konsisten di kedua bulan: `S07_HighATR_Momentum_Top2_TP1.5` (Okt 76.3% | Nov 78.4% | Min PF 12.42).
