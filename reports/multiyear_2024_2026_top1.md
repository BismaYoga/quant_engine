# Uji 3 Tahun Penuh (`2024-01-02` s/d `2026-12-02`) — TOP 1 Saja (Opsi #1, Zero-Lookahead)

- **Waktu Analisis:** `2026-12-02 20:59:29 WITA`
- **Periode:** `2024-01-02` s/d `2026-12-02` (`693` hari bursa, warm-up kausal dari `2023`)
- **Semesta Saham:** `626` saham BEI likuid + `15` indikator makro global
- **Benchmark IHSG (`2024–2026`):** `7323.6` -> `5434.6` (**`-25.79%`**) | Gate OPEN: `349/693` hari (`50.4%`)
- **Biaya Realistis:** `-0,60%` round-trip (`0,15%` beli + `0,25%` jual + `0,20%` slippage)

## Mode: Jual di Open (0 Ambiguitas) — Opsi #1 Saja (`Top 1`)

| Strategi (Top 1) | Total Trade | **WR Gross (>0%)** | **WR Net (>0% potong fee)** | Avg Net/Trade | **Akumulasi Net (Aditif)** | Net PF | Max DD | Avg Win / Loss | Max Streak W/L |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `S02_GapUpHold_Regime_Top1` | 344 | **61.6%** (212/344) | **57.0%** (196/344) | +1.56% | **+535.0%** | **2.45** | -79.4% | `+4.61%` / `-2.50%` | 9 / 6 |
| `S07_HighATR_Momentum_Top1` | 679 | **59.9%** (407/679) | **53.6%** (364/679) | +1.67% | **+1132.8%** | **2.54** | -80.7% | `+5.13%` / `-2.34%` | 9 / 9 |
| `S01_GapUpHold_Top1` | 689 | **57.0%** (393/689) | **49.8%** (343/689) | +1.13% | **+781.7%** | **2.67** | -34.8% | `+3.65%` / `-1.35%` | 8 / 8 |

### Konsistensi per Tahun (`2024`, `2025`, `2026`) — Jual di Open (0 Ambiguitas)

| Strategi (Top 1) | 2024 (WR Gross / WR Net / Total Net) | 2025 (WR Gross / WR Net / Total Net) | 2026 (WR Gross / WR Net / Total Net) |
|---|---|---|---|
| `S02_GapUpHold_Regime_Top1` | **65.0%** / 57.7% (**+80.1%**, 123tr) | **63.7%** / 58.9% (**+290.9%**, 146tr) | **52.0%** / 52.0% (**+164.0%**, 75tr) |
| `S07_HighATR_Momentum_Top1` | **60.9%** / 49.8% (**+187.5%**, 233tr) | **61.8%** / 57.9% (**+561.0%**, 233tr) | **56.8%** / 53.1% (**+384.3%**, 213tr) |
| `S01_GapUpHold_Top1` | **58.5%** / 48.3% (**+251.9%**, 234tr) | **58.1%** / 51.3% (**+308.8%**, 236tr) | **54.3%** / 49.8% (**+220.9%**, 219tr) |

## Mode: Worst-Case (SL-First) — Opsi #1 Saja (`Top 1`)

| Strategi (Top 1) | Total Trade | **WR Gross (>0%)** | **WR Net (>0% potong fee)** | Avg Net/Trade | **Akumulasi Net (Aditif)** | Net PF | Max DD | Avg Win / Loss | Max Streak W/L |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `S02_GapUpHold_Regime_Top1` | 344 | **51.5%** (177/344) | **51.5%** (177/344) | +0.11% | **+36.8%** | **1.04** | -92.2% | `+5.22%` / `-5.31%` | 8 / 9 |
| `S07_HighATR_Momentum_Top1` | 679 | **54.3%** (369/679) | **54.3%** (369/679) | +0.48% | **+327.4%** | **1.21** | -93.1% | `+5.20%` / `-5.13%` | 9 / 6 |
| `S01_GapUpHold_Top1` | 689 | **59.8%** (412/689) | **59.4%** (409/689) | +0.21% | **+147.5%** | **1.13** | -75.0% | `+3.16%` / `-4.09%` | 13 / 8 |

### Konsistensi per Tahun (`2024`, `2025`, `2026`) — Worst-Case (SL-First)

| Strategi (Top 1) | 2024 (WR Gross / WR Net / Total Net) | 2025 (WR Gross / WR Net / Total Net) | 2026 (WR Gross / WR Net / Total Net) |
|---|---|---|---|
| `S02_GapUpHold_Regime_Top1` | **52.8%** / 52.8% (**-84.2%**, 123tr) | **50.0%** / 50.0% (**+62.0%**, 146tr) | **52.0%** / 52.0% (**+59.0%**, 75tr) |
| `S07_HighATR_Momentum_Top1` | **55.4%** / 55.4% (**-101.8%**, 233tr) | **56.2%** / 56.2% (**+285.8%**, 233tr) | **51.2%** / 51.2% (**+143.4%**, 213tr) |
| `S01_GapUpHold_Top1` | **64.1%** / 63.2% (**+77.2%**, 234tr) | **58.5%** / 58.1% (**+80.4%**, 236tr) | **56.6%** / 56.6% (**-10.1%**, 219tr) |
