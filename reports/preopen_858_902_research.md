# Riset Zero-Lookahead Pre-Opening: Match 08:58 WIB → Jual 09:02 WIB

- **Tanggal Riset:** `2026-12-03 02:52 WITA`
- **Data Riil Intraday:** Bar **2-menit** Yahoo Finance (`09:00` → `09:02` WIB) untuk **`100` saham BEI paling likuid**, **`31` hari bursa** (`2026-10-21` s/d `2026-12-02`), total **`2978` observasi**.
- **Protokol Zero-Lookahead:** Saringan 100% hanya memakai data harian `T-1` + `IEP Gap` Pre-Opening (`08:57 WIB`). Exit tepat di `09:02:00 WIB` (`Close` bar 2-menit pertama).
- **Baseline acak (tanpa screening):** WR Gross `35.1%` | WR Net (`-0,40%` fee) **`30.5%`** | Avg `-0.46%` | PF `0.41`.
- **Kombinasi Diuji:** `354` kombinasi valid (`>= 15` trade) | **Lolos Walk-Forward (`IS PF >= 1,1` & `OOS PF >= 1,1`):** **`5`** strategi.

## 1. Juara Walk-Forward (Konsisten IS & OOS — Fee 0,40%)

| # | Kombinasi Screening (Diketahui <= 08:57 WIB) | Trade | WR Gross | **WR Net (-0,4%)** | WR Net (-0,6%) | Avg Net | PF | IS WR/PF | OOS WR/PF | Exit 09:04 WR |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `IEP_Up_Strong(+2.0..+6.0%) + Prev_Oversold5D(Ret5<=-5) + BigLiq>=50M` | 51 | 58.8% | **54.9%** | 51.0% | +0.36% | **1.51** | 54.1% / 1.35 | 57.1% / 2.50 | 45.1% |
| 2 | `IEP_Down_Deep(-6..-2%) + Prev_Any + All_Liq>=10M` | 189 | 55.0% | **52.4%** | 44.4% | +0.10% | **1.17** | 54.9% / 1.13 | 46.4% / 1.27 | 54.5% |
| 3 | `IEP_Up_Strong(+2.0..+6.0%) + Prev_HighVol(RVOL>=2.0) + Price<500_Liq>=10M` | 22 | 50.0% | **50.0%** | 50.0% | +0.52% | **1.58** | 54.5% / 1.95 | 45.5% / 1.34 | 45.5% |
| 4 | `IEP_Down_Deep(-6..-2%) + Prev_Any + Price500_2000_Liq>=15M` | 56 | 55.4% | **50.0%** | 42.9% | +0.18% | **1.33** | 47.6% / 1.19 | 57.1% / 1.77 | 51.8% |
| 5 | `IEP_Up_Strong(+2.0..+6.0%) + Prev_HighVol(RVOL>=2.0) + BigLiq>=50M` | 33 | 45.5% | **42.4%** | 39.4% | +0.25% | **1.34** | 46.7% / 1.58 | 38.9% / 1.21 | 30.3% |

## 2. Top 10 Berdasarkan Akurasi Bersih Tertinggi (Semua 31 Hari)

| # | Kombinasi Screening | Trade | WR Gross | **WR Net (-0,4%)** | Avg Net | PF | Hit ≥ +1% (2 mnt) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | `IEP_Down_Any(<=-0.5%) + Prev_HighVol(RVOL>=2.0) + Price500_2000_Liq>=15M` | 16 | 68.8% | **62.5%** | +0.67% | 2.42 | 56.2% |
| 2 | `IEP_Down_Deep(-6..-2%) + Prev_HighVol(RVOL>=2.0) + All_Liq>=10M` | 28 | 57.1% | **57.1%** | +0.17% | 1.22 | 71.4% |
| 3 | `IEP_Down_Deep(-6..-2%) + Prev_HighVol(RVOL>=2.0) + BigLiq>=50M` | 23 | 56.5% | **56.5%** | +0.09% | 1.10 | 73.9% |
| 4 | `IEP_Down_Deep(-6..-2%) + Prev_Any + Price<500_Liq>=10M` | 89 | 56.2% | **56.2%** | +0.06% | 1.09 | 70.8% |
| 5 | `IEP_Down_Deep(-6..-2%) + Prev_Any + BigLiq>=50M` | 104 | 59.6% | **55.8%** | +0.12% | 1.23 | 55.8% |
| 6 | `IEP_Down_Deep(-6..-2%) + Prev_HighVol(RVOL>=2.0) + Price<500_Liq>=10M` | 20 | 55.0% | **55.0%** | -0.05% | 0.95 | 65.0% |
| 7 | `IEP_Up_Strong(+2.0..+6.0%) + Prev_Oversold5D(Ret5<=-5) + BigLiq>=50M` | 51 | 58.8% | **54.9%** | +0.36% | 1.51 | 62.7% |
| 8 | `IEP_Up_Strong(+2.0..+6.0%) + Prev_Oversold5D(Ret5<=-5) + Price500_2000_Liq>=15M` | 24 | 58.3% | **54.2%** | +0.30% | 1.50 | 58.3% |
| 9 | `IEP_Up_Strong(+2.0..+6.0%) + Prev_RedWeakClose(Chg<=-1.5,IBS<=35) + BigLiq>=50M` | 26 | 57.7% | **53.8%** | +0.22% | 1.22 | 65.4% |
| 10 | `IEP_Up_Mid(+1.0..+3.5%) + Prev_RedWeakClose(Chg<=-1.5,IBS<=35) + Price>2000_Liq>=30M` | 15 | 53.3% | **53.3%** | +0.06% | 1.09 | 53.3% |