# Backtesting Engine (`backtester/`)

Replays historical target portfolio weights causally without look-ahead bias: reads daily OHLC prices up to the execution date, maps decisions made at day `d`'s close to the next trading day's open, deducts two-sided proportional transaction costs, marks holdings to market at each close, and writes daily portfolio equity.

> **Current Status:**
> - **Merged on `main` (Week 1 & Horizon Foundation):** Guide 01 five-day accounting exercises in [`guide01_practice/`](./guide01_practice/README.md) (PR #4) and [`guide01_own_stock/`](./guide01_own_stock/README.md) (PR #7), both independently validated by `@Vansu18`; Horizon submission foundation (`horizon.yaml`, `Dockerfile`, `.dockerignore`) merged in PR #12 (`2cdbb86`).
> - **Implemented in PR #13 (`backtester/horizon-cli` -> `main`, NOT yet merged):** Causal multi-stock Horizon CLI ([`main.py`](./main.py)) and 19 local spec tests ([`../tests/test_backtester_horizon.py`](../tests/test_backtester_horizon.py)). Currently awaiting `main`-targeted GitHub Actions CI run and independent `@Vansu18` validation/approval.
> - **Docker offline check (temporary verification run `52312902111`):** Container build (`python:3.13-slim`) and `--network none` execution passed in GitHub Actions on the combined PR #12 + PR #13 + `main` tree (`5b3bc06` / `99a4594`).
> - **Pending external verification:** Independent validation by `@Vansu18` and official Horizon portal grading against the 19 hidden evaluator cases remain pending (`NOT TESTED`).

## Ownership

| Role | Member |
|---|---|
| Builder | Richa (`@Richa-techhub`) |
| Validator (`CODEOWNERS`) | Vanshika (`@Vansu18`) |

## Guide 01 Exercises vs. Horizon CLI

| Component | Purpose | Inputs / Arguments | Output |
|---|---|---|---|
| [`guide01_practice/replay.py`](./guide01_practice/replay.py), [`guide01_own_stock/replay.py`](./guide01_own_stock/replay.py) | Week 1 fixed 5-day single-stock integer-share arithmetic labs | Zero CLI flags; reads fixed 5-row `lab_prices.csv` with hardcoded `PLANNED_TRADES` | Prints daily accounting text rows to stdout |
| [`main.py`](./main.py) | General causal multi-ticker fractional-share Horizon backtester (`backtester_spec_v1.md`) | `--prices`, `--weights`, `--cash`, `--cost`, `--out` | Writes `date,equity` CSV to `--out` |

[`main.py`](./main.py) reuses `parse_iso_date` from [`guide01_own_stock/replay.py`](./guide01_own_stock/replay.py) and adapts its open-fill, proportional fee, and mark-to-close equations to arbitrary multi-stock, multi-day portfolios using Python standard library modules only (zero external runtime dependencies or network calls).

## Horizon CLI and File Contracts

```bash
python backtester/main.py --prices {prices} --weights {weights} --cash {cash} --cost {cost} --out {out}
```

### Input CSVs
- Both CSVs support UTF-8 BOM (`utf-8-sig`), LF or CRLF line endings, stripped header names, and arbitrary row ordering.
- **`--prices` (`prices.csv`):** Must include columns `date`, `ticker`, `open`, `close` (`high`, `low`, `volume` are accepted when present in 7-column Contract 1 files). Strict `YYYY-MM-DD` dates and unique `(date, ticker)` keys are enforced. Blank/`NaN` cells (`""`, `na`, `n/a`, `nan`, `none`, `null`) parse as missing (`None`); non-numeric or `<= 0` prices fail with exit code `1`. A header-only `prices.csv` writes a header-only `equity.csv`.
- **`--weights` (`weights.csv`):** Must include columns `date`, `ticker`, `weight` with strict `YYYY-MM-DD` dates, unique `(date, ticker)` keys, and finite weights `>= 0`. Per-date sums must satisfy `sum(weight) <= 1.0 + 1e-9`. A header-only `weights.csv` is valid and holds `--cash` flat across all trading dates.
- **`--cash` & `--cost`:** Both must be finite floats `>= 0`.

### Output CSV (`--out`, `equity.csv`)
- Writes columns `date,equity` sorted ascending across every distinct trading date present in `prices.csv` (`repr(float(equity_val))` preserving full IEEE-754 precision within Horizon's `1e-6` relative tolerance).

## Implemented Spec Rules (`R1`–`R12` + Clarifications)

Behavior below matches [`main.py`](./main.py) (implementing the Starter Pack's `docs/backtester_spec_v1.md`):

| Rule | Implemented Behavior in `backtester/main.py` |
|---|---|
| `R1` | A weight row dated `d` represents a decision after `d`'s close and executes at the open of the earliest trading date strictly after `d` (`bisect_right(trading_dates, w_date)`). |
| `R2` | Any date present in `weights.csv` that maps to a trading open is a full rebalance target; any held ticker omitted from that date's rows receives target weight `0.0` and is sold. |
| `R3` | Non-rebalance trading dates execute no trades; existing share counts drift with closing prices. |
| `R4` & `R7` *(Clarified)* | At an execution open, `tradable_value` (`V`) equals `cash + sum(shares * open)` across held tickers that have a valid `open` on that date (`Clarified R4 with R7`: held tickers absent or blank-open on the execution open are excluded from `V`). Each tradable ticker targets `target_qty = (target_weight * V) / open` (fractional shares allowed). Halted or not-yet-listed tickers (no row or missing `open`) keep existing shares and their rebalance target lapses (`R7`). |
| `R5` | Every non-zero trade (`trade_qty = target_qty - current_qty`) charges `fee = cost * abs(trade_qty * open)` to `cash` (`cash -= trade_qty * open + fee`), for both buys and sells. |
| `R6` | When `trade_qty == 0.0`, no trade occurs and zero cost is charged. |
| `R8` | Weight dates on or after the last trading date in `prices.csv` never execute. |
| `R9` *(Clarified)* | Non-trading weight dates (weekends/holidays) map via `bisect_right` to the next trading open; weight dates strictly before the first price date execute at the first trading open; when multiple weight dates precede the same execution open, iterating sorted `w_date`s ensures only the **latest** weight date executes. |
| `R10` | Daily mark-to-close equity is `cash + sum(shares * mark_price)`. Held tickers without a valid close on that day keep their prior `last_close` (or fall back to `bar.open_price` only if newly bought at that day's open with no prior close). |
| `R11` | Arbitrary row order in `prices.csv` and `weights.csv` is sorted deterministically by `(date, ticker)`. |
| `R12` | Enforces `weight >= 0` and daily `sum(weights) <= 1.0 + 1e-9`; never rescales target weights when transaction costs push `cash` below zero during a `sum(w) <= 1` rebalance. |

## Prerequisites

- Python 3.11+ (CI and root `Dockerfile` target Python `3.13`; tests verified locally on Python `3.13.17`) and dependencies in [`../requirements.txt`](../requirements.txt) for `pytest` and data-pipeline tests (`backtester/main.py` itself uses stdlib only).

## Local Tests and Reproduction

Run tests from the **repository root**:

```bash
# 19-case backtester specification suite
.venv\Scripts\python.exe -m pytest tests/test_backtester_horizon.py -v

# Full repository test suite (Windows PowerShell with repo .venv)
.venv\Scripts\python.exe -m pytest -v

# Standard-library unittest fallback
python -B -m unittest discover -s tests -v
```

Smoke test against a local Contract 1 `data/processed/prices.csv` (using a generated valid `weights.csv` in a temporary directory):

```bash
python backtester/main.py --prices data/processed/prices.csv --weights weights.csv --cash 1000000 --cost 0.001 --out equity.csv
```

## Current Verification Evidence (Local & Temporary Actions Run Only — Not Official Horizon Grading)

Verified on `backtester/horizon-cli` on Windows / Python `3.13.17`:

- **Full local pytest suite (`c93dd78`, implementation commit):** **`54 passed, 1 skipped, 20 subtests passed`** in `6.30s` (single skip is `test_real_boundary_bhavcopies_when_present` when untracked `data/raw/` boundary CSVs are absent).
- **Full local pytest suite (`e4c4500`, synchronized with `origin/main` + documentation update):** **`54 passed, 1 skipped, 20 subtests passed`** in `8.65s`.
- **Horizon backtester spec suite ([`../tests/test_backtester_horizon.py`](../tests/test_backtester_horizon.py)):** **`19/19 passed`** (`test_bt01`–`test_bt19`). Note: these are locally authored tests covering `R1`–`R12`, **not** the organizer's hidden server-side evaluator fixtures.
- **Local real-data smoke test:** Executed against `data/processed/prices.csv` (`61,334` price rows across `1,241` dates) with `50` deterministic rebalance weight rows (`5` dates × `10` tickers, `cash=1000000`, `cost=0.001`): exit code `0`, `1,241` output `date,equity` rows, final equity `3678056.6758438027`, runtime **`0.3747` seconds**.
- **GitHub Actions offline Docker verification ([run 52312902111](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52312902111/job/161787711302), `ubuntu-latest`):** Built root `Dockerfile` (`python:3.13-slim`) and ran `--network none` `pytest` + read-only mounted CLI fixture (`2026-01-01 -> 1049.0`, `2026-01-02 -> 1099.0`), exiting `0`.
- **Pending checks:** `main`-targeted GitHub Actions CI run on PR #13, independent validation by `@Vansu18`, and the 19 hidden Horizon portal test cases remain pending (`NOT TESTED`).

## Troubleshooting

- **Missing or invalid input errors (`exit 1`):** Missing CSV paths, missing required columns, invalid dates (`YYYY-MM-DD`), duplicate `(date, ticker)` keys, negative `--cash` / `--cost`, negative weights, or daily weight sums `> 1.0 + 1e-9` emit `ERROR: ...` to stderr and exit non-zero without writing `--out`.
- **Import or path errors:** Run commands from the repository root rather than inside `backtester/`.

## Verification

See [the validation plan](../VALIDATION.md) for Week 1 Guide 01 sign-offs (`W1-G01-01`, `W1-G01-02`), December 30 / Week 2 checks (`W2-01`–`W2-03`), and validator sign-off requirements.
