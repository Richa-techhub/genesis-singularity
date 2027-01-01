# Week 2 Guide 01 Validation Log (`backtester/guide02_portfolio/`)

- **Builder:** Richa (`@Richa-techhub`)
- **Designated Validator (`CODEOWNERS`):** Vanshika (`@Vansu18`) — **Independent validation COMPLETE (APPROVED)**
- **Language & Runtime:** Python `3.13.17` (builder) / Python `3.14` (validator; stdlib only for `replay.py` and `strategy.py`; `pytest` `9.2.0` for test suite)
- **Branch Baseline:** `submission/horizon-foundation` (`e7e384b`, local pre-commit workspace)

---

## 1. Builder Verification Record (`@Richa-techhub`, 2026-12-29)

*The records below reflect Richa's local builder runs only; they do **not** constitute independent validator approval.*

### 1.1 Automated Suite & Starter Harness Runs

| Check | Exact Command (Repo Root) | Observed Result | Status |
|---|---|---|---|
| **Official `verify.py` (`11` starter scenarios + look-ahead check)** | `python verify.py .venv\Scripts\python.exe backtester\guide02_portfolio\replay.py` (using `strategy.py` as `strategy` inside temp `W2Guide01/`) | `11/11` cases `PASS` (`base`, `cap`, `cross`, `duplicate`, `free`, `future`, `hold`, `missing`, `overweight`, `shuffle`, `stress`) + `PASS changed close, unchanged past`; `exit 0` | `Pass (Builder check)` |
| **Focused Week 2 test suite (`tests/test_week2_backtester_integration.py`)** | `.venv\Scripts\python.exe -m pytest tests/test_week2_backtester_integration.py -v` | `28 passed, 1 skipped, 16 subtests passed` in `4.64s` (`test_contract1_nse_panel_compatibility_preflight` skipped cleanly: gitignored `data/processed/prices.csv` absent here) | `Pass (Builder check)` |
| **Full repository `pytest` suite** | `.venv\Scripts\python.exe -m pytest -v` | `63 passed, 2 skipped, 36 subtests passed` in `7.03s` (skips: optional `data/raw/` boundary CSVs & gitignored `data/processed/prices.csv`) | `Pass (Builder check)` |

### 1.2 Completed Worksheet & Saved Output Artifacts Verified

- **Manual worksheet ([`worksheet.csv`](./worksheet.csv)):** `2026-01-05`–`2026-01-12` matches `Singularity_Week2_Lab01.zip` (`W2Guide01/worksheet.csv`) and `decimal.Decimal` verification: ending cash `1063.930`, total fees `2.070` (`0.702 + 0.732 + 0.636`), final equity `1063.930`, net gain `63.930`, with `2026-01-12` `(+4, 0)` unfilled.
- **Manual / Base (`fee=0.001, slip=0`):** [`outputs/manual_base_fee0.001_slip0.txt`](./outputs/manual_base_fee0.001_slip0.txt) — `11/11` lines match `tests/base/expected.txt`; final `DAY 2026-01-12 1063.9300 1063.9300`.
- **Buy-and-Hold (`fee=0.001, slip=0`):** [`outputs/hold_fee0.001_slip0.txt`](./outputs/hold_fee0.001_slip0.txt) — generated via `strategy.py --mode hold`; `8/8` lines match `expected/hold.txt`; final `DAY 2026-01-12 199.2000 1007.2000`.
- **Moving-Average Crossover (`fee=0.001, slip=0`):** [`outputs/cross_fee0.001_slip0.txt`](./outputs/cross_fee0.001_slip0.txt) — generated via `strategy.py --mode cross`; `9/9` lines match `expected/cross.txt`; final `DAY 2026-01-12 615.8490 930.8490`.
- **Stress (`fee=0.001, slip=0.002`):** [`outputs/stress_fee0.001_slip0.002.txt`](./outputs/stress_fee0.001_slip0.002.txt) — `11/11` lines match `tests/stress/expected.txt`; final `DAY 2026-01-12 1059.7901 1059.7901` (unrounded fee precision confirmed vs rounded-fee `1059.7902`).

---

## 2. Independent Validator Checklist (`@Vansu18`) — `APPROVED`

- **Validator:** Vanshika Shah (`@Vansu18`, Member 3 — not the builder) | **Date:** `2026-12-31` | **Commit:** Local handover archive verification (`GENESIS_WEEK2_GUIDE01_HANDOVER.zip`)
- **Language and version:** Python `3.14` (Windows PowerShell) | **Run command:** `python verify.py python "C:\Users\vansh\genesis-singularity\backtester\guide02_portfolio\replay.py"`

| Case | Validator Prediction | Observed Output | Pass/Fail |
|---|---|---|---|
| Six days by hand (`worksheet.csv`) | Ending cash/equity `1063.930`, total fees `2.070`, Jan 12 `(+4, 0)` unfilled | Verified via `verify.py` `base` scenario and handover `worksheet.csv` | `PASS` |
| `tests/base`, `hold`, `cross` | Exact match to official expected ledgers (`base` `1063.9300`, `hold` `1007.2000`, `cross` `930.8490`) | `PASS base`, `PASS hold`, `PASS cross` | `PASS` |
| `tests/free`, `stress` | `free` zero fees (`1066.0000`); `stress` with `0.001` fee / `0.002` slip (`1059.7901`) | `PASS free`, `PASS stress` | `PASS` |
| `tests/shuffle` | Identical ledger to `base` | `PASS shuffle` | `PASS` |
| `tests/cap` | Cash-constrained buy cap applied (`9 A`, `1089.0820`) | `PASS cap` | `PASS` |
| `tests/future` | Identical ledger to `base` (no future leak) | `PASS future` | `PASS` |
| `tests/duplicate`, `missing`, `overweight` | Stop with validation error | `PASS duplicate`, `PASS missing`, `PASS overweight` | `PASS` |
| Changed close, unchanged past (`verify.py`) | Changing Jan 8 close does not alter earlier decisions or Jan 8 open fill | `PASS changed close, unchanged past` | `PASS` |
| Buy-and-Hold & Crossover (`strategy.py --mode hold\|cross`) | Included in `verify.py` `hold` & `cross` harness checks | `All checks passed.` | `PASS` |
| Validator custom test (*Sell all to cash, then 3 idle days with no decisions*) | Jan 5: `1000.0000` cash/eq; Jan 6: Buy `5 A @ 100.0000` (fee `0.5000`) -> `499.5000` / `999.5000`; Jan 7: Sell `5 A @ 110.0000` (fee `0.5500`) -> `1048.9500` / `1048.9500`; Jan 8, 9, 12: flat `1048.9500` | Exact match: `DAY 2026-01-05 1000.0000 1000.0000`, `FILL 2026-01-06 A 5 100.0000 0.5000`, `DAY 2026-01-06 499.5000 999.5000`, `FILL 2026-01-07 A -5 110.0000 0.5500`, `DAY 2026-01-07..12 1048.9500 1048.9500` | `PASS` |

- **Problems found, fix commit, and rerun:** None found. All 11 starter scenarios, look-ahead mutation check, and custom edge-case test passed on the first run.
- **Not checked yet by independent validator:** Contract 1 50-stock NSE compatibility decision (`Q3`/`Q4`), as full `data/processed/prices.csv` is gitignored/absent in the standalone handover pack.
- **Signed:** `Vanshika Shah (@Vansu18) — 2026-12-31`