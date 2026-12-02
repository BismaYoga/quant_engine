# Uji 8 Metode Bandarmologi (Volume-Price / Money-Flow Proxy) — 2 Bulan Terakhir

- **Periode Uji:** `2026-10-01` s/d `2026-12-02` (`45` hari bursa)
- **Semesta Saham:** `394` saham BEI likuid (100% Non-ARA / Fillable, Turnover >= Rp 5M)
- **Biaya Realistis:** `0.60%` round-trip (fee beli + jual + slippage) — Zero-Lookahead, Top-1 per hari
- **Catatan Sumber:** Menggunakan *Bandarmologi Volume-Price / Money Flow (CMF20, A/D Line, OBV, VSA, Wyckoff)* karena data historis kode broker IPOT malam ini `HTTP 502` dan sesi Stockbit belum dihubungkan.
- **Waktu Analisis:** `2026-12-02 23:07:03 WITA`

## 1. Perbandingan 4 Horizon Keluar (T+1 Open vs T+3 vs T+5 vs T+10 Close — Net Setelah Biaya 0.60%)

| Metode | Aktif | **T+1 Open (BSJP)** WR / Avg / PF | **T+3 Close** WR / Avg / PF | **T+5 Close** WR / Avg / PF | **T+10 Close** WR / Avg / PF |
|---|---:|---|---|---|---|
| `B01_Stealth_Accum` | 9h | **11.1%** / -2.53% / PF 0.07 (9tr) | 12.5% / -4.61% / PF 0.09 (8tr) | 14.3% / -4.59% / PF 0.09 (7tr) | 20.0% / -9.52% / PF 0.06 (5tr) |
| `B02_Wyckoff_Spring` | 21h | **38.1%** / -0.72% / PF 0.50 (21tr) | 35.0% / -3.20% / PF 0.34 (20tr) | 21.1% / -6.33% / PF 0.27 (19tr) | 31.2% / -11.98% / PF 0.26 (16tr) |
| `B03_CMF_AD_Breakout` | 27h | **30.8%** / -0.08% / PF 0.92 (26tr) | 32.0% / -0.80% / PF 0.85 (25tr) | 30.4% / -1.72% / PF 0.77 (23tr) | 25.0% / -9.86% / PF 0.20 (20tr) |
| `B04_BigMoney_Footprint` | 12h | **33.3%** / -0.96% / PF 0.32 (12tr) | 20.0% / -5.71% / PF 0.16 (10tr) | 20.0% / -7.50% / PF 0.17 (10tr) | 0.0% / -17.16% / PF 0.00 (8tr) |
| `B05_VSA_StoppingVol` | 26h | **48.0%** / -0.34% / PF 0.80 (25tr) | 41.7% / -4.33% / PF 0.45 (24tr) | 29.2% / -4.17% / PF 0.56 (24tr) | 31.8% / -13.05% / PF 0.12 (22tr) |
| `B06_DryUp_Ignition` | 15h | **33.3%** / +0.44% / PF 1.43 (15tr) | 50.0% / -3.38% / PF 0.50 (14tr) | 42.9% / -3.50% / PF 0.57 (14tr) | 35.7% / -10.02% / PF 0.21 (14tr) |
| `B07_Hybrid_BSJP_Bandar` | 10h | **60.0%** / +1.58% / PF 11.32 (10tr) | 62.5% / +3.68% / PF 1.62 (8tr) | 42.9% / -2.57% / PF 0.71 (7tr) | 14.3% / -17.10% / PF 0.07 (7tr) |
| `B08_Markup_3D_Streak` | 21h | **15.0%** / -1.10% / PF 0.20 (20tr) | 38.9% / -0.67% / PF 0.86 (18tr) | 31.2% / -1.08% / PF 0.79 (16tr) | 21.4% / -14.52% / PF 0.07 (14tr) |

## 2. Rincian Cumulative Net Return (%) per Horizon

| Metode | Deskripsi | Cum T+1 Open | Cum T+3 | Cum T+5 | Cum T+10 |
|---|---|---:|---:|---:|---:|
| `B01_Stealth_Accum` | Akumulasi Diam-Diam (Harga tenang <=3%, Vol >=2.5x, IBS >=70%, CMF20 >0) | **-22.77%** | -36.90% | -32.10% | -47.61% |
| `B02_Wyckoff_Spring` | Wyckoff Spring / Sapu SL lalu Serap (Jebol Low10, tutup hijau IBS >=75%, Vol >=2x) | **-15.08%** | -63.97% | -120.30% | -191.68% |
| `B03_CMF_AD_Breakout` | Akumulasi CMF20 >= +0.20 + A/D Breakout 20H + Vol >=2x (Non-ARA) | **-2.16%** | -19.90% | -39.65% | -197.14% |
| `B04_BigMoney_Footprint` | Jejak Uang Besar (Turnover >= Rp 30M, Vol >=3x, IBS >=80%, Non-ARA) | **-11.51%** | -57.08% | -75.04% | -137.29% |
| `B05_VSA_StoppingVol` | VSA Stopping Volume di Support (Turun 5H <= -5%, Vol >=2.5x, IBS >=65%) | **-8.52%** | -103.93% | -100.03% | -287.05% |
| `B06_DryUp_Ignition` | Volume Kering 5H lalu Bandar Ignition (Vol5 <0.75x -> Hari ini >=3x, IBS >=80%) | **+6.65%** | -47.31% | -49.05% | -140.25% |
| `B07_Hybrid_BSJP_Bandar` | Hybrid BSJP Non-ARA + Filter Akumulasi (Regime + CMF20 >0.10 + OBV Naik + Gap>=1.5% + IBS>=85%) | **+15.82%** | +29.47% | -17.98% | -119.72% |
| `B08_Markup_3D_Streak` | Fase Markup Bandar (3 Hari Hijau Beruntun + Vol Di Atas Rata2 + CMF20 >= 0.15) | **-21.94%** | -12.12% | -17.30% | -203.26% |

## 3. Contoh Sinyal Terbaru (2 Metode Terbaik)

### `B07_Hybrid_BSJP_Bandar`

| Tanggal | Saham | Close | Chg % | RVOL | CMF20 | T+1 Open Net | T+3 Net | T+5 Net |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-10-14 | **`EURO`** | 1410 | +9.7% | 4.7x | +0.33 | **-0.25%** | -19.75% | -16.20% |
| 2026-10-21 | **`SBMA`** | 136 | +19.3% | 3.6x | +0.28 | **-0.60%** | +9.69% | -4.28% |
| 2026-10-23 | **`PTSN`** | 390 | +12.7% | 4.0x | +0.12 | **-0.09%** | -5.22% | -6.75% |
| 2026-11-26 | **`MANG`** | 66 | +10.0% | 6.5x | +0.91 | **+0.92%** | +29.70% | PENDING |
| 2026-11-30 | **`DGNS`** | 350 | +13.6% | 9.6x | +0.23 | **-0.60%** | PENDING | PENDING |
| 2026-12-01 | **`ADRO`** | 2600 | +5.3% | 2.7x | +0.12 | **+0.17%** | PENDING | PENDING |

### `B06_DryUp_Ignition`

| Tanggal | Saham | Close | Chg % | RVOL | CMF20 | T+1 Open Net | T+3 Net | T+5 Net |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-10-28 | **`CASA`** | 1810 | +0.0% | 138.8x | +0.81 | **+1.61%** | +3.82% | +2.99% |
| 2026-10-30 | **`DKFT`** | 655 | +9.2% | 4.9x | +0.40 | **-0.60%** | +7.80% | +3.98% |
| 2026-11-06 | **`ALII`** | 675 | +3.8% | 6.3x | +0.53 | **-0.60%** | +6.07% | +10.51% |
| 2026-11-12 | **`PGEO`** | 925 | -2.1% | 3.4x | +0.29 | **-0.06%** | -3.30% | -4.92% |
| 2026-11-16 | **`PCAR`** | 71 | +22.4% | 3.8x | -0.00 | **+6.44%** | -10.46% | -7.64% |
| 2026-11-30 | **`GGRM`** | 17100 | +6.2% | 4.0x | -0.10 | **-0.60%** | PENDING | PENDING |
