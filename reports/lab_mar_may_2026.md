# Lab Multi-Bulan — Periode Maret–Mei 2026 (Musim Dividen)

- **Periode:** `2026-03-02 -> 2026-05-29` (54 hari bursa) | **Universe:** `919` saham BEI | **Zero Lookahead**
- **Tembus WR >= 80% (min 10 trades):** `2` strategi

| Rank | Strategi | Trades | WR (%) | Intraday >=+1% | Avg Ret | Kumulatif | Profit Factor | Max DD |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `S02_GapUpHold_Regime_Top2_TP1.5` | 24 | **91.7%** | 95.8% | +3.92% | +47.01% | 25.16 | -1.25% |
| 2 | `S10_UltraLiquid_GapHold_Top1_TP1` | 30 | **83.3%** | 83.3% | +1.35% | +40.64% | 3.32 | -7.00% |
| 3 | `S01_GapUpHold_Top2_TP1` | 64 | 76.6% | 76.6% | +1.84% | +58.83% | 5.43 | -5.50% |
| 4 | `S07_HighATR_Momentum_Top2_TP1.5` | 62 | 75.8% | 79.0% | +2.49% | +77.06% | 5.88 | -5.25% |
| 5 | `S03_MultiPillar4_Top2_TP1.5` | 24 | 70.8% | 70.8% | +1.36% | +16.37% | 3.22 | -3.00% |
| 6 | `S06_3RedDays_Support_T3_TP1.5` | 56 | 55.4% | 83.9% | -0.72% | -20.88% | 0.51 | -25.92% |
| 7 | `S12_Baseline_CloseOnly_Top2` | 24 | 54.2% | 79.2% | +2.26% | +27.14% | 1.65 | -19.12% |
| 8 | `S08_HammerReversal_T3_TP2` | 62 | 46.8% | 58.1% | -0.07% | -2.11% | 0.95 | -31.06% |
| 9 | `S04_ConnorsRSI2_Uptrend_T3_TP1.5` | 53 | 45.3% | 71.7% | -1.34% | -37.61% | 0.23 | -37.61% |
| 10 | `S11_ConnorsRSI2_T5_TP2` | 51 | 43.1% | 70.6% | -1.81% | -47.09% | 0.17 | -47.09% |
| 11 | `S09_Breakout20D_VolSurge_T3_TP2` | 24 | 33.3% | 79.2% | -0.48% | -5.71% | 0.77 | -13.38% |
| 12 | `S05_ConnorsRSI2_Regime_T3_TP2` | 11 | 27.3% | 63.6% | -2.16% | -12.79% | 0.00 | -12.79% |

## Catatan & Insight
- Strategi WR tertinggi: `S02_GapUpHold_Regime_Top2_TP1.5` (91.7% WR, 24 trades, PF 25.16, Cum +47.01%).
- Semua sinyal dihitung strict causal <= hari T; eksekusi & exit diukur pada T+1..T+max_days.
