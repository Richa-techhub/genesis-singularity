# Data Pipeline (`data/`)

Downloads, cleans, maps renamed tickers, adjusts for corporate splits and bonuses, sanity-checks, and stores daily NSE Equity (`EQ`) OHLCV prices for `50` selected stocks (`2021-12-15` to `2026-12-15`) into SQLite and Contract 1 CSV (`date, ticker, open, high, low, close, volume`).

## 1. Purpose, Scope, and Limitations

- **Coverage:** `61,334` valid `EQ` rows across `50` NSE tickers and `1,241` trading dates (`2021-12-15` through `2026-12-15`).
- **Scope:** Adjusts backward (`date < ex_date`) only for the `23` verified in-window splits (`8`) and bonuses (`15`). Raw unadjusted OHLCV values are preserved alongside adjusted prices inside SQLite (`daily_prices`).
- **Explicit limitations:**
  - **Dividends are not adjusted (price-return series only):** NSE Bhavcopy prices are raw, and `process_bhavcopy.py` adjusts exclusively for splits and bonuses. `prices.sqlite` and Contract 1 `prices.csv` represent **price returns, not total returns**.
  - **Confirmed Week 1 policies (`@nishtha1111`, `2026-12-27`):** Four demergers, one rights issue (`NATCOPHARM`), and `268` non-`EQ` (e.g., `BE`-series) date gaps are provisionally left unadjusted (`factor = 1.0`) or excluded under strict `EQ`-only filtering and flagged in `data/logs/sanity_flags.csv` as confirmed Week 1 policy (see Section 10 for limitations and backtesting impact).
  - **June 2026 universe selection look-ahead & survivorship limitation:** Because constituents were sampled from the June 2026 NIFTY 500 snapshot (`ind_nifty500list.csv`) and June 2026 AMFI market-capitalization classifications (`AverageMarketCapitalization30Jun2026.xlsx`) and applied backward across `2021-12-15`–`2026-12-15`, the `50`-stock universe carries retrospective selection look-ahead and over-represents surviving companies over the five-year window.
  - **Builder verification vs. independent validation:** Pipeline outputs, `20/20` data unit and regression tests (`27/27` total repository tests including `7` governance tests), and the historical `2026-12-27` isolated clean-clone rebuild (**PASS** on the then-`11`-test suite using locally supplied raw NSE CSVs and external AMFI/NIFTY inputs without live HTTP downloading) are builder-verified (`@Richa-techhub`). Independent validation sign-off on the latest Gate 1–3 fixes by Member A (`@nishtha1111`) remains **Not run** (`Pending`).
  - **Gitignored large/external data:** Raw Bhavcopies (`data/raw/`), generated `data/processed/` outputs, logs (`data/logs/`), and external AMFI/NIFTY universe-selection inputs are excluded by [`.gitignore`](../.gitignore).

## 2. Ownership

| Role | Member | Scope |
| --- | --- | --- |
| Builder | Member B (`@Richa-techhub`) | Scripts, reference data, processing, and builder verification |
| Validator (`CODEOWNERS`) | Member A (`@nishtha1111`) | Independent verification, policy sign-off, and PR approval |

## 3. Prerequisites and Dependencies

Install and prepare inputs in this order from the repository root:

1. **Python runtime:** Python `3.10+` syntax minimum (`download_bhavcopy.py` uses PEP 604 `|` type unions without deferred annotations; Python `3.11+` recommended; verified locally on Python `3.13.17`, Windows `10.0.26300`).
2. **Virtual environment and Python packages:**
   - **Core pipeline & tests (`download_bhavcopy.py`, `process_bhavcopy.py`, `tests/test_data_pipeline.py`):** `pandas>=2.2` (verified `3.1.2`), `numpy>=2.0` (verified `2.5.5`), and `requests>=2.31` (verified `2.34.2`), alongside standard-library `sqlite3`, `unittest`, `zipfile`, and `csv`.
   - **Optional tooling:** `openpyxl>=3.1` (only needed to read `.xlsx` if intentionally re-running `select_universe.py`), and `pytest>=8.0` (used by [GitHub Actions CI](../.github/workflows/ci.yml)). `yfinance` and `pyarrow`/`fastparquet` are not required.
   - Install dependencies directly from [`../requirements.txt`](../requirements.txt) (merged into `main` via PR #3):

   ```bash
   python -m venv .venv
   # Activate .venv, then install dependencies:
   pip install -r requirements.txt
   ```

3. **Reference files already tracked in `data/reference/`:** `selected_universe.csv`, `original_selected_universe.csv`, `ticker_mappings.csv`, `corporate_actions.csv`, `nse_trading_holidays.csv`, and `special_trading_sessions.csv`. Normal price rebuilding (`download_bhavcopy.py` and `process_bhavcopy.py`) reads only these tracked reference files and does **not** require AMFI/NIFTY classification files.
4. **Raw daily NSE Bhavcopies (`data/raw/`):** Download sequentially with [`download_bhavcopy.py`](./scripts/download_bhavcopy.py) or supply existing raw NSE CSV/ZIP archives (`1,241` trading days for `2021-12-15`–`2026-12-15`).
5. **External universe-selection inputs (only if intentionally re-running `select_universe.py`):** Gitignored `data/reference/AverageMarketCapitalization30Jun2026.xlsx` and `data/reference/ind_nifty500list.csv` (see Section 7 for exact required columns and overwrite warning).

## 4. Repository Data Layout

- [`./scripts/`](./scripts):
  - [`select_universe.py`](./scripts/select_universe.py): Import-safe, deterministic stratified 50-stock universe sampler (`NSE Symbol` mergesort before `random_state=42`, default overwrite protection, `--output`, `--force`).
  - [`download_bhavcopy.py`](./scripts/download_bhavcopy.py): Sequential NSE archive downloader (`1.2` s default delay, retry/resume support, logs to `data/logs/download_log.csv`).
  - [`process_bhavcopy.py`](./scripts/process_bhavcopy.py): Schema normalizer, date-aware ticker mapper, split/bonus adjuster, Section 9 validator, SQLite store, and Contract 1 CSV exporter.
- [`./reference/`](./reference):
  - [`selected_universe.csv`](./reference/selected_universe.csv): Active `50`-ticker universe (`20` Large Cap, `15` Mid Cap, `15` Small Cap).
  - [`original_selected_universe.csv`](./reference/original_selected_universe.csv): Initial unedited `random_state=42` output before the five commit `d1b8e53` substitutions.
  - [`ticker_mappings.csv`](./reference/ticker_mappings.csv): `4` effective-date historical symbol-rename rules.
  - [`corporate_actions.csv`](./reference/corporate_actions.csv): `31` NSE Corporate Actions API records (`23` active in-window `adjust` + `2` future-scheduled `BOSCHLTD` `2026-12-23` `adjust` = `25` `adjust`, `5` `flag_unadjusted_provisional`, `1` pre-window `out_of_window`).
  - [`nse_trading_holidays.csv`](./reference/nse_trading_holidays.csv): `89` official Mon–Fri NSE CM trading-holiday entries (`2021`–`2026`).
  - [`special_trading_sessions.csv`](./reference/special_trading_sessions.csv): `7` official weekend live sessions (`2023-11-12` to `2026-11-08`).
- `data/raw/` *(gitignored)*: Unmodified daily NSE Bhavcopy CSVs (`cmDDMMMYYYYbhav.csv` pre-`2024-07-08` and UDiFF `BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv` from `2024-07-08` onward).
- `data/processed/` *(gitignored)*: Generated `prices.sqlite` (`15`-column `daily_prices` table) and `prices.csv` (`7`-column Contract 1 export).
- `data/logs/` *(gitignored)*: Download audit `download_log.csv` (`1,938` rows) and Section 9 check log `sanity_flags.csv` (`392` entries).

## 5. Exact Commands

Run all commands from the **repository root**:

1. **Run the automated unit & regression test suite (`20` data tests, `27` total repo tests, no network needed):**

   ```bash
   python -m unittest discover -s tests -v
   ```

   *(Or `python -m unittest tests.test_data_pipeline -v`, or `pytest -v` when `pytest` is installed.)*

   Expected test results (`20` tests in `tests/test_data_pipeline.py`; `27` total repository tests when `discover -s tests` also includes `7` tests in `tests/test_week0_governance.py`):
   - **Without `data/raw/` boundary CSVs (pre-data fresh clone):** `19` data tests pass, `1` skips (`26` pass, `1` skips across the full repo suite), `0` failed (`test_real_boundary_bhavcopies_when_present` calls `skipTest` when `cm08JUN2022bhav.csv`, `cm09JUN2022bhav.csv`, `cm28JUL2022bhav.csv`, and `cm29JUL2022bhav.csv` are absent).
   - **With `data/raw/` boundary CSVs present (post-data clone or working repo):** all `20/20` data tests pass (`27/27` across the full repo suite), `0` skipped, `0` failed (`test_real_boundary_bhavcopies_when_present` executes against the real raw NSE boundary CSVs).

2. **Download raw NSE Bhavcopies sequentially (writes unmodified files to `data/raw/`):**

   ```bash
   python data/scripts/download_bhavcopy.py --start-date 2021-12-15 --end-date 2026-12-15 --special-dates-file data/reference/special_trading_sessions.csv
   ```

   Supported flags and defaults: `--start-date` (default: `end_date - 5 years`), `--end-date` (default: yesterday `date.today() - 1 day`), `--special-dates` (space-separated `YYYY-MM-DD`, default `[]`), `--special-dates-file` (default `None`), `--delay 1.2`, `--max-attempts 3`, and `--timeout 30`. Always pass explicit `--start-date 2021-12-15 --end-date 2026-12-15` and tracked [`special_trading_sessions.csv`](./reference/special_trading_sessions.csv) to reproduce the pinned Week 1 window. Re-runs automatically skip existing valid local files and retry previously failed dates.

3. **Full dataset build (processes all `1,241` raw CSVs → SQLite + Contract 1 CSV + Section 9 log):**

   ```bash
   python data/scripts/process_bhavcopy.py
   ```

   Expected output:
   `Valid EQ rows: 61334 | Unique tickers: 50 | Dates: 1241`
   `Sanity log entries: 392 saved to .../data/logs/sanity_flags.csv`

4. **Incremental update (ingests only new dates missing from `prices.sqlite`, recomputing cumulative factors cleanly):**

   ```bash
   python data/scripts/process_bhavcopy.py --incremental
   ```

5. **Single-date update / refresh:**

   ```bash
   python data/scripts/process_bhavcopy.py --date 2026-12-15
   ```

   If no raw Bhavcopy data exists for the requested date (e.g., an exchange holiday), the command exits with code `1`, prints an `ERROR:` message to `stderr`, and leaves `prices.sqlite`, `prices.csv`, and `sanity_flags.csv` untouched.

6. **Export-only mode (regenerates Contract 1 `data/processed/prices.csv` from `data/processed/prices.sqlite`):**

   ```bash
   python data/scripts/process_bhavcopy.py --export-only
   ```

   *(By default `select_universe.py` refuses to overwrite an existing output file and exits non-zero unless `--force` is passed. Do **not** pass `--force` against `data/reference/selected_universe.csv` unless intentionally regenerating it, as that overwrites the five commit `d1b8e53` ticker substitutions; use `--output <path>` to write test runs elsewhere.)*

### Clean-Clone Rebuild Procedure & Verification *(Status: **PASS** — builder isolated rebuild verified `2026-12-27`; live NSE HTTP download not tested; `@nishtha1111` review pending)*

- **Verified Isolated Clean-Clone Rebuild Record (`2026-12-27`, Python `3.13.17`):**
  1. **Isolated clean copy:** `23` files (`22` tracked repository files, including the uncommitted `process_bhavcopy.py` runtime path-resolution fix, plus `data/README.md`) copied into an empty temporary directory outside Git.
  2. **Pre-data test suite (`python -B -m unittest tests.test_data_pipeline -v`):** Exit `0` — **`10` passed, `1` skipped** (`test_real_boundary_bhavcopies_when_present`), `0` failed (`1.066` s).
  3. **Separately supplied external inputs (outside Git):** `1,241` raw NSE Bhavcopy CSVs (`477,134,125` bytes) plus gitignored AMFI (`AverageMarketCapitalization30Jun2026.xlsx`) and NIFTY 500 (`ind_nifty500list.csv`) inputs. **Scope limit:** raw NSE CSVs were supplied locally; live HTTP downloading via `download_bhavcopy.py` from `nsearchives.nseindia.com` was **not** part of this verification.
  4. **Full pipeline command (`python -B data/scripts/process_bhavcopy.py`):** Exit `0` — rebuilt `61,334` `EQ` rows, `50` tickers, `1,241` trading dates (`2021-12-15` to `2026-12-15`), and `392` sanity flags.
  5. **Post-data test suite (`python -B -m unittest tests.test_data_pipeline -v`):** Exit `0` — **`11` passed, `0` skipped**, `0` failed (`1.181` s).
  6. **`prices.csv` parity:** Exact byte-for-byte SHA-256 match (`87b12c2ffa42279e1d1f546db20e57691d727129fbe1663f668ea6cdda6dbd26`, `3,430,844` bytes) and `df.equals == True` against existing verified output.
  7. **`sanity_flags.csv` parity:** Exact byte-for-byte SHA-256 match (`a97f272c64a66438d9dd7ed75ac7777e65cfdbc10cf3950268bb7f237b443aae`, `59,062` bytes) and `df.equals == True` against existing verified output.
  8. **SQLite `daily_prices` parity:** Exact DataFrame equality (`df.equals == True`), shape `(61334, 15)`. Both `.sqlite` files are `10,862,592` bytes, while the `.sqlite` binary file SHA-256 differs (`31605b925151b34fc389f1c56af2f75f1950600b1fd1916da4bc5a0bb2e2a52b` rebuilt vs. `b944fcf3cd6bc8bb6c87fa5d8b4ae3e300b8aa334e01eaf7c979bfc6b32a0e9e` existing) because SQLite embeds database-level container/header layout bytes on fresh creation.

To reproduce on a clean clone:

1. Clone the repository, switch to the target branch, and work from the repository root (`genesis-singularity/`). Confirm tracked files in `data/reference/` (`selected_universe.csv`, `ticker_mappings.csv`, `corporate_actions.csv`, `nse_trading_holidays.csv`, `special_trading_sessions.csv`) exist.
2. Create a clean virtual environment and install dependencies from [`../requirements.txt`](../requirements.txt) (`pip install -r requirements.txt`).
3. Run offline tests before supplying raw data: `python -m unittest tests.test_data_pipeline -v` (`19` pass, `1` skips while raw boundary CSVs are absent; `26` pass, `1` skips via `discover -s tests`).
4. Do **not** run `select_universe.py`; normal rebuilding uses tracked `selected_universe.csv` directly without needing AMFI/NIFTY external files.
5. Supply `data/raw/` either by copying verified raw NSE Bhavcopy CSVs or by downloading live via `nsearchives.nseindia.com`:
   `python data/scripts/download_bhavcopy.py --start-date 2021-12-15 --end-date 2026-12-15 --special-dates-file data/reference/special_trading_sessions.csv`
6. Process raw CSVs into SQLite, Contract 1 CSV, and Section 9 log:
   `python data/scripts/process_bhavcopy.py`
7. Re-run `python -m unittest tests.test_data_pipeline -v` once boundary CSVs exist in `data/raw/` (`20/20` pass, `0` skipped; `27/27` via `discover -s tests`) and verify `Valid EQ rows: 61334 | Unique tickers: 50 | Dates: 1241` and `392` sanity flags.

## 6. Expected Output and Contract 1 Schema

- **Contract 1 CSV (`data/processed/prices.csv`):** `61,334` rows across `50` tickers and `1,241` trading dates (`2021-12-15` to `2026-12-15`), UTF-8 without index column, sorted ascending by `(date, ticker)`. Adjusted prices are rounded to `4` decimal places in `apply_corporate_action_adjustments()` (`(raw_price / adj_factor).round(4)`) and exported by `export_contract1_csv()` using `pandas.DataFrame.to_csv(index=False)` (omitting trailing zeros, so CSV values carry **up to `4` decimal places**):

| Column | Type | Format / Precision | Unit / Semantics |
| --- | --- | --- | --- |
| `date` | `string` | `YYYY-MM-DD` (ISO-8601) | NSE CM trading session date |
| `ticker` | `string` | Uppercase NSE symbol | Canonical symbol after date-aware rename mapping |
| `open` | `float64` | Decimal, up to `4` d.p. (`round(4)`) | Split/bonus-adjusted opening price (`₹` INR per share) |
| `high` | `float64` | Decimal, up to `4` d.p. (`round(4)`) | Split/bonus-adjusted session high price (`₹` INR per share) |
| `low` | `float64` | Decimal, up to `4` d.p. (`round(4)`) | Split/bonus-adjusted session low price (`₹` INR per share) |
| `close` | `float64` | Decimal, up to `4` d.p. (`round(4)`) | Split/bonus-adjusted closing price (`₹` INR per share) |
| `volume` | `int64` | Non-negative integer digits (`round()`) | Split/bonus-adjusted traded share volume (number of shares) |

- **SQLite Store (`data/processed/prices.sqlite`, table `daily_prices`, primary key `(date, ticker)`):**
  - Stores `SQLITE_COLUMNS` (`15` columns): `date`, `ticker`, `raw_ticker`, `isin`, `raw_open`, `raw_high`, `raw_low`, `raw_close`, `raw_volume`, `adj_factor`, `open`, `high`, `low`, `close`, `volume`.
  - Normalized to deterministic column order and dtypes (`string`, `float64`, `int64`) across full, `--incremental`, and `--date` modes (`df.equals()` verified).
  - SQLite is used instead of Parquet so no optional Parquet engine (`pyarrow`/`fastparquet`) is needed while raw and adjusted OHLCV remain queryable side by side.

## 7. Universe Selection and Five Ticker Substitutions

[`select_universe.py`](./scripts/select_universe.py) merges AMFI average market-capitalization data (`AverageMarketCapitalization30Jun2026.xlsx`) with NIFTY 500 constituents (`ind_nifty500list.csv`), deterministically sorts each category by `NSE Symbol` (`kind="mergesort"`), and samples with `random_state=42` across three tiers:

- `20` Large Cap + `15` Mid Cap + `15` Small Cap = **`50` stocks**.

To guard the curated `selected_universe.csv` reference table, `select_universe()` refuses to overwrite an existing output file by default (`force=False`, exiting non-zero in CLI mode). Use `--output <path>` to write elsewhere or `--force` / `force=True` (with optional `--amfi` / `--nifty` paths) when intentionally replacing an existing file:

```bash
python data/scripts/select_universe.py --output data/logs/test_universe.csv
python data/scripts/select_universe.py --output data/logs/test_universe.csv --force
```

In commit `d1b8e53`, five sampled tickers from [`original_selected_universe.csv`](./reference/original_selected_universe.csv) were substituted in [`selected_universe.csv`](./reference/selected_universe.csv). Scanning all `1,241` raw Bhavcopy CSVs (`2021-12-15` to `2026-12-15`) establishes the following exact factual `EQ` coverage:

| Original Ticker | Original EQ Coverage (`first` to `last`) | Replacement Ticker | Category | Replacement EQ Coverage (`first` to `last`) |
| --- | --- | --- | --- | --- |
| `TMCV` | `261` sessions (`2025-11-26` to `2026-12-15`, plus `14` non-`EQ`) | `HDFCBANK` | Large Cap | `1,241` sessions (`2021-12-15` to `2026-12-15`) |
| `PREMIERENE` | `567` sessions (`2024-09-03` to `2026-12-15`, plus `2` non-`EQ`) | `BOSCHLTD` | Mid Cap | `1,241` sessions (`2021-12-15` to `2026-12-15`) |
| `AEGISVOPAK` | `383` sessions (`2025-06-02` to `2026-12-15`, plus `2` non-`EQ`) | `NAVINFLUOR` | Small Cap | `1,241` sessions (`2021-12-15` to `2026-12-15`) |
| `JAINREC` | `298` sessions (`2025-10-01` to `2026-12-15`) | `TATAINVEST` | Small Cap | `1,179` `EQ` + `62` `BE` (`2021-12-15` to `2026-12-15`) |
| `VISL` | `117` sessions (`2026-06-30` to `2026-12-15`, plus `10` non-`EQ`) | `CENTRALBK` | Small Cap | `1,241` sessions (`2021-12-15` to `2026-12-15`) |

- **External inputs if intentionally re-running universe selection:** Normal price rebuilding reads tracked [`selected_universe.csv`](./reference/selected_universe.csv) directly and does not require these two files. Re-running `select_universe.py` requires placing two gitignored external inputs inside `data/reference/`:
  1. `AverageMarketCapitalization30Jun2026.xlsx`: AMFI India half-yearly average market-capitalization workbook (parsed with `header=1`; required columns: `Company name`, `NSE Symbol`, `Average of All Exchanges (Rs. Cr.)`, `Categorization as per SEBI Circular dated Oct 6, 2017`).
  2. `ind_nifty500list.csv`: NIFTY 500 constituents CSV from the NSE / Nifty Indices NIFTY 500 index page (required column: `Symbol`).
  - *Retrieval limitation:* Exact original download URLs and retrieval dates for those two local snapshots were not recorded in repository metadata; downloading a live NIFTY 500 CSV from NSE today reflects current constituents rather than the mid-2026 snapshot.
- **Substitution evidence vs. unrecoverable criteria (commit `d1b8e53`, `2026-12-16`):** Raw NSE Bhavcopies establish that every replaced symbol (`TMCV`, `PREMIERENE`, `AEGISVOPAK`, `JAINREC`, `VISL`) began NSE `EQ` trading late (`2024-09-03` to `2026-06-30`, covering `117`–`567` sessions), whereas every replacement (`HDFCBANK`, `BOSCHLTD`, `NAVINFLUOR`, `TATAINVEST`, `CENTRALBK`) covers all `1,241` sessions (`2021-12-15`–`2026-12-15`) and preserves the `20` Large / `15` Mid / `15` Small tier counts. However, **neither commit `d1b8e53` nor `select_universe.py` records why those five specific replacement symbols were selected over other eligible stocks**; that original selection criterion is unrecoverable from current repository history.

## 8. Date-Aware Ticker Mapping Methodology

[`ticker_mappings.csv`](./reference/ticker_mappings.csv) records `4` historical NSE symbol changes enforced strictly for `date < effective_date` in `apply_date_aware_ticker_mapping()`, while preserving the original Bhavcopy symbol in `raw_ticker` and guarding against post-effective-date reuse of old symbols:

| Old Ticker | New Ticker | Effective Date | Mapped Historical `EQ` Rows (`date < effective_date`) |
| --- | --- | --- | --- |
| `MOTHERSUMI` | `MOTHERSON` | `2022-06-09` | `120` rows (`2021-12-15` to `2022-06-08`) |
| `NBVENTURES` | `NAVA` | `2022-07-29` | `156` rows (`2021-12-15` to `2022-07-28`) |
| `MCDOWELL-N` | `UNITDSPR` | `2024-06-07` | `615` rows (`2021-12-15` to `2024-06-06`) |
| `SWANENERGY` | `SWANCORP` | `2025-09-04` | `924` rows (`2021-12-15` to `2025-09-03`) |

Adding `MOTHERSUMI → MOTHERSON` and `NBVENTURES → NAVA` restored `276` historical `EQ` rows (`1,815` total mapped rows across the `4` renames), bringing total processed rows from `61,058` to `61,334`.

`load_ticker_mappings()` validates [`ticker_mappings.csv`](./reference/ticker_mappings.csv) on load and enforces the **Week 1 single-hop rename policy**:
- Rejects missing/NaN values (`pd.isna()` checked before string conversion) and empty/whitespace-only strings in all four required fields (`old_ticker`, `new_ticker`, `effective_date`, `mapping_type`).
- Validates strict `YYYY-MM-DD` `effective_date` format via `_validate_iso_date()`.
- Rejects self-mappings (`old_ticker == new_ticker`), duplicate `old_ticker` rules, and any chained mapping where an `old_ticker` also appears as a `new_ticker` (multi-hop rename resolution is intentionally disallowed in Week 1).
- Preserves deterministic rule sorting by `(effective_date, old_ticker)`.

## 9. Split and Bonus Adjustment Methodology (`NESTLEIND` Worked Example)

[`corporate_actions.csv`](./reference/corporate_actions.csv) stores `31` NSE Corporate Actions API records (`verified_date = 2026-12-23`):
- **`23` active in-window `adjust` events** (`ex_date` within `2021-12-15`–`2026-12-15`) across `18` tickers: `8` face-value splits (`old_fv / new_fv`) + `15` bonus issues (`(bonus_a + bonus_b) / bonus_b`).
- **`2` scheduled future `adjust` events (`BOSCHLTD`, `ex_date = 2026-12-23`):** `3:1` bonus (`factor = 4.0`) and `₹10 → ₹2` split (`factor = 5.0`), tagged `policy_treatment = "adjust"`.
  - **Automatic incremental activation:** `apply_corporate_action_adjustments()` skips any `adjust` row while `ev.ex_date > max_date`, keeping the Week 1 window (`max_date = 2026-12-15`) untouched (`adj_factor = 1.0`). When future `--incremental` or `--date` runs ingest `2026-12-23` or later (`max_date >= 2026-12-23`), both `BOSCHLTD` events activate automatically (`20.0x` combined factor on all rows with `date < 2026-12-23`), without requiring manual edits to `corporate_actions.csv`.
- **`5` `flag_unadjusted_provisional` events:** `4` demergers + `1` rights issue (`NATCOPHARM`).
- **`1` pre-window `out_of_window` event:** `DIXON` (`2021-03-18` `10→2` split, prior to `2021-12-15`), skipped unconditionally.

For every event matching `policy_treatment == "adjust"`, if `date < ex_date`, its factor multiplies into cumulative `adj_factor`. Adjusted OHLC equals `round(raw_price / adj_factor, 4)` and adjusted volume equals `round(raw_volume * adj_factor)`. All `23` cumulative factors match independent computation with `0.0` maximum discrepancy.

**Worked double-event example — `NESTLEIND`:**
1. **`2024-01-05` Split (`₹10 → ₹1`):** `factor = 10 / 1 = 10.0`.
2. **`2025-08-08` Bonus (`1:1`):** `factor = (1 + 1) / 1 = 2.0`.

| Date | Raw Close (`₹`) | Cumulative Factor | Adjusted Close (`₹`) | Raw Volume | Adjusted Volume | Ex-Date Close Return |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `2024-01-04` | `27,116.40` | `20.0` | `1,355.82` | `132,390` | `2,647,800` | *(pre-split baseline)* |
| `2024-01-05` | `2,666.40` | `2.0` | `1,333.20` | `2,577,064` | `5,154,128` | `-1.67%` *(vs `-90.17%` raw)* |
| `2025-08-07` | `2,234.60` | `2.0` | `1,117.30` | `507,115` | `1,014,230` | *(pre-bonus baseline)* |
| `2025-08-08` | `1,096.50` | `1.0` | `1,096.50` | `1,242,852` | `1,242,852` | `-1.86%` *(vs `-50.93%` raw)* |

## 10. Dividend Exclusion and Confirmed Week 1 Policies

- **Dividends (excluded — price-return series only, confirmed `@nishtha1111`, `2026-12-27`):** Cash dividends (ordinary and special) are **not** adjusted in `adj_factor`, `prices.sqlite`, or Contract 1 `prices.csv`. Raw NSE Bhavcopies report unadjusted prices and `process_bhavcopy.py` adjusts solely for splits and bonuses, so this dataset represents **price returns rather than total returns** (ex-dividend drops remain unadjusted). Any second-source comparison must use split/bonus-adjusted OHLC (`auto_adjust=False` / Yahoo `indicators.quote[0]`), never dividend-adjusted `Adj Close`.
- **Confirmed Week 1 policies for unadjusted corporate actions (`adj_factor = 1.0`) and `EQ`-only filtering (`@nishtha1111`, `2026-12-27`):**
  - **Four demergers (`provisional_unadjusted_demerger`):** `MOTHERSON` (`2022-01-14`), `SCI` (`2023-03-31`), `RELIANCE` (`2023-07-20`), `VEDL` (`2026-04-30`). Confirmed as provisionally unadjusted (`adj_factor = 1.0`) for Week 1 because the Week 1 specification covers split and bonus adjustments (`Git and Data Guide`), and no sourced spin-off valuation/allocation ratios are applied to parent equity series.
  - **One rights issue (`provisional_unadjusted_rights`):** `NATCOPHARM` (`2026-10-01`, `Rights 2:21 @ Premium Rs 748/-`). Confirmed as provisionally unadjusted (`adj_factor = 1.0`) for Week 1 because a rights issue requires an additional shareholder cash subscription rather than a free split/bonus share distribution, and no theoretical ex-rights factor is applied.
  - **Backtesting & return-series effect of provisional `factor = 1.0`:** Keeping demergers and rights at `adj_factor = 1.0` leaves ex-date price drops directly inside the adjusted price and return series (causing `move_beyond_20pct` flags on `MOTHERSON 2022-01-14`, `SCI 2023-04-19`, and `VEDL 2026-04-30`, and the `~1.083424x` `RELIANCE` divergence vs. Yahoo Finance). Downstream consumers (`backtester/` and `research/`) should account for these residual ex-date negative returns, which can inflate measured volatility and max drawdown and bias price-based momentum and short-term reversal signals unless handled explicitly in downstream strategy logic.
  - **Strict `EQ`-only trading-series filtering (`missing_eq_non_eq_series_provisional`):** `268` `(date, ticker)` rows present in raw Bhavcopies under non-`EQ` series (such as `BE`, including `62` `TATAINVEST` sessions) are excluded under `series_filter="EQ"` with zero forward-fill and retained as diagnostic flags, as confirmed for Week 1 (`@nishtha1111`, `2026-12-27`).

## 11. Section 9 Sanity Checks and NSE Holiday Handling

[`nse_trading_holidays.csv`](./reference/nse_trading_holidays.csv) stores `89` official Mon–Fri NSE CM trading holidays across `2021`–`2026`, sourced directly from NSE Capital Market circulars (`CMTR46623`, `CMTR50050`, `CMTR50560`, `CMTR54023`, `CMTR54757`, `CMTR57285` revising Bakri Id from `2023-06-28` to `2023-06-29`, `CMTR59722`, `CMTR60338`, `CMTR61518`, `CMTR64628`, `CMTR64960`, `CMTR65587`, `CMTR70319`, `CMTR71775`, `CMTR72260`) and NSE's `/api/holiday-master?type=trading` (`CM` segment, retrieved `2026-12-23`). [`special_trading_sessions.csv`](./reference/special_trading_sessions.csv) stores `7` special weekend sessions.

`run_section9_sanity_checks()` enforces price positivity, `low <= open,close <= high`, and `(date, ticker)` uniqueness, and logged **`392` structured flags** in `data/logs/sanity_flags.csv`:

- `missing_eq_non_eq_series_provisional`: `268`
- `official_nse_trading_holiday`: `71` (weekday market closures within `2021-12-15`–`2026-12-15`; `0` unexpected trading days on closed holidays)
- `corporate_action_bonus`: `15`
- `corporate_action_split`: `8`
- `isin_change_observed`: `7`
- `not_a_weekday`: `7` (all `7` verified weekend special sessions kept)
- `move_beyond_20pct`: `5` (`MOTHERSON 2022-01-14`, `SCI 2023-04-19`, `SAIL 2024-06-04`, `ADANIGREEN 2024-11-29`, `VEDL 2026-04-30`)
- `provisional_unadjusted_demerger`: `4`
- `official_holiday_muhurat_session`: `3` (weekday Diwali Laxmi Pujan evening sessions: `2022-10-24`, `2024-11-01`, `2025-10-21`)
- `listed_or_active_after_start`: `2` (`LICI`, `MANKIND`)
- `provisional_unadjusted_rights`: `1`
- `row_count_coverage_summary`: `1`
- **Full-market missing weekdays (`missing_full_market_bhavcopy_date` / `unverified_calendar_missing_weekday`):** **`0`**.

## 12. Second-Source Comparison Methodology, Results, and Limitations

- **Method:** Sampled `20` distinct `(date, ticker)` rows across `18` tickers (`2022-05-02` to `2026-11-18`) using fixed seed `random_state=20261223` (`5` rows within `±10` days of split/bonus ex-dates + `15` rows across remaining history). Because `yfinance` is not installed in the system environment, queried Yahoo Finance's v8 Chart endpoint directly via `requests` and compared `indicators.quote[0]` (split/bonus-adjusted OHLCV, equivalent to `auto_adjust=False`; dividend-adjusted `adjclose` excluded).
- **Result (`20` comparable, `0` unavailable):** **`18/20` exact/float32 matches** (`max_abs_price_diff = ₹0.0001`, volume diff `0` shares) and **`2` explained mismatches** (confirmed against raw NSE Bhavcopies):
  1. **`RELIANCE` (`2023-05-16`):** Yahoo adjusts pre-`2023-07-20` bars by `~1.083424x` for the Jio Financial Services demerger, whereas the pipeline provisionally keeps demergers unadjusted (`factor=2.0` from `2024-10-28` bonus only).
  2. **`MOTILALOFS` (`2023-06-13`):** Yahoo upstream backfill defect — Yahoo lists `2024-06-10 4:1` in `events.splits` and divides `2024-06-07` (`₹2,426.70 → ₹606.6750`), yet returns unadjusted raw NSE values on `2023-06-13` (`663.35/683.80/663.35/666.45, V=115,880`); the pipeline's `4x`-adjusted values (`165.8375, V=463,520`) are correct.
- **Limitation:** Independent second-source verification and hand calculation by Member A (`@nishtha1111`) remain pending.

## 13. Troubleshooting

- **`No CSV files found in data/raw` on a fresh clone:** `data/raw/`, `data/processed/`, and `data/logs/` are gitignored. Run `download_bhavcopy.py` first to populate `data/raw/` before running `process_bhavcopy.py`, or run `python -m unittest discover -s tests -v` for offline synthetic verification.
- **Missing `AverageMarketCapitalization30Jun2026.xlsx` or `ind_nifty500list.csv`:** Needed only by `select_universe.py`; normal processing reads tracked `selected_universe.csv` directly and does not require these two files.
- **Missing-date error (`ERROR: No raw Bhavcopy data found for target date ...`, exit code `1`):** Expected behaviour when `--date YYYY-MM-DD` matches no raw CSV (e.g., an NSE holiday); existing `prices.sqlite`, `prices.csv`, and `sanity_flags.csv` are never altered.
- **Invalid `--date` or missing SQLite on `--export-only` (`ERROR: ...`, exit code `1`):** Passing a malformed `--date` (strict `YYYY-MM-DD` required) or running `--export-only` before `data/processed/prices.sqlite` exists prints a concise `ERROR:` message to `stderr`, exits with code `1`, and leaves existing SQLite, CSV, and sanity-log files untouched.
- **Transient NSE HTTP/network failures in `download_log.csv`:** Re-run `download_bhavcopy.py` for the same range; existing valid files in `data/raw/` are skipped automatically while failed dates are retried.

## 14. Verification and Support

- **Validation plan & records:** See [the validation record](../VALIDATION.md) for Week 1 criteria (`W1-01`–`W1-04`), test records, confirmed Week 1 policies (`@nishtha1111`, `2026-12-27`), and independent validator sign-off.
- **Reporting issues:** Report data bugs, missing trading dates, or corporate-action discrepancies by opening one GitHub Issue per problem and referencing `Fixes #<issue-number>` in the corresponding pull request (logging resolved fixes in `VALIDATION.md`). Include:
  1. Exact CLI command run and working directory.
  2. Current Git branch and commit SHA (`git rev-parse HEAD`).
  3. OS, Python version (`python --version`), and `pandas` version.
  4. Full terminal traceback/output and relevant excerpt lines from `data/logs/sanity_flags.csv` or `data/logs/download_log.csv` (without credentials or raw `data/raw/` archives).
