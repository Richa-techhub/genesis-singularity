# Data Pipeline (`data/`)

Scrapes, cleans, split/bonus-adjusts, sanity-checks, and stores daily NSE OHLCV prices for at least 50 stocks in the Contract 1 schema (`date, ticker, open, high, low, close, volume`).

> **Current Status:** Initial Week 1 scripts (`data/scripts/select_universe.py`, `data/scripts/download_bhavcopy.py`, `data/scripts/process_bhavcopy.py`) and reference metadata (`data/reference/selected_universe.csv`, `data/reference/original_selected_universe.csv`, `data/reference/ticker_mappings.csv`, `data/reference/special_trading_sessions.csv`) were merged onto `main` via PR #1, **but remain unvalidated**. Remaining Week 1 work still pending: split/bonus corporate-action adjustments (with one event worked by hand), date-aware ticker mapping and ISIN tracking, NSE holiday-calendar and missing-trading-day checks, full Section 9 sanity-check flag logging and second-source agreement checks, clean Parquet/SQLite storage with daily incremental updates, and Member A (`@nishtha1111`) validation sign-off in [`../VALIDATION.md`](../VALIDATION.md).

## Ownership

| Role | Member |
|---|---|
| Builder | Member B (`@Richa-techhub`) |
| Validator (`CODEOWNERS`) | Member A (`@nishtha1111`) |

## Planned Layout and Data Rules

- `data/raw/`: Untouched daily NSE downloads (gitignored; never committed).
- `data/processed/`: Cleaned and adjusted outputs such as `prices.csv` (gitignored).
- `data/logs/`: Download and sanity-check logs (gitignored).
- `data/reference/`: Small non-raw reference metadata (such as universe definitions and ticker rename mappings).
- **Exclusions:** Raw files must remain unmodified; do not forward-fill missing trading days or edit output CSVs by hand. Note explicitly whether dividends are adjusted (the track specification requires splits and bonuses).

## Prerequisites

- Python 3.11+ and packages in [`../requirements.txt`](../requirements.txt) (`pandas`, `numpy`, `openpyxl`, `requests`, `pytest`).

## First Run

While remaining Week 1 pipeline work and Member A validation are pending, run the repository Week 0 baseline checks from the **repository root**:

```bash
python -m unittest discover -s tests -v
```

Expected output: all baseline checks pass with exit code `0`.

## Troubleshooting

- **Missing raw/reference files on a fresh clone:** Raw NSE downloads (`data/raw/`), processed outputs (`data/processed/`), download logs (`data/logs/`), and external universe source files (`data/reference/AverageMarketCapitalization30Jun2026.xlsx`, `data/reference/ind_nifty500list.csv`) are excluded by [`../.gitignore`](../.gitignore). Clean-clone rebuild documentation and validation remain part of pending Week 1 sign-off.

## Verification

See [the validation plan](../VALIDATION.md) for data-pipeline checks (`W1-*`), sanity-check requirements, and validator sign-off rules.
