# Backtest 10 Strategi Institusi Resmi KSEI (Mar – Nov 2026, Zero-Lookahead)

- **Waktu Analisis:** `2026-12-02 23:22:54 WITA`
- **Sumber Data Resmi:** Register KSEI `>1%` (`10` bulan: `2026-02-27` s/d `2026-11-30`, `943` emiten)
- **Periode Backtest:** `8` rilis bulanan (`Mar – Okt 2026`), Top-3 saham/bulan, entry ketat **T+3 hari bursa setelah tanggal rilis** (mengakomodasi lag publikasi), potong biaya `0.60%` round-trip.
- **Kandidat Live Desember 2026:** Dihitung dari rilis terbaru `2026-10-30 -> 2026-11-30`.

## 1. Perbandingan 10 Strategi Institusi KSEI (Diurutkan berdasarkan Win Rate 20 Hari / 1 Bulan)

| Strategi | Deskripsi | **Hold 10H (2 Mgg)** | **Hold 20H (1 Bln)** | **SL -8% / Trail 12%** |
|---|---|---|---|---|
| `K02_Foreign_Inflow_Pure` | Porsi Asing KSEI naik >= +0.5% (murni KSEI) | 33.3% WR / -6.44% / PF 0.45 (24tr) | **45.8% WR / -3.09% / Cum -74.2% / PF 0.78** (24tr) | 29.2% WR / -0.73% / PF 0.88 |
| `K05_Foreign_Plus_Uptrend` | Asing KSEI naik >= +0.3% + Harga > MA20 | 45.0% WR / -4.96% / PF 0.38 (20tr) | **45.0% WR / -4.43% / Cum -88.5% / PF 0.67** (20tr) | 35.0% WR / +0.61% / PF 1.13 |
| `K07_Inst_2M_Streak` | Institusi KSEI akumulasi 2 bulan BERTURUT-TURUT | 38.1% WR / -5.52% / PF 0.49 (21tr) | **42.9% WR / -5.30% / Cum -111.2% / PF 0.65** (21tr) | 33.3% WR / +0.64% / PF 1.12 |
| `K01_Inst_Inflow_Pure` | Porsi Institusi KSEI naik >= +0.5% (murni KSEI) | 37.5% WR / -2.68% / PF 0.71 (24tr) | **41.7% WR / -3.82% / Cum -91.7% / PF 0.71** (24tr) | 25.0% WR / -0.45% / PF 0.93 |
| `K03_New_Inst_Entry` | Ada >=1 Institusi BARU masuk >1% + total inst naik | 37.5% WR / -5.59% / PF 0.42 (24tr) | **41.7% WR / -9.40% / Cum -225.7% / PF 0.34** (24tr) | 25.0% WR / -3.57% / PF 0.41 |
| `K10_Whale_Absorb_Retail` | Total Pemegang >1% naik >= +1.0% (serap ritel <1%) + Harga > MA20 + CMF20 > 0 | 50.0% WR / -3.13% / PF 0.49 (20tr) | **40.0% WR / +0.20% / Cum +4.1% / PF 1.03** (20tr) | 25.0% WR / -4.21% / PF 0.25 |
| `K04_Inst_Plus_Uptrend` | Institusi KSEI naik >= +0.3% + Harga > MA20 | 52.4% WR / -1.09% / PF 0.80 (21tr) | **38.1% WR / -3.62% / Cum -76.0% / PF 0.70** (21tr) | 38.1% WR / +3.22% / PF 1.86 |
| `K06_Inst_CMF_Uptrend` | Institusi KSEI naik >= +0.2% + CMF20 > 0 + Harga > MA20 | 40.0% WR / -4.50% / PF 0.42 (20tr) | **35.0% WR / -7.99% / Cum -159.8% / PF 0.44** (20tr) | 30.0% WR / +0.40% / PF 1.08 |
| `K08_Foreign_2M_Streak` | Asing KSEI akumulasi 2 bulan BERTURUT-TURUT + Harga > MA20 | 30.8% WR / -6.69% / PF 0.24 (13tr) | **30.8% WR / -11.59% / Cum -150.6% / PF 0.16** (13tr) | 23.1% WR / -3.27% / PF 0.48 |
| `K09_NewInst_MA50_CMF` | Institusi Baru >1% + Harga > MA50 + CMF20 > 0 | 23.5% WR / -6.93% / PF 0.13 (17tr) | **11.8% WR / -14.79% / Cum -251.4% / PF 0.06** (17tr) | 11.8% WR / -6.07% / PF 0.12 |

## 2. Kandidat LIVE Desember 2026 (Rilis KSEI `30 Okt -> 30 Nov 2026`, Top 3 Metode Terbaik)

### `K02_Foreign_Inflow_Pure` (Backtest 20H: 45.8% WR, Avg -3.09%, PF 0.78)
| Saham | Harga | Δ Institusi | Δ Asing | Δ Total >1% | Inst Baru | CMF20 |
|---|---:|---:|---:|---:|---:|---:|
| **`DMAS`** | Rp 168 | +0.00% | +25.00% | +0.00% | 0 | -0.02 |
| **`BULL`** | Rp 260 | +5.38% | +5.38% | +0.70% | 1 | +0.01 |
| **`MMIX`** | Rp 232 | +0.80% | +4.17% | -1.10% | 1 | -0.51 |
| **`NATO`** | Rp 915 | +0.00% | +3.46% | -0.01% | 0 | +0.40 |
| **`ENRG`** | Rp 725 | +1.68% | +2.06% | -0.26% | 2 | +0.17 |

### `K05_Foreign_Plus_Uptrend` (Backtest 20H: 45.0% WR, Avg -4.43%, PF 0.67)
| Saham | Harga | Δ Institusi | Δ Asing | Δ Total >1% | Inst Baru | CMF20 |
|---|---:|---:|---:|---:|---:|---:|
| **`DMAS`** | Rp 168 | +0.00% | +25.00% | +0.00% | 0 | -0.02 |
| **`BULL`** | Rp 260 | +5.38% | +5.38% | +0.70% | 1 | +0.01 |
| **`ENRG`** | Rp 725 | +1.68% | +2.06% | -0.26% | 2 | +0.17 |
| **`INDF`** | Rp 7,375 | +1.21% | +1.21% | +1.21% | 1 | +0.07 |
| **`ELSA`** | Rp 625 | +1.03% | +1.03% | +1.03% | 1 | -0.01 |

### `K07_Inst_2M_Streak` (Backtest 20H: 42.9% WR, Avg -5.30%, PF 0.65)
| Saham | Harga | Δ Institusi | Δ Asing | Δ Total >1% | Inst Baru | CMF20 |
|---|---:|---:|---:|---:|---:|---:|
| **`BULL`** | Rp 260 | +5.38% | +5.38% | +0.70% | 1 | +0.01 |
| **`IATA`** | Rp 77 | +3.93% | +0.00% | +0.31% | 0 | -0.11 |
| **`ENRG`** | Rp 725 | +1.68% | +2.06% | -0.26% | 2 | +0.17 |
| **`DKFT`** | Rp 710 | +1.43% | +1.43% | +1.43% | 1 | -0.05 |
| **`DEWA`** | Rp 268 | +0.97% | +0.00% | -0.29% | 2 | -0.03 |

## 3. Optimasi Akurasi Tinggi Non-BSJP (Institusi KSEI + Likuid >= Rp 10M + TP/SL Terukur)

| Strategi | Aturan Entry & Exit | Win Rate Net | Avg Net | **Cum Net (8 Bln)** | **Profit Factor** | Trade |
|---|---|---:|---:|---:|---:|---:|
| **`K_Inst_Uptrend_TP8_SL8`** *(JUARA)* | Δ Inst KSEI >= +0.3%, Harga > MA20, Liq >= 10M • **TP +8% / SL -8% (25H)** | **66.7%** | **+1.63%** | **+34.2%** | **1.49** | 21 |
| **`K_Inst_Uptrend_TP6_SL8`** | Δ Inst KSEI >= +0.3%, Harga > MA20, Liq >= 10M • **TP +6% / SL -8% (20H)** | **66.7%** | +1.08% | +22.7% | 1.43 | 21 |
| `K_WhaleAbsorb_TP6_SL8` | Δ Total >1% >= +1.0% (serap ritel), Harga > MA20 • TP +6% / SL -8% | 63.6% | +0.31% | +6.8% | 1.10 | 22 |
| `K_For_Uptrend_TP6_SL8` | Δ Asing KSEI >= +0.3%, Harga > MA20 • TP +6% / SL -8% | 65.0% | +0.25% | +5.0% | 1.08 | 20 |
| `K04_Inst_Plus_Uptrend` *(Trail)* | Δ Inst KSEI >= +0.3%, Harga > MA20 • **SL -8% / Trail 12% (25H)** | 38.1% | **+3.22%** | **+67.6%** | **1.86** | 21 |

### Kandidat LIVE Desember 2026 — `K_Inst_Uptrend_TP8_SL8` (Rilis KSEI `30 Okt -> 30 Nov 2026`)
1. **`WIFI`** — Δ Institusi KSEI **`+25.1%`**
2. **`ADRO`** — Δ Institusi KSEI **`+12.8%`**
3. **`AADI`** — Δ Institusi KSEI **`+9.6%`**
4. **`BULL`** — Δ Institusi KSEI **`+5.4%`**
