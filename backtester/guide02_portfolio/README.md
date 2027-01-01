# Guide 01 Multi-Stock Portfolio Backtester (`backtester/guide02_portfolio/`)

Causal, deterministic daily whole-share portfolio backtester and baseline strategy runner implementing **Week 2 Guide 01** on a single shared cash balance (`Python` stdlib only, zero external runtime dependencies or network access).

- **Builder:** Richa (`@Richa-techhub`)
- **Designated Validator (`CODEOWNERS`):** Vanshika (`@Vansu18`) — **Independent validation COMPLETE (`APPROVED` in [`VALIDATION.md`](./VALIDATION.md))**
  - *Scope note:* Vanshika's `2026-12-31` sign-off in [`VALIDATION.md`](./VALIDATION.md) applies to the pre-branch handover package (`replay.py`, `strategy.py`, `worksheet.csv`, and `outputs/`) that she independently verified. Any post-review documentation changes or final PR contents on `week2/guide01-portfolio-backtester` must be reconfirmed by `@Vansu18` before merging.
- **Parent Component:** [Backtesting Engine (`backtester/`)](../README.md) · **Root Validation Plan:** [VALIDATION.md](../../VALIDATION.md)

> **Scope Distinction:** This package implements the Week 2 Guide 01 whole-share portfolio lab (`replay.py` and `strategy.py`). It stays completely separate from the Week 1 single-stock labs ([`guide01_practice/`](../guide01_practice/README.md), [`guide01_own_stock/`](../guide01_own_stock/README.md)) and the Horizon Contract 1 CLI (`backtester/main.py` in open PR #13 / `horizon.yaml`).

---

## Files in This Folder

| File | Purpose |
|---|---|
| [`replay.py`](./replay.py) | Shared-cash, whole-share multi-stock replay engine |
| [`strategy.py`](./strategy.py) | Causal baseline strategy CLI (`--mode hold` and `--mode cross`) |
| [`DESIGN.md`](./DESIGN.md) | Architecture, accounting order, rounding, slippage, and missing-data policy |
| [`VALIDATION.md`](./VALIDATION.md) | Builder verification evidence and signed Validator (`@Vansu18`) checklist (`APPROVED` on `2026-12-31` handover snapshot) |
| [`worksheet.csv`](./worksheet.csv) | Completed 6-day manual hand ledger (`₹1,063.930` equity, `₹2.070` total fees) |
| [`outputs/`](./outputs/manual_base_fee0.001_slip0.txt) | Captured CLI outputs for manual/base, Buy-and-Hold, Crossover, and Stress runs |

---

## Prerequisites & Setup

- Python `3.11+` (`backtester/guide02_portfolio/` uses Python standard library modules only).
- Repository tests additionally require packages in [`../../requirements.txt`](../../requirements.txt) (`pytest`).
- Run commands from the repository root (`C:\Users\User\Desktop\genesis-singularity-horizon` or project root).

---

## Input CSV Formats & Validation Rules

### 1. Prices CSV (`prices.csv`)
- Required columns: `date`, `ticker`, `open`, `close` (`high`, `low`, `volume` accepted when present).
- Enforced invariants in `replay.py` (`load_prices`):
  - Strict `YYYY-MM-DD` calendar dates, BOM-safe (`utf-8-sig`), arbitrary input row order (`shuffle`-invariant).
  - Non-empty file, non-empty ticker names, and zero duplicate `(date, ticker)` rows (`duplicate` exits non-zero).
  - **Strict rectangular universe:** every date must contain the exact sorted ticker set `names` (`missing` exits non-zero).
  - Finite positive prices (`0 < open, close < inf`); `0`, negative, `nan`, or `inf` fail before any stdout is emitted.

### 2. Weights CSV (`weights.csv`)
- Required columns: `date`, `ticker`, `target_weight`.
- Enforced invariants in `replay.py` (`load_weights`):
  - Strict `YYYY-MM-DD` dates matching valid trading dates present in `prices.csv`.
  - No duplicate `(date, ticker)` keys and complete ticker set `names` on every weight date.
  - Finite weights `>= 0` with daily sum `<= 1.0 + 1e-10` (`overweight` exits non-zero).

### 3. Manual Worksheet (`worksheet.csv`)
- Columns: `date,shares_A,shares_B,cash,fees_today,equity,next_order_A,next_order_B` across `2026-01-05`–`2026-01-12` (cross-checked against `W2Guide01/worksheet.csv` inside `Singularity_Week2_Lab01.zip`).

---

## Engine Architecture & CLI Usage

### Replay CLI (`replay.py`)

```bash
python backtester/guide02_portfolio/replay.py <prices.csv> <weights.csv> [fee [slippage]] [--cash <amount>]
```

- **Defaults:** `fee = 0.001` (`0.1%`), `slippage = 0.0`, `--cash = 1000.0` (matches `W2Guide01/verify.py` positional `[prices, weights, fee, slippage]` calls directly).
- **Execution rules:**
  1. **Next-session open fills:** Evening targets set after day `d` close execute at the next chronologically sorted trading date's `open`.
  2. **Sells before buys (`A–Z`):** All sell orders (`sign = -1`) execute before buy orders (`sign = +1`) sorted alphabetically (`A` before `B`), releasing sell proceeds to fund buys on cash-constrained days (`2026-01-07` in `base`, `2026-01-09` in `cross`).
  3. **Slippage & `0.1%` fees:** `fill = open * (1 + sign * slippage)`; `cost = abs(q) * fill * fee`. Buy quantities are capped to `floor(cash / (fill * (1 + fee)) + 1e-10)` so `cash >= 0.0` always holds. Internal `cash` and `cost` remain unrounded floats between trades and format `:.4f` on output.
  4. **Daily mark-to-close valuation:** `equity = cash + sum(held[k] * close[day, k] for k in names)`.
  5. **Whole-share target sizing:** Every stock's next-day target uses the same shared closing `equity`: `floor(equity * w[k] / close[day, k] + 1e-10)`. Final-day evening targets (`2026-01-12`) remain unfilled because no next trading day exists.
  6. **Stdout ledger format:** Emits strictly `FILL <date> <ticker> <q> <fill:.4f> <cost:.4f>` and `DAY <date> <cash:.4f> <equity:.4f>`.

### Strategy CLI (`strategy.py`)

```bash
python backtester/guide02_portfolio/strategy.py --data <prices.csv> --out <weights.csv> --mode hold|cross
```

- **`--mode hold` (Buy-and-Hold):** Emits `0.8 / len(names)` (`0.4` for `A` and `0.4` for `B`, leaving `20%` cash) on the first day only (`target != previous`), avoiding daily drift rebalances.
- **`--mode cross` (Moving-Average Crossover):** Tracks closing history causally per ticker; once `len(closes) >= 3`, allocates `0.8 / len(names)` when exact unrounded `sum(closes[-2:]) / 2.0 > sum(closes[-3:]) / 3.0` (else `0`), emitting rows only when target weights change (`2026-01-07`, `2026-01-08`, `2026-01-12`).

---

## Missing-Data Policy & Known Limitations

- **Default policy:** Strict rectangular panel validation (`sorted(rows.keys()) == names` per trading day; errors cleanly before execution on any missing ticker/date combination or non-positive price).
- **Contract 1 NSE limitation:** Contract 1 `data/processed/prices.csv` (`61,334` rows across `1,241` dates and `50` tickers) contains `716` missing ticker-date slots (`44` complete-history tickers) due to staggered listings and `268` excluded non-`EQ` rows, plus opens up to `161,980.0`. Running unmodified strict `replay.py` on sparse `data/processed/prices.csv` rejects those gaps until an aligned complete-history subset or opt-in sparse policy (`Q3`) is chosen alongside `--cash` scaling (`Q4`).
- **Scope note:** No queuing, order-book depth, short selling, leverage, splits, or dividends are modeled inside `replay.py` (data pipeline corporate-action adjustments handle upstream prices).

---

## Saved Run Outputs & Expected Scenario Results

All four Guide 01 hand-in outputs were generated directly from [`replay.py`](./replay.py) and [`strategy.py`](./strategy.py) using the starter fixtures:

| Run | Command | Saved File (`outputs/`) | Final Cash & Equity |
|---|---|---|---|
| **Manual / Base** (`fee=0.001, slip=0`) | `replay.py prices.csv weights.csv 0.001 0` | [`outputs/manual_base_fee0.001_slip0.txt`](./outputs/manual_base_fee0.001_slip0.txt) | `1063.9300` / **`1063.9300`** (`2.070` total fees) |
| **Buy-and-Hold** (`fee=0.001, slip=0`) | `strategy.py --mode hold` -> `replay.py ... 0.001 0` | [`outputs/hold_fee0.001_slip0.txt`](./outputs/hold_fee0.001_slip0.txt) | `199.2000` / **`1007.2000`** |
| **MA Crossover** (`fee=0.001, slip=0`) | `strategy.py --mode cross` -> `replay.py ... 0.001 0` | [`outputs/cross_fee0.001_slip0.txt`](./outputs/cross_fee0.001_slip0.txt) | `615.8490` / **`930.8490`** |
| **Stress** (`fee=0.001, slip=0.002`) | `replay.py prices.csv weights.csv 0.001 0.002` | [`outputs/stress_fee0.001_slip0.002.txt`](./outputs/stress_fee0.001_slip0.002.txt) | `1059.7901` / **`1059.7901`** |

Additional verified starter scenarios: `free` (`1066.0000`), `cap` (`81.0820` cash / `1089.0820` equity, `9` shares `A`), `future` (`1063.9300`), `shuffle` (`1063.9300`), plus non-zero rejection on `duplicate`, `missing`, and `overweight`.

---

## Worked-Example Explanations & Section 10 / 13 Analysis

### Section 10 (`SG / 11`) — Crossover Losing-Run Decomposition

Both baseline runs start from the same `₹1,000` capital and `0.1%` fee rate (`slippage = 0`) across `2026-01-05`–`2026-01-12`:

- **Buy-and-Hold (`--mode hold`):** Ends at **`₹1,007.20`** (`+0.72%`).
- **Moving-Average Crossover (`--mode cross`):** Ends at **`₹930.849`** (approximately **`−6.92%`**, a total loss of **`₹69.151`**), decomposed exactly as:
  - **Realised `A` loss:** **`₹12`** (`4` shares of `A` bought at `2026-01-08` open `₹99`, sold at `2026-01-09` open `₹96`: `4 × (96 − 99) = −₹12`).
  - **Unrealised `B` loss:** **`₹56`** (`7` shares of `B` bought at `2026-01-09` open `₹53`, marked to `2026-01-12` close `₹45`: `7 × (45 − 53) = −₹56`).
  - **Transaction fees:** **`₹1.151`** (`₹0.396` buy `A` + `₹0.384` sell `A` + `₹0.371` buy `B`).
  - **Sum check:** `−12 − 56 − 1.151 = −₹69.151` (`1000 − 69.151 = ₹930.849`).
- **Reporting discipline:** Both strategies—including the losing crossover run—must be reported honestly rather than hidden or rescued by altering settings.

### Section 13 (`SG / 14`) — Required Worked-Example Questions

1. **Why is `B` held at 12 shares after being bought twice?**
   - `6` shares of `B` are bought at the `2026-01-06` open (reaching the `2026-01-05` target of `6` shares).
   - After `2026-01-06` closes (`equity = ₹1,025.298`, `B` close `₹48`, target weight `0.60`), the new target quantity is `floor(1025.298 × 0.60 / 48) = 12` shares.
   - Only `6` additional shares are bought at the `2026-01-07` open (`pending[B] - held[B] = 12 - 6 = +6`). A target weight defines the **desired total holding**, not an instruction to buy that many additional shares.

2. **Why does equity rise on January 8 without a trade?**
   - `weights.csv` has no decision row on `2026-01-07`, so `pending` stays empty and existing positions remain unchanged (`0` `A`, `12` `B`, cash `₹428.566`).
   - On `2026-01-08`, `B`'s closing price rises from `₹52` (`2026-01-07`) to `₹55` (`+₹3` per share across `12` held shares).
   - Mark-to-market portfolio equity increases by **`₹36`**, from **`₹1,052.566`** (`428.566 + 12 × 52`) to **`₹1,088.566`** (`428.566 + 12 × 55`).

3. **Why are 7 `B` shares still held at the end of crossover?**
   - On `2026-01-08` close, `B`'s last three closes (`48`, `52`, `55`) produce a two-day average of **`₹53.50`** (`(52 + 55) / 2`) against a three-day average of approximately **`₹51.67`** (`155 / 3`), turning `B`'s target weight to **`40%`** (while `A` turns off to `0%`).
   - Shared closing equity on `2026-01-08` is `₹983.604`, giving target shares `floor(983.604 × 0.40 / 55) = 7`.
   - Those **`7` shares of `B`** are bought at the `2026-01-09` open (and remain held through `2026-01-09` and `2026-01-12` with `₹615.849` cash). The final `2026-01-12` evening decision (`A = 0.4, B = 0`) cannot fill because there is no following trading day.

---

## Automated Tests & Verification

Run from the repository root:

```bash
# Focused Week 2 preflight, math-reference, and subprocess integration tests
pytest tests/test_week2_backtester_integration.py -v

# Full repository test suite
pytest -v
```

See [`VALIDATION.md`](./VALIDATION.md) for detailed builder test runs and Vanshika's (`@Vansu18`) signed `APPROVED` validation checklist (`2026-12-31` handover snapshot; reconfirmation required on final PR contents after post-review doc updates).
