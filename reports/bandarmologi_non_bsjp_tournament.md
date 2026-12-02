# Turnamen 10 Strategi NON-BSJP Berbasis Bandarmologi (Swing & Position)

- **Waktu Analisis:** `2026-12-02 23:11:34 WITA`
- **Jendela Uji:** 2 Bulan Terakhir (`2026-10-01..2026-12-02`) **dan** Validasi 2 Tahun Penuh (`2024-12-02..2026-12-02`)
- **Aturan Realistis:** 100% Non-ARA / Fillable, Turnover >= Rp 5M, maks 3 posisi paralel, Hard SL + Trailing Stop / Exit Bandar Distribusi, potong biaya `0.60%` round-trip.

## 1. Perbandingan Performa (Diurutkan berdasarkan Profit Factor 2 Tahun)

| Strategi | Deskripsi | **2 Bulan (Okt–Des 2026)** | **2 Tahun (2024–2026)** | Avg Hold |
|---|---|---|---|---:|
| `SW10_Position40D_Whale` | Position 40H + Regime + 52W High + CMF20>=0.10 | SL -8% / Trail 12% (40H) | 26.7% WR / **-78.1%** / PF 0.07 (15tr) | **33.3% WR / +291.2% / PF 1.32** (165tr) | 6.9h |
| `SW03_Bandar_Ride_CMFExit` | Uptrend + CMF20>=0.18 + Vol>=1.8x | Exit otomatis saat Bandar Distribusi (CMF<0) / SL -6% | 10.0% WR / **-50.5%** / PF 0.50 (20tr) | **26.7% WR / +23.9% / PF 1.03** (202tr) | 5.2h |
| `SW05_BigMoney_Uptrend` | Turnover >= Rp 25M + Vol>=2.5x + Close>MA20 + CMF20>=0.10 | SL -6% / Trail 8% | 25.0% WR / **-76.7%** / PF 0.11 (16tr) | **28.3% WR / -15.0% / PF 0.99** (240tr) | 3.4h |
| `SW01_Bandar_52W_Leader` | 52W High + CMF20>=0.15 + OBV Naik | SL -7% / Trail 10% (30H) | 11.8% WR / **-99.8%** / PF 0.14 (17tr) | **30.6% WR / -45.1% / PF 0.95** (183tr) | 6.0h |
| `SW08_Regime_Bandar_Leader` | Regime IHSG OPEN + 52W High + CMF20>=0.15 + OBV Naik | SL -7% / Trail 10% (30H) | 11.8% WR / **-99.8%** / PF 0.14 (17tr) | **30.6% WR / -45.1% / PF 0.95** (183tr) | 6.0h |
| `SW04_Bandar_Pullback_Dip` | Uptrend + Koreksi -3%..-9% Vol Kering + CMF20>=0.12 + Mantul Hijau | SL -5% / TP +12% | 14.3% WR / **-46.4%** / PF 0.20 (14tr) | **35.9% WR / -61.6% / PF 0.87** (145tr) | 5.5h |
| `SW02_VCP_Bandar_Breakout` | Base Sempit <=18% + Breakout 20H + CMF20>=0.10 + Vol>=1.8x | SL -6% / Trail 8% | 40.0% WR / **-24.5%** / PF 0.40 (10tr) | **28.6% WR / -100.2% / PF 0.82** (133tr) | 6.6h |
| `SW06_Wyckoff_AD_Breakout` | Base <=16% + A/D Line New High + Breakout 20H + Vol>=2x | SL -6% / Trail 10% | 20.0% WR / **-41.1%** / PF 0.23 (10tr) | **25.5% WR / -120.4% / PF 0.76** (106tr) | 8.8h |
| `SW09_ShortSwing5D_Bandar` | Swing Pendek 5H + CMF20>=0.15 + Vol>=2x + Close>MA20 + Regime | SL -4% / TP +10% | 33.3% WR / **-15.0%** / PF 0.83 (30tr) | **24.9% WR / -595.4% / PF 0.56** (369tr) | 1.8h |
| `SW07_OBV_Divergence_Turn` | OBV Rekor 20H saat Harga belum naik tinggi (<8%) + Close>MA10 + Vol>=1.5x | SL -6% / TP +15% | 14.3% WR / **-97.0%** / PF 0.13 (21tr) | **25.0% WR / -375.5% / PF 0.44** (152tr) | 6.7h |

## 2. Contoh Trade Terbaru 2 Bulan Terakhir (Top 3 Strategi)

### `SW10_Position40D_Whale`
| Tgl Masuk | Saham | Hold | Exit | **Net %** |
|---|---|---:|---|---:|
| 2026-11-20 | **`IDEA`** | 2h | TRAIL | **-3.94%** |
| 2026-11-24 | **`MPXL`** | 2h | SL_GAP | **-13.82%** |
| 2026-11-26 | **`IDEA`** | 3h | TIME | **+3.18%** |
| 2026-12-01 | **`TMPO`** | 1h | TIME | **-6.94%** |

### `SW03_Bandar_Ride_CMFExit`
| Tgl Masuk | Saham | Hold | Exit | **Net %** |
|---|---|---:|---|---:|
| 2026-11-24 | **`MPXL`** | 1h | SL | **-6.60%** |
| 2026-11-25 | **`MANG`** | 5h | TIME | **+39.40%** |
| 2026-11-30 | **`PWON`** | 2h | TIME | **-4.15%** |
| 2026-12-01 | **`TMPO`** | 1h | SL | **-6.60%** |

### `SW05_BigMoney_Uptrend`
| Tgl Masuk | Saham | Hold | Exit | **Net %** |
|---|---|---:|---|---:|
| 2026-11-18 | **`EXCL`** | 10h | TIME | **+4.94%** |
| 2026-11-23 | **`BREN`** | 1h | SL | **-6.60%** |
| 2026-11-30 | **`ASGR`** | 1h | SL_GAP | **-7.47%** |
| 2026-12-01 | **`TMPO`** | 1h | SL | **-6.60%** |
