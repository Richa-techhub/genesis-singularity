# Data Pipeline (`data/`)

Scrapes, cleans, split/bonus-adjusts, sanity-checks, and stores daily NSE OHLCV prices for at least 50 stocks in the Contract 1 schema (`date, ticker, open, high, low, close, volume`).

> **Week 0 Status:** Governance scaffold only. Week 1 data-pipeline scripts and reference datasets are developed on feature branches and are not yet merged into `main`.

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

Until the Week 1 pipeline PR is validated and merged into `main`, run the repository baseline checks from the **repository root**:

```bash
python -m unittest discover -s tests -v
```

Expected output: all baseline checks pass with exit code `0`.

## Troubleshooting

- **Missing raw/reference files on a fresh clone:** Raw NSE downloads and large external reference files are excluded by [`../.gitignore`](../.gitignore). Pipeline scripts must rebuild them reproducibly once merged.

## Verification

See [the validation plan](../VALIDATION.md) for data-pipeline checks (`W1-*`), sanity-check requirements, and validator sign-off rules.
