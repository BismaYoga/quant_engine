# Walk-Forward Backtest Round 1 — 100 Metode BEI (Okt–Des 2026)

- **Periode:** `2026-10-01 -> 2026-12-02` (44 hari bursa)
- **Universe:** `919` saham BEI (220 picks/metode, 0% lookahead)
- **Rata-rata 100 Metode:** Intraday TP `>=+1%` WR `69.9%` | Close WR `38.6%` | Pre-Open WR `38.2%`

## Top 15 Metode — Intraday TP Hit Rate (`High T+1 >= +1%`)

| Rank | Metode | Intraday WR | Avg High | Pre-Open WR | Close WR | Kumulatif Close |
|---:|---|---:|---:|---:|---:|---:|
| 1 | `059_GapUp_Hold` | **80.5%** | +6.64% | 47.7% | 36.8% | +8.53% |
| 2 | `071_WallStreet_Overnight` | **78.2%** | +8.68% | 47.7% | 36.4% | +1.61% |
| 3 | `047_Elder_Force_Index` | **78.2%** | +6.58% | 45.9% | 34.1% | -32.64% |
| 4 | `074_USDIDR_FX_Alignment` | **77.7%** | +8.13% | 45.0% | 35.5% | +8.17% |
| 5 | `082_News_Catalyst_Proxy` | **77.3%** | +5.10% | 44.1% | 35.9% | -29.70% |
| 6 | `042_OBV_Breakout` | **77.3%** | +4.89% | 35.9% | 34.1% | -50.62% |
| 7 | `080_Sector_Rotation_Leader` | **76.8%** | +6.13% | 45.9% | 31.4% | -44.16% |
| 8 | `091_Combo_PreOpen_Overnight` | **76.4%** | +10.52% | 50.5% | 37.3% | +49.62% |
| 9 | `055_InsideBar_Breakout` | **76.4%** | +9.33% | 48.2% | 30.0% | +5.26% |
| 10 | `005_ORB_30m_Breakout` | **76.4%** | +6.28% | 40.0% | 35.5% | -19.45% |
| 11 | `004_ORB_15m_Breakout` | **76.4%** | +5.75% | 44.1% | 33.2% | -35.92% |
| 12 | `081_Domestic_IHSG_Macro` | **76.4%** | +5.70% | 45.9% | 30.9% | -42.89% |
| 13 | `041_Daily_RVOL` | **75.9%** | +5.78% | 44.5% | 35.9% | -10.23% |
| 14 | `060_ONeil_Pocket_Pivot` | **75.9%** | +6.56% | 44.5% | 32.3% | -19.23% |
| 15 | `006_S2_Volume_Accel` | **75.5%** | +6.04% | 45.0% | 37.7% | -14.88% |

## Top 15 Metode — Kumulatif Return Close-to-Close (44 Hari)

| Rank | Metode | Kumulatif Close | Avg Close/Hari | Close WR | Intraday WR |
|---:|---|---:|---:|---:|---:|
| 1 | `052_Turtle_55D_Breakout` | **+52.77%** | +1.20% | 42.7% | 64.1% |
| 2 | `035_WilliamsR_Power` | **+51.80%** | +1.18% | 43.2% | 63.2% |
| 3 | `091_Combo_PreOpen_Overnight` | **+49.62%** | +1.13% | 37.3% | 76.4% |
| 4 | `088_52W_High_Proximity` | **+42.35%** | +0.96% | 44.5% | 67.3% |
| 5 | `092_Combo_Midday_ORB_Flow` | **+37.26%** | +0.85% | 39.1% | 69.1% |
| 6 | `051_Donchian_20D_Breakout` | **+34.45%** | +0.78% | 41.8% | 68.6% |
| 7 | `057_Hammer_PinBar_Reversal` | **+33.92%** | +0.77% | 48.2% | 62.7% |
| 8 | `065_Return_ZScore_20D` | **+29.53%** | +0.67% | 40.0% | 69.1% |
| 9 | `097_Combo_HighSharpe_Trend` | **+27.80%** | +0.63% | 40.0% | 70.9% |
| 10 | `033_Stochastic_Bullish` | **+27.05%** | +0.61% | 40.9% | 61.4% |
| 11 | `095_Combo_Turtle_SmartMoney` | **+26.93%** | +0.61% | 39.5% | 72.3% |
| 12 | `017_15m_MACD_Bullish` | **+26.53%** | +0.60% | 46.4% | 73.6% |
| 13 | `062_Keltner_Breakout` | **+26.27%** | +0.60% | 41.8% | 69.5% |
| 14 | `099_Consensus_All_98` | **+25.15%** | +0.57% | 39.5% | 71.4% |
| 15 | `093_Combo_Closing_Sniper` | **+20.77%** | +0.47% | 37.3% | 74.1% |

## Top 10 Metode — Pre-Open Win Rate (`Open T+1 > Close T`)

| Rank | Metode | Pre-Open WR | Avg Open | Intraday WR | Close WR |
|---:|---|---:|---:|---:|---:|
| 1 | `091_Combo_PreOpen_Overnight` | **50.5%** | +2.58% | 76.4% | 37.3% |
| 2 | `055_InsideBar_Breakout` | **48.2%** | +2.53% | 76.4% | 30.0% |
| 3 | `059_GapUp_Hold` | **47.7%** | +0.92% | 80.5% | 36.8% |
| 4 | `071_WallStreet_Overnight` | **47.7%** | +1.59% | 78.2% | 36.4% |
| 5 | `093_Combo_Closing_Sniper` | **47.3%** | +2.51% | 74.1% | 37.3% |
| 6 | `094_Combo_Minervini_SEPA` | **47.3%** | +1.30% | 73.6% | 35.9% |
| 7 | `001_Intraday_VWAP_Control` | **46.8%** | +0.60% | 72.3% | 33.2% |
| 8 | `073_Asia_Morning_Flow` | **45.9%** | +1.93% | 73.6% | 32.3% |
| 9 | `084_Anti_ARA_Risk_Filter` | **45.9%** | +0.10% | 74.1% | 34.5% |
| 10 | `047_Elder_Force_Index` | **45.9%** | +0.84% | 78.2% | 34.1% |
