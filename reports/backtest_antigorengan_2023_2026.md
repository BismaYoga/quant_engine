# Backtest 4 Tahun Filter Anti-Gorengan / Tren Sehat (2023–2026)

- **Generated:** `2026-12-03 10:46:28 WITA`
- **Periode:** `2023-01-02` s/d `2026-12-01` (`932` hari bursa, 626 saham BEI, Zero-Lookahead, Fee `-0.60%`)

## 1. Definisi Filter yang Diuji
- **BASELINE:** Tanpa filter tren (hanya lonjakan harga & volume hari ini).
- **F1_UPTREND:** `Close > SMA20` AND `Close > SMA50` AND `PrevClose > PrevSMA20` (harga sudah di atas tren pendek & menengah, dan sebelum hari lonjakan pun sudah di atas MA20).
- **F2_GC (Golden Cross):** `Close > SMA20` AND `SMA20 > SMA50` (struktur tren menengah benar-benar uptrend; 1 hari ARA di saham downtrend tidak bisa menipu SMA20 > SMA50).
- **F3_STRICT:** `Close > SMA20` AND `SMA20 > SMA50` AND `PrevClose > PrevSMA20` AND `Ret20Prev > 0%`.

## 2. Perbandingan 4-Year Backtest (Top-1, WR Net / Trade / PF)

| Metode BSJP | BASELINE | F1_UPTREND | F2_GC (MA20>MA50) | F3_STRICT |
|---|---|---|---|---|
| `W1_BSJP_FILL_190` | **58.1%** (93t, PF 5.81, Avg +1.78%) | **60.0%** (80t, PF 5.60, Avg +1.84%) | **59.0%** (61t, PF 5.08, Avg +1.64%) | **60.0%** (55t, PF 5.31, Avg +1.79%) |
| `W7_BSJP_T1_090` | **67.5%** (462t, PF 5.98, Avg +4.73%) | **65.9%** (358t, PF 5.27, Avg +4.47%) | **64.1%** (315t, PF 7.04, Avg +4.84%) | **63.0%** (273t, PF 7.17, Avg +4.67%) |
| `SN04_ARA_Lock` | **75.3%** (550t, PF 7.32, Avg +5.68%) | **71.2%** (413t, PF 6.32, Avg +5.25%) | **68.1%** (373t, PF 6.49, Avg +5.37%) | **65.4%** (327t, PF 6.75, Avg +5.18%) |
| `W1_BSJP_FILL_094` | **52.2%** (136t, PF 4.95, Avg +1.53%) | **54.9%** (113t, PF 5.81, Avg +1.72%) | **48.8%** (84t, PF 4.14, Avg +1.22%) | **50.7%** (75t, PF 4.43, Avg +1.35%) |
| `SN03_ARA_Chg20` | **72.4%** (471t, PF 6.22, Avg +5.02%) | **70.5%** (342t, PF 5.55, Avg +4.77%) | **67.6%** (318t, PF 6.07, Avg +4.99%) | **65.3%** (271t, PF 6.21, Avg +4.81%) |
| `SN05_Gap3_Hold_IBS85` | **70.0%** (374t, PF 7.71, Avg +5.43%) | **66.8%** (298t, PF 6.80, Avg +5.02%) | **63.9%** (249t, PF 8.14, Avg +5.35%) | **62.0%** (221t, PF 7.88, Avg +5.01%) |
| `SN06_Gap2_Regime_IBS90` | **69.1%** (311t, PF 5.80, Avg +4.75%) | **67.7%** (257t, PF 4.98, Avg +4.49%) | **67.6%** (219t, PF 7.58, Avg +5.04%) | **63.9%** (202t, PF 6.97, Avg +4.63%) |
| `F03_Fill_Gap2_Regime_IBS85` | **58.7%** (184t, PF 1.69, Avg +0.69%) | **55.8%** (156t, PF 1.52, Avg +0.60%) | **55.5%** (128t, PF 2.88, Avg +0.98%) | **54.9%** (113t, PF 2.95, Avg +1.09%) |
| `W1_BSJP_FILL_282` | **59.3%** (113t, PF 4.79, Avg +1.86%) | **60.9%** (92t, PF 4.49, Avg +1.94%) | **57.3%** (75t, PF 4.38, Avg +1.84%) | **60.6%** (66t, PF 4.74, Avg +2.12%) |

## 3. Replay Rekomendasi Kemarin (`2026-12-02`)

### BASELINE — Tanpa Filter Tren (Lama)
- `SN04_ARA_Lock`: **PRDL** (Close 144, +34.6%, MA20 106, MA50 134), **FPNI** (Close 486, +24.6%, MA20 381, MA50 422), **RANS** (Close 116, +34.9%, MA20 91, MA50 129)
- `SN03_ARA_Chg20`: **PRDL** (Close 144, +34.6%, MA20 106, MA50 134), **FPNI** (Close 486, +24.6%, MA20 381, MA50 422), **RANS** (Close 116, +34.9%, MA20 91, MA50 129)

### F1_UPTREND — Close>SMA20 & Close>SMA50 & Prev>SMA20
- `SN04_ARA_Lock`: **PRDL** (Close 144, +34.6%, MA20 106, MA50 134), **FPNI** (Close 486, +24.6%, MA20 381, MA50 422)
- `SN03_ARA_Chg20`: **PRDL** (Close 144, +34.6%, MA20 106, MA50 134), **FPNI** (Close 486, +24.6%, MA20 381, MA50 422)

### F2_GC — Close>SMA20 & SMA20>SMA50 (Golden Cross)
- **100% KAS** (seluruh kandidat gorengan downtrend diblokir)

### F3_STRICT — Close>SMA20 & SMA20>SMA50 & Prev>SMA20 & Ret20Prev>0
- **100% KAS** (seluruh kandidat gorengan downtrend diblokir)

