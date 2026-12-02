# Lab Swing T+3 & T+5 (9 Bulan Penuh Mar–Des 2026)

- **Periode:** `2026-03-02 -> 2026-12-02` (183 hari bursa) | **Universe:** `919` saham BEI | **Zero Lookahead**
- **Tembus WR >= 80% (min 10 trades):** `0` strategi

| Rank | Strategi | Trades | WR (%) | Intraday >=+1% | Avg Ret | Kumulatif | Profit Factor | Max DD |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `SW08_Hammer_Uptrend_T5_TP2_SL3` | 312 | 50.0% | 59.3% | +0.38% | +72.74% | 1.50 | -28.80% |
| 2 | `SW04_3Red_Support_T5_TP2_SL3` | 226 | 48.7% | 75.7% | -0.42% | -53.77% | 0.63 | -67.38% |
| 3 | `SW03_RSI2_lt10_SMA50_T5_TP3_SL4` | 66 | 48.5% | 65.2% | -0.24% | -9.54% | 0.82 | -32.77% |
| 4 | `SW05_GapHold_T3_TP2_SL3` | 320 | 48.4% | 75.9% | +0.93% | +149.27% | 1.94 | -24.08% |
| 5 | `SW02_RSI2_lt10_SMA50_T5_TP2_SL3` | 210 | 42.9% | 68.1% | -0.73% | -89.39% | 0.43 | -93.39% |
| 6 | `SW01_RSI2_lt10_SMA50_T3_TP2_SL3` | 210 | 41.4% | 68.1% | -0.70% | -85.32% | 0.44 | -91.62% |
| 7 | `SW06_GapHold_T5_TP3_SL4` | 112 | 40.2% | 79.5% | +0.21% | +11.95% | 1.14 | -22.12% |
| 8 | `SW07_Breakout20D_T5_TP3_SL3` | 112 | 29.5% | 75.9% | -0.36% | -20.37% | 0.75 | -33.67% |

## Catatan & Insight
- Strategi WR tertinggi: `SW08_Hammer_Uptrend_T5_TP2_SL3` (50.0% WR, 312 trades, PF 1.50, Cum +72.74%).
- Semua sinyal dihitung strict causal <= hari T; eksekusi & exit diukur pada T+1..T+max_days.
