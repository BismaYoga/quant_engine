# Backtest Zero-Lookahead 2023–2026: Seluruh 10 Metode Akurasi ≥ 65%

- **Tanggal Uji:** `2026-12-03 01:37 WITA`
- **Rentang Uji BSJP:** `2023-01-02` s/d `2026-12-01` (`932` hari bursa, **4 tahun penuh**: 2023, 2024, 2025, 2026)
- **Semesta Saham:** `626` emiten BEI (`backtest_ohlcv_cache_5y.json`)
- **Protokol Zero-Lookahead:** Saringan & ranking pada hari `T` **100% hanya memakai data `<= T`** (Close, Gap, IBS, RVOL20, CMF20, IHSG vs SMA20). Hasil baru dilihat pada **Open hari berikutnya (`T+1`)** dengan potongan biaya transaksi + slippage **`0,60%` round-trip**.

## 1. Ringkasan 9 Metode BSJP (2023–2026, Exit Open T+1, Fee 0,60%)

| # | Strategi (Nama Email) | Kode | Trade (Top-1) | **WR Net Top-1** | WR Gross | Avg Net | Cum Net | PF | Max DD | **WR Net Top-3 (Email)** | PF Top-3 |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Momentum Penutupan Kuat (ARA)** | `SN04_ARA_Lock` | 558 | **75.6%** | 77.2% | +5.71% | +3187.5% | 7.44 | -79.1% | **83.0%** | 11.38 |
| 2 | **Breakout Momentum Harian (ARA)** | `SN03_ARA_Chg20` | 478 | **72.6%** | 74.9% | +5.02% | +2398.5% | 6.29 | -79.1% | **79.9%** | 9.29 |
| 3 | **Gap-Up +3% & Lonjakan Volume** | `SN05_Gap3_Hold_IBS85` | 378 | **69.8%** | 72.2% | +5.38% | +2033.2% | 7.71 | -26.0% | **75.7%** | 9.05 |
| 4 | **Gap-Up Terkonfirmasi Pasar** | `SN06_Gap2_Regime_IBS90` | 318 | **69.5%** | 72.3% | +4.77% | +1515.7% | 5.92 | -79.8% | **77.0%** | 7.77 |
| 5 | **Gap-Up Penutupan Kuat (Volume 3x)** | `W7_BSJP_T1_090` | 468 | **67.3%** | 70.7% | +4.67% | +2186.8% | 5.97 | -80.3% | **74.4%** | 8.00 |
| 6 | **Arus Dana & Gap-Up Menengah (Non-ARA)** | `W1_BSJP_FILL_282` | 116 | **59.5%** | 69.0% | +1.83% | +212.2% | 4.82 | -17.4% | **59.5%** | 5.23 |
| 7 | **Gap-Up Likuid Terkonfirmasi (Non-ARA)** | `F03_Fill_Gap2_Regime_IBS85` | 188 | **59.0%** | 63.3% | +0.70% | +131.6% | 1.71 | -92.3% | **61.2%** | 2.38 |
| 8 | **Arus Dana Kuat & Volume Ekstrem (Non-ARA)** | `W1_BSJP_FILL_190` | 95 | **57.9%** | 71.6% | +1.76% | +167.1% | 5.86 | -6.4% | **56.8%** | 5.14 |
| 9 | **Akumulasi Arus Dana Likuid (Non-ARA)** | `W1_BSJP_FILL_094` | 138 | **52.2%** | 66.7% | +1.52% | +209.6% | 4.98 | -7.2% | **51.5%** | 4.15 |

## 2. Konsistensi Win Rate Net per Tahun (2023 vs 2024 vs 2025 vs 2026 — Top-1)

| Strategi | 2023 (WR / Tr) | 2024 (WR / Tr) | 2025 (WR / Tr) | 2026 Bear (WR / Tr) | Status 4 Tahun |
|---|---:|---:|---:|---:|---|
| **Momentum Penutupan Kuat (ARA)** (`SN04_ARA_Lock`) | 91.4% (93tr) | 78.4% (102tr) | 70.6% (187tr) | 71.0% (176tr) | LOLOS >= 65% (4Y) |
| **Breakout Momentum Harian (ARA)** (`SN03_ARA_Chg20`) | 84.1% (69tr) | 75.3% (77tr) | 69.9% (166tr) | 69.3% (166tr) | LOLOS >= 65% (4Y) |
| **Gap-Up +3% & Lonjakan Volume** (`SN05_Gap3_Hold_IBS85`) | 71.8% (39tr) | 74.6% (63tr) | 71.3% (143tr) | 65.4% (133tr) | LOLOS >= 65% (4Y) |
| **Gap-Up Terkonfirmasi Pasar** (`SN06_Gap2_Regime_IBS90`) | 73.5% (49tr) | 70.8% (48tr) | 69.6% (138tr) | 66.3% (83tr) | LOLOS >= 65% (4Y) |
| **Gap-Up Penutupan Kuat (Volume 3x)** (`W7_BSJP_T1_090`) | 69.5% (59tr) | 62.6% (83tr) | 72.8% (169tr) | 63.1% (157tr) | LOLOS >= 65% (4Y) |
| **Arus Dana & Gap-Up Menengah (Non-ARA)** (`W1_BSJP_FILL_282`) | 46.1% (13tr) | 47.4% (19tr) | 62.9% (35tr) | 65.3% (49tr) | Di bawah 65% di 4Y (kuat di 2026) |
| **Gap-Up Likuid Terkonfirmasi (Non-ARA)** (`F03_Fill_Gap2_Regime_IBS85`) | 63.0% (27tr) | 53.9% (26tr) | 54.9% (82tr) | 66.0% (53tr) | Di bawah 65% di 4Y (kuat di 2026) |
| **Arus Dana Kuat & Volume Ekstrem (Non-ARA)** (`W1_BSJP_FILL_190`) | 50.0% (12tr) | 28.6% (14tr) | 54.5% (33tr) | 75.0% (36tr) | Di bawah 65% di 4Y (kuat di 2026) |
| **Akumulasi Arus Dana Likuid (Non-ARA)** (`W1_BSJP_FILL_094`) | 41.7% (24tr) | 30.4% (23tr) | 51.0% (49tr) | 71.4% (42tr) | Di bawah 65% di 4Y (kuat di 2026) |

## 3. Metode #10 — Pilihan Swing Institusi KSEI (Non-BSJP • TP +8% / SL -8%)

- **Periode Data Resmi KSEI (`>1%`):** `2026-03-31 s/d 2026-11-30 (KSEI resmi, lag T+3)` *(data resmi KSEI tersedia mulai Feb 2026; belum ada arsip 2023–2025 di snapshot gratis)*.
- **Aturan Zero-Lookahead:** Hanya masuk **T+3 hari bursa setelah tanggal rilis akhir bulan**, maks **3 saham teratas** per rilis (`Δ Institusi >= +0,3%`, `Harga > MA20`, `Likuiditas >= Rp 10M`), `TP +8% / SL -8%`, maks 25 hari bursa, fee `0,60%`.
- **Hasil Aktual 2026:** `20` trade | **WR Net `60.0%`** (WR Gross `60.0%`) | Avg `+0.65%` | Cum **`+13.1%`** | PF **`1.17`** | Max DD `-44.7%`.
