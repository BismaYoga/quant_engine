# Lab Multi-Bulan — Periode Juni–September 2026

- **Periode:** `2026-06-02 -> 2026-09-30` (84 hari bursa) | **Universe:** `919` saham BEI | **Zero Lookahead**
- **Tembus WR >= 80% (min 10 trades):** `0` strategi

| Rank | Strategi | Trades | WR (%) | Intraday >=+1% | Avg Ret | Kumulatif | Profit Factor | Max DD |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `S10_UltraLiquid_GapHold_Top1_TP1` | 81 | 75.3% | 75.3% | +1.90% | +153.62% | 3.48 | -11.00% |
| 2 | `S07_HighATR_Momentum_Top2_TP1.5` | 161 | 75.2% | 77.6% | +3.10% | +250.68% | 7.97 | -6.09% |
| 3 | `S01_GapUpHold_Top2_TP1` | 164 | 75.0% | 75.0% | +1.28% | +104.95% | 4.30 | -5.28% |
| 4 | `S03_MultiPillar4_Top2_TP1.5` | 72 | 70.8% | 72.2% | +1.82% | +66.92% | 6.29 | -3.50% |
| 5 | `S02_GapUpHold_Regime_Top2_TP1.5` | 74 | 70.3% | 73.0% | +1.59% | +58.89% | 3.57 | -5.80% |
| 6 | `S06_3RedDays_Support_T3_TP1.5` | 106 | 61.3% | 74.5% | -0.30% | -19.83% | 0.72 | -23.69% |
| 7 | `S11_ConnorsRSI2_T5_TP2` | 108 | 61.1% | 65.7% | -0.35% | -29.70% | 0.66 | -44.73% |
| 8 | `S05_ConnorsRSI2_Regime_T3_TP2` | 49 | 59.2% | 65.3% | +0.22% | +1.19% | 1.04 | -14.10% |
| 9 | `S04_ConnorsRSI2_Uptrend_T3_TP1.5` | 114 | 57.0% | 67.5% | -0.43% | -29.05% | 0.60 | -31.22% |
| 10 | `S09_Breakout20D_VolSurge_T3_TP2` | 72 | 55.6% | 80.6% | +0.95% | +34.18% | 2.15 | -10.64% |
| 11 | `S08_HammerReversal_T3_TP2` | 162 | 50.6% | 58.0% | -0.02% | +11.70% | 1.14 | -28.48% |
| 12 | `S12_Baseline_CloseOnly_Top2` | 74 | 36.5% | 71.6% | -0.82% | -30.24% | 0.66 | -30.37% |

## Catatan & Insight
- Strategi WR tertinggi: `S10_UltraLiquid_GapHold_Top1_TP1` (75.3% WR, 81 trades, PF 3.48, Cum +153.62%).
- Semua sinyal dihitung strict causal <= hari T; eksekusi & exit diukur pada T+1..T+max_days.
