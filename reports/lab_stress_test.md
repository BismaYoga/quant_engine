# Lab Stress Test — Realistis Fee BEI (0.15%+0.25%) + Slippage (0.20%) = 0.60%/Trade

- Semua strategi diuji pada **9 bulan penuh (Mar–Des 2026, 919 saham BEI)** setelah dipotong biaya transaksi realistis **`0,60%` round-trip**.

| Rank | Strategi | Trades | WR (%) | Intraday >=+1% | Avg Ret | Kumulatif | Profit Factor | Max DD |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `S07_HighATR_Momentum_Top2_TP1.5` | 306 | 75.8% | 78.4% | +2.45% | +385.95% | 6.59 | -6.09% |
| 2 | `S01_GapUpHold_Top2_TP1` | 320 | 76.2% | 75.9% | +1.27% | +203.27% | 4.33 | -5.50% |
| 3 | `S10_UltraLiquid_GapHold_Top1_TP1` | 154 | 76.0% | 76.0% | +1.15% | +177.08% | 2.63 | -11.00% |
| 4 | `S02_GapUpHold_Regime_Top2_TP1.5` | 112 | 75.9% | 79.5% | +1.46% | +81.99% | 3.76 | -5.80% |
| 5 | `S03_MultiPillar4_Top2_TP1.5` | 110 | 70.9% | 73.6% | +0.96% | +53.56% | 3.76 | -3.79% |
| 6 | `S09_Breakout20D_VolSurge_T3_TP2` | 110 | 47.3% | 79.1% | -0.26% | -14.48% | 0.51 | -18.23% |
| 7 | `S05_ConnorsRSI2_Regime_T3_TP2` | 66 | 53.0% | 65.2% | -0.73% | -32.38% | 0.32 | -26.90% |
| 8 | `S12_Baseline_CloseOnly_Top2` | 112 | 38.4% | 74.1% | -0.85% | -47.77% | 0.36 | -51.65% |
| 9 | `S08_HammerReversal_T3_TP2` | 312 | 50.0% | 60.3% | -0.46% | -56.71% | 0.48 | -40.19% |
| 10 | `S06_3RedDays_Support_T3_TP1.5` | 198 | 57.6% | 77.8% | -1.15% | -125.94% | 0.24 | -68.08% |
| 11 | `S04_ConnorsRSI2_Uptrend_T3_TP1.5` | 224 | 50.4% | 69.2% | -1.50% | -189.50% | 0.15 | -121.81% |
| 12 | `S11_ConnorsRSI2_T5_TP2` | 210 | 53.8% | 68.1% | -1.53% | -190.32% | 0.17 | -124.71% |

## Catatan & Insight
- Strategi paling tahan banting setelah fee & slippage: `S07_HighATR_Momentum_Top2_TP1.5` (WR 75.8%, Net Avg +2.45%/trade, Net Cum +385.95%).
