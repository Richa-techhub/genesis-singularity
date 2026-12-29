# Research and Strategy (`research/`)

Horizon-compatible, deterministic, offline, strictly causal quantitative strategy CLI producing decision-date target portfolio weights (`date,ticker,weight`).

## Strategy CLI Contract

```bash
python research/main.py --data {prices} --out {weights}
```

- **Exact CLI flags:** `--data` (required input prices CSV) and `--out` (required output weights CSV); no extra flags accepted (`allow_abbrev=False`).
- **Inputs:** Reads exclusively from `--data` (accepts full 7-column Contract 1 `date,ticker,open,high,low,close,volume` CSVs or slim `date,ticker,close` CSVs; UTF-8 BOM-safe; missing tokens `""`, `na`, `n/a`, `nan`, `none`, `null` treated as missing bars without forward-fill).
- **Outputs:** Atomically writes UTF-8 LF CSV to `--out` with exact header `date,ticker,weight`, sorted ascending by `(date, ticker)`:
  - `date`: ISO `YYYY-MM-DD` **decision date `t`** (never shifted to execution date `t + 1`).
  - `ticker`: Exact ticker present in `--data` with an observed close on date `t`.
  - `weight`: Finite decimal floored to `1e-10` precision, strictly satisfying `0 <= weight <= 0.20` and per-date `sum(weight) <= 1.0`.
  - At every rebalance date, emitted rows represent the complete target portfolio (any previously held ticker omitted from that date receives target weight `0.0`). On all-cash rebalance dates, explicit `0.0` rows are emitted for eligible tickers so downstream backtesters execute liquidation.

## Baseline Strategy Assumptions

> **Note:** The Submission Guide specifies the CLI contract, decision-date timing, and causality/portfolio constraints — **not** specific alpha formulas. The signals and parameters below are a simple, deterministic, causal baseline aligned with the planned `research/` architecture:

| Component | Baseline Choice | File |
|---|---|---|
| Alpha 1 | 20-trading-day trailing momentum: `close[t] / close[t - 20] - 1` | [`loader.py`](./loader.py), [`alphas.py`](./alphas.py) |
| Alpha 2 | 5-trading-day trailing reversal: `-(close[t] / close[t - 5] - 1)` | [`alphas.py`](./alphas.py) |
| Normalization | Per-date cross-sectional z-score (`ddof=0`; `std == 0` → `0.0`; `<2` finite → `NaN`) | [`alphas.py`](./alphas.py) |
| Combination | Equal weight (`0.5 * mom_z + 0.5 * rev_z`; requires both signals finite on `t`) | [`alphas.py`](./alphas.py) |
| Portfolio rules | Long-only (`score > 0`), iterative water-filling cap at `0.20`, residual in cash when `<5` active stocks | [`portfolio.py`](./portfolio.py) |
| Volatility target | Trailing 20-day realized vol (min 10 complete obs, target `0.15` annualized, `scale = min(1.0, target / vol)`) | [`portfolio.py`](./portfolio.py) |
| Rebalance cadence | Every 5 trading days starting after the 20-day warm-up (`day_idx >= 20`, `(day_idx - 20) % 5 == 0`) | [`portfolio.py`](./portfolio.py) |

## Ownership

| Role | Member |
|---|---|
| Builder | Member 1 (`@nishtha1111`) |
| Validator (`CODEOWNERS`) | Member C (`@Vansu18`) |

## Prerequisites

- Python `3.11+` (CI/Docker targets Python `3.13`) and packages in [`../requirements.txt`](../requirements.txt) (`numpy>=2.0`, `pandas>=2.2`, `pytest>=8.0`). No internet access or `yfinance` required.

## First Run and Tests

From the **repository root**:

```bash
# Run Strategy CLI tests + Week 0 governance tests (offline)
python -m unittest tests.test_research_strategy tests.test_week0_governance -v

# Run full repository suite
python -m unittest discover -s tests -v

# Run against Contract 1 prices CSV (when generated locally)
python research/main.py --data data/processed/prices.csv --out data/logs/weights_smoke.csv
```

## Known Caveats

- Datasets shorter than `21` trading days emit a valid header-only `date,ticker,weight` CSV (warm-up incomplete; no positions).
- Portfolio volatility targeting uses complete-case rows across active holdings (`dropna(how="any")`) over the trailing 20-day return window and returns scale `1.0` (no scaling) when fewer than `10` valid observations remain.
- Residual unadjusted demerger/rights price jumps (`MOTHERSON`, `SCI`, `RELIANCE`, `VEDL`, `NATCOPHARM`) and unadjusted dividends present in `data/processed/prices.csv` pass directly into trailing price signals.
- Backward-adjusted historical price levels shift on future splits, though return ratios remain invariant.
- Earlier `member-a/research` commits (`3133f94`, `0c76e04`) used `yfinance` to fetch `RELIANCE.NS` and were **not** reused verbatim; Contract 1 validation logic was rewritten cleanly offline in [`loader.py`](./loader.py).

## Troubleshooting

- **Missing input / invalid CSV errors (`ERROR: ...`, exit code `1`):** Verify `--data` exists, uses ISO `YYYY-MM-DD` dates, contains unique `(date, ticker)` rows, positive finite prices, and valid OHLC ordering. Failed runs never create or overwrite `--out`.
- **Unexpected extra CLI flags (exit code `2`):** `research/main.py` accepts strictly `--data` and `--out` with `allow_abbrev=False`.

## Verification

See [the validation plan](../VALIDATION.md) for research validation checks (`W3-*` / `W4-*`) and validator sign-off requirements.
