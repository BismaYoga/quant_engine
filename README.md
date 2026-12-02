# Quant Engine — 100-Method IDX Daily Ensemble & Self-Learning Evaluator

Mesin analisis kuantitatif saham Bursa Efek Indonesia (BEI / IDX) berbasis **100 metode berbeda** (10 Pilar: Intraday Microstructure, Multi-Timeframe 5m/15m/1H, Daily Trend, Oscillators, Volume/Smart Money, Price Action, Quant/Statistik, Sentimen Internasional & Komoditas Global, Sentimen Nasional & Fundamental, serta Hybrid Combo & Adaptive Slot Champion).

## Arsitektur
- `db.py` — Database SQLite mandiri (`quant_100.db`, WAL mode) dengan tabel `runs`, `predictions`, `evaluations`, `macro_snapshots`, dan leaderboard adaptif terpisah per slot (`SLOT_PREOPEN`, `SLOT_MIDDAY`, `SLOT_CLOSING`).
- `macro.py` — Penarik data live sentimen global & domestik (S&P 500, Nasdaq, Dow, VIX, US 10Y, Nikkei, Hang Seng, Kospi, WTI/Brent Oil, Emas, Tembaga, USD/IDR, DXY, IHSG).
- `methods_100.py` — Implementasi 100 metode dengan skor kontinu `0..100` dan metode `#100` (*Adaptive Slot Champion*) yang otomatis memberi bobot lebih besar pada metode dengan Win Rate & Avg Return tertinggi di slot terkait.
- `runner.py` — Orkestrator siklus harian + generator laporan Markdown di `reports/`.

## Jadwal Otomatis (Senin–Jumat, WITA)
- **09:30 WITA (`morning_refresh`):** Update makro semalam (Wall Street/Asia/Komoditas/USD-IDR) & refresh prediksi `SLOT_PREOPEN`.
- **10:15 WITA (`eval_preopen`):** Pengujian #1 — evaluasi 100 metode untuk `SLOT_PREOPEN`.
- **12:00 WITA (`midday_cycle`):** Pengujian #2 — evaluasi `SLOT_MIDDAY` + analisis 100 metode untuk `SLOT_CLOSING`.
- **17:05 WITA (`closing_cycle`):** Pengujian #3 — evaluasi `SLOT_CLOSING` + prediksi `SLOT_PREOPEN` & `SLOT_MIDDAY` untuk hari bursa berikutnya.

## Cara Menjalankan Manual
```bash
python3 runner.py --action morning_refresh
python3 runner.py --action eval_preopen
python3 runner.py --action midday_cycle
python3 runner.py --action closing_cycle
```
