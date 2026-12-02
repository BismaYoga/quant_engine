# Backtest BSJP 1 Tahun Penuh YTD 2026 (`2026-01-02` s/d `2026-12-02`)

- **Waktu Analisis:** `2026-12-02 20:34:38 WITA`
- **Periode Uji:** `2026-01-02` s/d `2026-12-02` (`220` hari bursa, warm-up kausal penuh dari data `2025`)
- **Semesta Saham:** `626` saham BEI likuid (`Turnover pernah >= Rp 5M`) + `15` indikator makro global
- **Zero-Lookahead:** Sinyal di tanggal `T` murni hanya melihat data `<= T`, dieksekusi Close `T`, evaluasi pada `T+1` dengan **biaya realistis `-0,60%`** dan **aturan konservatif worst-case (`BothHit` = SL `-4,0%`)**.
- **Benchmark IHSG YTD 2026:** `8748.1` -> `5434.6` (**`-37.88%`**) | Gerbang Pasar OPEN: `75/220` hari (`34.1%`).

## 1. Perbandingan Strategi YTD 2026 (Net-of-Fee `-0,60%`)

| Strategi | Total Trade | Win Rate | Avg Net/Trade | **Akumulasi Net (Aditif)** | **Compounded (Rp 100jt ->)** | Net PF | Max DD | Rincian SL (Murni / BothHit) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `S07_HighATR_Momentum_Top2_TP1.5` | 419 | **50.1%** | +0.83% | **+192.8%** | Rp 503.6jt (`+403.6%`) | **1.34** | -44.0% | 183 (91 murni / 92 BothHit) |
| `S07_NoARA_Top2_TP1.5` | 395 | **43.3%** | -1.43% | **-306.7%** | Rp 4.0jt (`-96.0%`) | **0.44** | -97.0% | 188 (109 murni / 79 BothHit) |
| `S01_GapUpHold_Top2_TP1` | 438 | **55.0%** | -0.06% | **-12.3%** | Rp 75.0jt (`-25.0%`) | **0.97** | -63.0% | 158 (80 murni / 78 BothHit) |
| `S02_GapUpHold_Regime_Top2_TP1.5` | 150 | **54.0%** | +0.76% | **+57.0%** | Rp 159.9jt (`+59.9%`) | **1.36** | -21.7% | 66 (33 murni / 33 BothHit) |
| `S10_UltraLiquid_GapHold_Top1_TP1` | 212 | **50.0%** | -0.03% | **-6.0%** | Rp 61.1jt (`-38.9%`) | **0.99** | -84.4% | 96 (46 murni / 50 BothHit) |

## 2. Konsistensi Bulanan (Januari – Desember 2026, Net-of-Fee)

| Bulan | `S07 Raw` Net (WR) | `S07 Anti-ARA` Net (WR) | `S01 GapUpHold` Net (WR) | `S02 Regime` Net (WR) |
|---|---|---|---|---|
| `2026-01` | **+58.3%** (57%, 40tr) | **+4.0%** (46%, 39tr) | **-0.3%** (48%, 40tr) | **+45.3%** (53%, 32tr) |
| `2026-02` | **+53.0%** (60%, 35tr) | **-21.2%** (42%, 33tr) | **-1.2%** (61%, 36tr) | **+7.1%** (67%, 6tr) |
| `2026-03` | **-21.4%** (43%, 30tr) | **-36.8%** (42%, 24tr) | **-25.3%** (44%, 34tr) | 0,0% (0 tr) |
| `2026-04` | **+4.5%** (52%, 42tr) | **-29.8%** (44%, 41tr) | **-4.3%** (48%, 42tr) | **+14.1%** (58%, 24tr) |
| `2026-05` | **-16.7%** (47%, 30tr) | **-0.4%** (55%, 29tr) | **-2.3%** (62%, 32tr) | 0,0% (0 tr) |
| `2026-06` | **-11.0%** (43%, 37tr) | **-30.7%** (42%, 33tr) | **-19.7%** (42%, 40tr) | **-1.1%** (50%, 12tr) |
| `2026-07` | **+34.1%** (52%, 46tr) | **-56.1%** (36%, 45tr) | **-10.3%** (65%, 46tr) | **+4.0%** (50%, 20tr) |
| `2026-08` | **+13.5%** (50%, 38tr) | **-20.8%** (53%, 38tr) | **-5.7%** (61%, 38tr) | **-7.4%** (53%, 30tr) |
| `2026-09` | **+37.3%** (50%, 44tr) | **-55.0%** (33%, 42tr) | **+34.0%** (68%, 44tr) | **-5.1%** (42%, 12tr) |
| `2026-10` | **+3.1%** (45%, 40tr) | **-42.3%** (45%, 40tr) | **-25.4%** (38%, 42tr) | 0,0% (0 tr) |
| `2026-11` | **+37.9%** (49%, 35tr) | **-11.5%** (45%, 29tr) | **+47.4%** (64%, 42tr) | **+1.2%** (67%, 12tr) |
| `2026-12` | **+0.1%** (50%, 2tr) | **-5.9%** (0%, 2tr) | **+0.7%** (100%, 2tr) | **-1.2%** (50%, 2tr) |

## 3. Perbandingan Rank #1 vs Rank #2 (YTD 2026)

| Strategi | Rank #1 WR (Avg Net) | Rank #2 WR (Avg Net) |
|---|---|---|
| `S07_HighATR_Momentum_Top2_TP1.5` | 51.2% (`+0.67%`) | 49.0% (`+0.98%`) |
| `S07_NoARA_Top2_TP1.5` | 44.0% (`-1.27%`) | 42.6% (`-1.62%`) |
| `S01_GapUpHold_Top2_TP1` | 55.3% (`-0.12%`) | 54.8% (`+0.01%`) |
| `S02_GapUpHold_Regime_Top2_TP1.5` | 52.0% (`+0.79%`) | 56.0% (`+0.73%`) |

## 4. Audit Transparansi Eksekusi: Worst-Case (SL-First) vs Jual di Open (0 Ambiguitas) vs Best-Case (TP-First)

> **Temuan Kritis:** Pada data candle harian, jika harga High sempat menyentuh TP **dan** Low menyentuh SL (`BothHit`), kita tidak bisa menebak mana yang lebih dulu tanpa data tick. Untuk menghilangkan 100% ambiguitas tersebut, berikut perbandingan 3 mode eksekusi di 220 hari bursa YTD 2026 (semua **Net potong fee `-0,60%`**, **Zero-Lookahead**):

| Strategi | Mode Eksekusi | Trade | WR Gross / Net | Avg Net/Trade | **Akumulasi Net (Aditif)** | Net PF | Max DD |
|---|---|---:|---|---:|---:|---:|---:|
| **`S07_HighATR_Momentum_Top2`** | Worst-Case (SL-First) | 419 | 50,1% / 49,9% | +0,83% | **+192,8%** | 1,34 | -44,0% |
| **`S07_HighATR_Momentum_Top2`** | **Jual di Open (0 Ambiguitas)** | 419 | **55,6% / 49,6%** | **+2,00%** | **+436,5%** | **2,62** | **-15,6%** |
| **`S07_HighATR_Momentum_Top2`** | Best-Case (TP-First) | 419 | 76,1% / 75,9% | +2,64% | +572,9% | 4,04 | -9,7% |
| **`S02_GapUpHold_Regime_Top2`** | Worst-Case (SL-First) | 150 | 54,0% / 54,0% | +0,76% | **+57,0%** | 1,36 | -21,7% |
| **`S02_GapUpHold_Regime_Top2`** | **Jual di Open (0 Ambiguitas)** | 150 | **57,3% / 55,3%** | **+2,20%** | **+164,8%** | **4,34** | **-7,7%** |
| **`S02_GapUpHold_Regime_Top2`** | Best-Case (TP-First) | 150 | 76,7% / 76,7% | +2,18% | +163,6% | 3,37 | -7,5% |
| **`S01_GapUpHold_Top2`** | Worst-Case (SL-First) | 438 | 55,0% / 55,0% | -0,06% | -12,3% | 0,97 | -63,0% |
| **`S01_GapUpHold_Top2`** | **Jual di Open (0 Ambiguitas)** | 438 | **53,2% / 47,3%** | **+1,03%** | **+226,4%** | **2,28** | **-14,3%** |
| **`S01_GapUpHold_Top2`** | Best-Case (TP-First) | 438 | 74,4% / 74,4% | +1,12% | +245,1% | 2,32 | -10,8% |

**Kesimpulan Praktis:** Keunggulan asli BSJP di BEI ada di **gap pembukaan pagi (`09:00 WIB`)**. Menjual langsung di **Open** justru menghasilkan **Profit Factor lebih tinggi (`S02 PF 4,34`, `S07 PF 2,62`)**, **Max Drawdown jauh lebih kecil (`-7,7%` hingga `-15,6%`)**, dan **bebas 100% dari drama kocokan intraday**.
