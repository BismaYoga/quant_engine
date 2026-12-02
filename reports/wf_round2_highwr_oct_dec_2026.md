# Walk-Forward Round 2 — High-WR (>80% Target, Okt–Des 2026)

- **Periode:** `2026-10-01 -> 2026-12-02` (45 hari bursa) | **Universe:** `919` saham BEI | **Zero Lookahead**
- **Tembus WR >= 80% (min 10 trades):** `0` strategi

| Rank | Strategi | Trades | WR (%) | Intraday >=+1% | Avg Ret | Kumulatif | Profit Factor | Max DD |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `S01_GapUpHold_Top2_TP1` | 86 | 79.1% | 77.9% | +2.86% | +123.01% | 9.42 | -4.00% |
| 2 | `S02_GapUpHold_Regime_Top2_TP1.5` | 14 | 78.6% | 85.7% | +1.38% | +9.69% | 3.42 | -4.00% |
| 3 | `S07_HighATR_Momentum_Top2_TP1.5` | 77 | 76.6% | 79.2% | +3.31% | +139.40% | 17.42 | -3.25% |
| 4 | `S10_UltraLiquid_GapHold_Top1_TP1` | 40 | 72.5% | 72.5% | +1.74% | +69.43% | 3.87 | -8.17% |
| 5 | `S03_MultiPillar4_Top2_TP1.5` | 14 | 71.4% | 85.7% | +0.55% | +3.88% | 3.35 | -1.00% |
| 6 | `S08_HammerReversal_T3_TP2` | 82 | 54.9% | 64.6% | +0.93% | +40.50% | 1.88 | -26.00% |
| 7 | `S05_ConnorsRSI2_Regime_T3_TP2` | 6 | 50.0% | 66.7% | +0.66% | +3.22% | 3.13 | -1.51% |
| 8 | `S11_ConnorsRSI2_T5_TP2` | 49 | 46.9% | 69.4% | -1.43% | -44.12% | 0.31 | -51.92% |
| 9 | `S06_3RedDays_Support_T3_TP1.5` | 31 | 45.2% | 74.2% | -1.36% | -20.54% | 0.33 | -26.04% |
| 10 | `S04_ConnorsRSI2_Uptrend_T3_TP1.5` | 53 | 41.5% | 67.9% | -1.44% | -45.93% | 0.22 | -52.65% |
| 11 | `S09_Breakout20D_VolSurge_T3_TP2` | 14 | 28.6% | 71.4% | -1.42% | -9.95% | 0.30 | -9.95% |
| 12 | `S12_Baseline_CloseOnly_Top2` | 14 | 21.4% | 78.6% | -1.58% | -11.07% | 0.09 | -11.34% |

## Catatan & Insight
- Strategi WR tertinggi: `S01_GapUpHold_Top2_TP1` (79.1% WR, 86 trades, PF 9.42, Cum +123.01%).
- Semua sinyal dihitung strict causal <= hari T; eksekusi & exit diukur pada T+1..T+max_days.
