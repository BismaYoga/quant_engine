# GRAND SUMMARY — Seluruh Riset Kuantitatif BEI (Multi-Timeframe & Multi-Bulan)

- **Dibuat pada:** `2026-12-02 19:41:38 WITA`
- **Total Eksperimen Tersimpan di `quant_100.db`:** `10` eksperimen

## Daftar Eksperimen

| Exp ID | Timeframe | Periode | Universe | Hari | File Laporan |
|---|---|---|---:|---:|---|
| `wf_round1_oct_dec_2026` | 1D (Daily T -> T+1) | 2026-10-01 -> 2026-12-02 | 919 | 44 | `walkforward_round1_oct_dec_2026.md` |
| `wf_round2_highwr_oct_dec_2026` | 1D / Swing T+1..T+5 | 2026-10-01 -> 2026-12-02 | 919 | 45 | `wf_round2_highwr_oct_dec_2026.md` |
| `lab_jun_sep_2026` | 1D / Swing T+1..T+5 | 2026-06-02 -> 2026-09-30 | 919 | 84 | `lab_jun_sep_2026.md` |
| `lab_mar_may_2026` | 1D / Swing T+1..T+5 | 2026-03-02 -> 2026-05-29 | 919 | 54 | `lab_mar_may_2026.md` |
| `wf_round3_oos_oct_vs_nov` | 1D OOS Split | 2026-10-01 -> 2026-12-02 | 919 | 44 | `wf_round3_oos_oct_vs_nov.md` |
| `lab_swing_3d_5d` | 1D / Swing T+1..T+5 | 2026-03-02 -> 2026-12-02 | 919 | 183 | `lab_swing_3d_5d.md` |
| `lab_intraday_15m` | 15m Intraday | Last 1 Month | 45 | 22 | `lab_intraday_15m.md` |
| `lab_regime_split` | 1D Regime Gate | 2026-03-01 -> 2026-12-02 | 919 | 183 | `lab_regime_split.md` |
| `lab_weekly_1w` | 1W Weekly | 2025 -> 2026 (2Y) | 77 | 100 | `lab_weekly_1w.md` |
| `lab_stress_test` | 1D Net-of-Fee | 2026-03-01 -> 2026-12-02 | 919 | 183 | `lab_stress_test.md` |

## Top 25 Strategi Win Rate Tertinggi Lintas Semua Eksperimen (Min 15 Trades)

| Rank | Exp ID | Strategi | Trades | WR (%) | Avg Ret | Kumulatif | PF | Max DD |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `lab_mar_may_2026` | `S02_GapUpHold_Regime_Top2_TP1.5` | 24 | **91.7%** | +3.92% | +47.01% | 25.16 | -1.2% |
| 2 | `lab_mar_may_2026` | `S10_UltraLiquid_GapHold_Top1_TP1` | 30 | **83.3%** | +1.35% | +40.64% | 3.32 | -7.0% |
| 3 | `wf_round1_oct_dec_2026` | `059_GapUp_Hold` | 220 | **80.5%** | +0.19% | +8.53% | 0.00 | -0.0% |
| 4 | `wf_round2_highwr_oct_dec_2026` | `S01_GapUpHold_Top2_TP1` | 86 | **79.1%** | +2.86% | +123.01% | 9.42 | -4.0% |
| 5 | `wf_round1_oct_dec_2026` | `071_WallStreet_Overnight` | 220 | **78.2%** | +0.04% | +1.61% | 0.00 | -0.0% |
| 6 | `wf_round1_oct_dec_2026` | `047_Elder_Force_Index` | 220 | **78.2%** | -0.74% | -32.64% | 0.00 | -0.0% |
| 7 | `wf_round1_oct_dec_2026` | `074_USDIDR_FX_Alignment` | 220 | **77.7%** | +0.19% | +8.17% | 0.00 | -0.0% |
| 8 | `wf_round1_oct_dec_2026` | `082_News_Catalyst_Proxy` | 220 | **77.3%** | -0.68% | -29.70% | 0.00 | -0.0% |
| 9 | `wf_round1_oct_dec_2026` | `042_OBV_Breakout` | 220 | **77.3%** | -1.15% | -50.62% | 0.00 | -0.0% |
| 10 | `lab_regime_split` | `S07_HighATR_Momentum_Top2_TP1.5_GATED` | 112 | **76.8%** | +3.09% | +172.98% | 7.93 | -6.1% |
| 11 | `wf_round1_oct_dec_2026` | `080_Sector_Rotation_Leader` | 220 | **76.8%** | -1.00% | -44.16% | 0.00 | -0.0% |
| 12 | `wf_round2_highwr_oct_dec_2026` | `S07_HighATR_Momentum_Top2_TP1.5` | 77 | **76.6%** | +3.31% | +139.40% | 17.42 | -3.2% |
| 13 | `lab_mar_may_2026` | `S01_GapUpHold_Top2_TP1` | 64 | **76.6%** | +1.84% | +58.83% | 5.43 | -5.5% |
| 14 | `wf_round1_oct_dec_2026` | `091_Combo_PreOpen_Overnight` | 220 | **76.4%** | +1.13% | +49.62% | 0.00 | -0.0% |
| 15 | `wf_round1_oct_dec_2026` | `055_InsideBar_Breakout` | 220 | **76.4%** | +0.12% | +5.26% | 0.00 | -0.0% |
| 16 | `wf_round1_oct_dec_2026` | `005_ORB_30m_Breakout` | 220 | **76.4%** | -0.44% | -19.45% | 0.00 | -0.0% |
| 17 | `wf_round1_oct_dec_2026` | `004_ORB_15m_Breakout` | 220 | **76.4%** | -0.82% | -35.92% | 0.00 | -0.0% |
| 18 | `wf_round1_oct_dec_2026` | `081_Domestic_IHSG_Macro` | 220 | **76.4%** | -0.97% | -42.89% | 0.00 | -0.0% |
| 19 | `wf_round3_oos_oct_vs_nov` | `S07_HighATR_Momentum_Top2_TP1.5` | 75 | **76.3%** | +3.39% | +138.98% | 12.42 | -3.2% |
| 20 | `lab_regime_split` | `S01_GapUpHold_Top2_TP1` | 320 | **76.2%** | +1.87% | +299.27% | 5.77 | -5.5% |
| 21 | `lab_stress_test` | `S01_GapUpHold_Top2_TP1` | 320 | **76.2%** | +1.27% | +203.27% | 4.33 | -5.5% |
| 22 | `lab_regime_split` | `S10_UltraLiquid_GapHold_Top1_TP1` | 154 | **76.0%** | +1.75% | +269.48% | 3.51 | -11.0% |
| 23 | `lab_stress_test` | `S10_UltraLiquid_GapHold_Top1_TP1` | 154 | **76.0%** | +1.15% | +177.08% | 2.63 | -11.0% |
| 24 | `lab_regime_split` | `S02_GapUpHold_Regime_Top2_TP1.5` | 112 | **75.9%** | +2.06% | +115.59% | 5.01 | -5.8% |
| 25 | `lab_stress_test` | `S02_GapUpHold_Regime_Top2_TP1.5` | 112 | **75.9%** | +1.46% | +81.99% | 3.76 | -5.8% |
