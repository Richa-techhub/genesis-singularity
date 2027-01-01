# Validation Plan and Record – Genesis 2.0 Singularity

## Scope and Acceptance

This file tracks reproducible validation across Week 0 repository governance and Week 1–4 system components. A component only merges to `main` after its assigned **Validator** runs the reproduction commands independently and records observed results below.

### Acceptance Rules

- **Week 0 (`W0-*`):** Every baseline governance, documentation, Markdown relative-link, and CI test must pass with exit code `0`, and every team member must merge a real change via pull request.
- **Week 1–4 (`W1-*` to `W4-*`):** Expected results must be derived independently (hand calculation, reference dataset, or explicit assertion) before running code. Never copy script output into Expected. Keep `Not run` until evidence exists.

### Component Ownership and Validators

| Component | Folder | Builder | Validator (`CODEOWNERS`) |
|---|---|---|---|
| Data Pipeline | `data/` | Member B (`@Richa-techhub`) | Member A (`@nishtha1111`) |
| Backtesting Engine | `backtester/` | Member B (`@Richa-techhub`) | Member C (`@Vansu18`) |
| Exchange & Matching Engine | `exchange/` | Member C (`@Vansu18`) | Member A (`@nishtha1111`) |
| Market-Making Bots | `bots/` | Member C (`@Vansu18`) | Member B (`@Richa-techhub`) |
| Research & Strategy | `research/` | Member A (`@nishtha1111`) | Member C (`@Vansu18`) |

## Run Record

### Week 0 Baseline Governance Run

- **Builder run:** Local builder run on `2026-12-21` by `@Richa-techhub`; commit `868c0e4a260e948a294e76dbb36454003fdc5fa2`, Microsoft Windows 10.0.26300, Python 3.13.17; `python -m unittest discover -s tests -v` passed 7/7 tests; [CI run 50254445110](https://github.com/Richa-techhub/genesis-singularity/actions/runs/50254445110) passed on `868c0e4`
- **Validator run:** Independent review on `2026-12-24` by `@nishtha1111`; branch `chore/week0-governance`, commit `1e82c19328fe9bc3d031ff4357aafcc55f9ede25`, Windows 11 (`10.0.26300`, AMD64), Python `3.14.7`; working tree clean before and after
- **Inputs:** Repository files on `chore/week0-governance` (`868c0e4a260e948a294e76dbb36454003fdc5fa2` / `1e82c19328fe9bc3d031ff4357aafcc55f9ede25`: `README.md`, component `README.md`s, `.github/CODEOWNERS`, `.github/pull_request_template.md`, `.gitignore`, `.github/workflows/ci.yml`, `requirements.txt`, `tests/test_week0_governance.py`)
- **Validator command and result:** `python -m unittest discover -s tests -v` — 7 tests passed, 0 failed (`0.013s`, exit code `0`)
- **CI evidence:** [CI run 51647627048](https://github.com/Richa-techhub/genesis-singularity/actions/runs/51647627048) on `d207dc5` (passed, merged to `main` in PR #3 `39d329c`); [CI run 50892819984](https://github.com/Richa-techhub/genesis-singularity/actions/runs/50892819984) on `1e82c19` (passed); [CI run 50254445110](https://github.com/Richa-techhub/genesis-singularity/actions/runs/50254445110) on `868c0e4` (passed, preserved)

### Week 1 — Guide 01 Practice & Personal Stock Replay (`backtester/`, PR #4 & PR #7)

- **Builder runs:** `@Richa-techhub` (Windows `10.0.26300`, Python `3.13.17`): Practice baseline on `dcf34f4` ([PR #4](https://github.com/Richa-techhub/genesis-singularity/pull/4), synced `b2c4cc1`, merged `ebd2f0b`); Section 8 `TATAPOWER` (`2026-12-09`–`2026-12-15`, open-to-open `₹327.00 → ₹328.70`, `5/5` unit tests) on `f367bce` ([PR #7](https://github.com/Richa-techhub/genesis-singularity/pull/7), synced `082c8fc`, merged `bb62d9d`).
- **Validator run:** `@Vansu18` (`2026-12-26`, Windows PowerShell, Python `3.14.3`, commits `dcf34f4` and `f367bce`): independently verified Section 7 Baseline + Tests `A–E`, 5 raw NSE `TATAPOWER` `EQ` rows (`TATAPOWER_Section8_NSE_Source_Evidence.zip`), `replay.py` vs `actual.txt` (`2005.22`), closed-form calculation (`2005.2215`), and split/bonus-free status (`2026-12-09`–`2026-12-15`).
- **Component validation record:** [`backtester/guide01_own_stock/VALIDATION.md`](https://github.com/Richa-techhub/genesis-singularity/blob/main/backtester/guide01_own_stock/VALIDATION.md) (on `main` at `bb62d9d`).

### Week 1 — Guide 02 Limit Order Book & Matching Engine (`exchange/`, PR #5 & PR #10)

- **Implementation & PR status:** `@Vansu18` (`Python 3.14.3`), [PR #5](https://github.com/Richa-techhub/genesis-singularity/pull/5) merged to `main` (`37aedaf` → `22b427d`, CI passed).
- **Validator records:**
  - Pre-merge run (`2026-12-27`, `@nishtha1111`, Windows, Python `3.14.7`) 8-case trace verification recorded against earlier commit `edc4d7395c5f2796dbb097e131e1427990e39540` in [`exchange/guide02/VALIDATION.md`](https://github.com/Richa-techhub/genesis-singularity/blob/main/exchange/guide02/VALIDATION.md) (committed by `@Vansu18` in `d0c55a9`; exact 14-line main-case output omitted).
  - Post-merge rerun (`2026-12-28`, `@nishtha1111`, Windows, Python `3.14.7`) on merged `main` commit `bb62d9d44dda02803aad6e8648d6cf41f736f886` (`PR #7` merge commit; `origin/main` had advanced to `94dab06`): all 8 cases (`exchange/guide02/orders.txt` full 14-line trace + all 7 `tests/*` folders) exited `0`, matched `expected.txt` verbatim, and found no problems in [PR #10](https://github.com/Richa-techhub/genesis-singularity/pull/10) (`4970d257eb3719b344a956144ddb351050c188fd`, CI `test` passed in runs `52259880515` & `52259250996`, approved by `@Richa-techhub` `6528212121` & `@Vansu18` `6528421739`, merged to `main` at `d50a421fe3dc346fc6bc64aa98ef847b203b54e2`).

### Week 1 — Data Pipeline (`data/`, PR #6 — Merged `94dab06`)

- **Independent validator runs (`@nishtha1111`):**
  - Initial PR #6 audit (`2026-12-27`, commit `c58d6c7e2609c2755e13dfcc74bd99fb978e288f`, Windows / Python `3.14.7`, [CI run 52113775221](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52113775221) green):
    - Clean-clone `pytest`: `17` passed, `1` skipped (`50.34s`); full local suite with 4 raw NSE boundary files: `18/18` passed (`1.211s`, `0` skipped).
    - Verified `61,334` rows × `50` tickers (`20` Large / `15` Mid / `15` Small) × `1,241` dates (`2021-12-15`–`2026-12-15`; `1305` weekdays − `71` closed NSE holidays + `7` special weekend sessions; `3` weekday Muhurat sessions retained), `6/6` raw NSE-to-SQLite comparisons, `SQLite` ↔ Contract 1 CSV parity (`0` mismatches/NaNs/bad OHLC/dupes), byte-identical `export_contract1_csv`, existing-date `--date 2025-09-22` refresh (`61,334 → 61,334`, `0` dupes), `392` sanity flags, `268` unique non-`EQ` rows (`SCI` `2023-03-31`–`2023-04-18` `BE` transition verified in raw Bhavcopy), `23` split/bonus `adjust` factors exact (`POWERGRID` `3.33e-12` CSV float truncation only), `NESTLEIND` double event, and raw-reload idempotency (`0.00e+00` / `0` vol diff).
    - **Verified SHA-256 hashes (`c58d6c7` outputs):**
      - `data/processed/prices.csv`: `87b12c2ffa42279e1d1f546db20e57691d727129fbe1663f668ea6cdda6dbd26`
      - `data/processed/prices.sqlite`: `b944fcf3cd6bc8bb6c87fa5d8b4ae3e300b8aa334e01eaf7c979bfc6b32a0e9e`
      - `data/logs/sanity_flags.csv`: `a97f272c64a66438d9dd7ed75ac7777e65cfdbc10cf3950268bb7f237b443aae`
  - Final PR #6 approval re-review (`2026-12-27`, approval review `6523090739` on PR head `b347b44d325442fa097841151928243b291344b0`, [CI run 52125899966](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52125899966) `test` success; merged to `main` in [PR #6](https://github.com/Richa-techhub/genesis-singularity/pull/6) at `94dab06cfc724622d346d749211f9277f3dbbd05`): cleared Gates 1–3 (`BOSCHLTD` `2026-12-23` `adjust` conversion + incremental activation test, CLI `--export-only` / `--date` error handling, `select_universe.py` import safety / `mergesort` / overwrite guard / `--force` / `--output`, `load_ticker_mappings()` validation/chain checks + `6` regression tests, `27/27` repository tests, and all `5` tracked reference CSVs confirmed untouched).
- **Member A (`@nishtha1111`) Policy Decisions (`2026-12-27`):**
  1. **Corporate actions:** Confirmed keeping the `4` demergers (`MOTHERSON 2022-01-14`, `SCI 2023-03-31`, `RELIANCE 2023-07-20`, `VEDL 2026-04-30`) and `NATCOPHARM` rights (`2026-10-01`) provisionally unadjusted (`factor = 1.0`, `flag_unadjusted_provisional`) with explicit return/backtesting disclosures.
  2. **Trading series:** Confirmed strict `EQ`-only policy (`BE`/non-`EQ` excluded, no forward-fill, `268` diagnostic flags retained).
  3. **Dividends:** Confirmed excluded (price-return series only).
- **Builder-reported historical evidence & merged Gate 1–3 follow-ups (`@Richa-techhub`, Python `3.13.17`):** Isolated clean-clone rebuild (`2026-12-27`, `PASS` on `1,241` locally supplied raw CSVs; live NSE HTTP untested) and historical `2026-12-23` Yahoo Finance v8 Chart 20-row comparison (`18/20` match; `RELIANCE` & `MOTILALOFS` explained) are builder-reported snapshots, not independently rerun live. Gate 1 (`BOSCHLTD` `2026-12-23` `adjust` + regression test, CLI `--export-only` / invalid `--date` error handling), Gate 2 (`select_universe.py` + `load_ticker_mappings()` safeguards + `6` regression tests), and [data/README.md](./data/README.md) updates were committed at `b347b44d325442fa097841151928243b291344b0` (`27/27` repository unit tests passing: `20` data + `7` governance; `26` passed, `1` skipped without `data/raw/` boundary CSVs), passed [CI run 52125899966](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52125899966), received `@nishtha1111`'s approval review `6523090739` (`2026-12-27`), and merged into `main` in PR #6 (`94dab06cfc724622d346d749211f9277f3dbbd05`).

### December 30 Horizon Foundation & Causal Backtester CLI (`horizon.yaml`, `backtester/main.py`, PR #12 & PR #13)

- **Horizon submission foundation (PR #12 — Merged `2cdbb86`):** Root [`horizon.yaml`](./horizon.yaml) (`team: tectonic`), [`Dockerfile`](./Dockerfile) (`python:3.13-slim`), [`.dockerignore`](./.dockerignore), and [`tests/test_horizon_config.py`](./tests/test_horizon_config.py) passed [CI run 52276617475](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52276617475/job/161666344767) on `e7e384b`, received `@nishtha1111`'s `APPROVED` review, and merged into `main` at `2cdbb8640751021e2f111f874e254abba6fe9355`.
- **Backtester CLI builder run (`@Richa-techhub`, Windows `10.0.26300`, Python `3.13.17`, branch `backtester/horizon-cli`, commit `c93dd783bce976ff9236ea518dadf5c0c6ec5fad`):**
  - Local Backtester spec suite (`pytest tests/test_backtester_horizon.py -v`): **`19/19` passed** (`test_bt01`–`test_bt19`, covering `R1`–`R12` + `Clarified` rules). *(Note: locally authored spec tests, not the organizer's 19 hidden Horizon portal cases.)*
  - Full local pytest suite on `c93dd78` (`pytest -v`): **`54 passed, 1 skipped, 20 subtests passed`** in `6.30s` (`test_real_boundary_bhavcopies_when_present` skipped cleanly without raw NSE CSVs).
  - Local Contract 1 real-data smoke test (`data/processed/prices.csv`, `61,334` rows × `1,241` dates, `50` deterministic rebalance weight rows, `cash=1000000`, `cost=0.001`): exit code `0`, `1,241` `date,equity` rows, final equity `3678056.6758438027`, runtime `0.3747s`.
- **Temporary GitHub Actions offline Docker verification ([CI run 52312902111](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52312902111/job/161787711302), `ubuntu-latest`, combined tree `5b3bc06` + temporary workflow `99a4594`):**
  - `docker build -t genesis-singularity:checkin -f Dockerfile .` completed cleanly (`success`).
  - `--network none` offline container runs passed (`success`) for `pytest` (`test_horizon_config.py`, `test_backtester_horizon.py`, `test_guide01_own_stock.py`, `test_week0_governance.py`), all `8/8` Week 1 Guide 02 Matching Engine cases, and `backtester/main.py` with a read-only mounted fixture (`2026-01-01 -> 1049.0`, `2026-01-02 -> 1099.0` within `rel_tol=1e-6`).
- **Pending validator & evaluator status:** Independent validation/approval by `@Vansu18`, `main`-targeted PR #13 CI run, and official Event Horizon 19-case portal evaluation remain **pending**.

## Reproduce

From the repository root, run the governance and component test suites:

```bash
python -m unittest discover -s tests -v
```

With `pytest` installed (as run in GitHub Actions CI):

```bash
pytest -v
```

For Week 1 component builds and reproductions, follow [data/README.md](./data/README.md) (`python data/scripts/process_bhavcopy.py`), [`backtester/guide01_own_stock/README.md`](https://github.com/Richa-techhub/genesis-singularity/blob/main/backtester/guide01_own_stock/README.md), and [`exchange/guide02/README.md`](https://github.com/Richa-techhub/genesis-singularity/blob/main/exchange/guide02/README.md).

## Results

### Week 0 — Repository Governance and Baseline Checks

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W0-01` | Baseline structure, CODEOWNERS, PR template, `.gitignore`, and Markdown link tests (`tests/test_week0_governance.py`) | Exit code `0`, all test cases pass | Builder (`@Richa-techhub`, `2026-12-21`, commit `868c0e4`, Windows `10.0.26300`, Python `3.13.17`): 7 passed, 0 failed. Validator (`@nishtha1111`, `2026-12-24`, branch `chore/week0-governance`, commit `1e82c19`, Windows 11 `10.0.26300` AMD64, Python `3.14.7`, clean tree before/after): `python -m unittest discover -s tests -v` — 7 tests passed, 0 failed (`0.013s`, exit code `0`). | `Pass` |
| `W0-02` | GitHub Actions CI workflow on PR to `main` | Workflow passes `pytest -v` on PR | [CI run 51647627048](https://github.com/Richa-techhub/genesis-singularity/actions/runs/51647627048) on `d207dc5` (passed, merged in PR #3 `39d329c`); [CI run 50892819984](https://github.com/Richa-techhub/genesis-singularity/actions/runs/50892819984) on `1e82c19` (passed); [CI run 50254445110](https://github.com/Richa-techhub/genesis-singularity/actions/runs/50254445110) on `868c0e4` (passed, preserved) | `Pass` |
| `W0-03` | GitHub `Protect main` ruleset active & enforced | PR + 1 approval + block force push + required CI check enforced | Active ruleset `Protect main` (ID `29565290`) on public repo: PR + 1 approval, stale reviews dismissed, last-push approval required, resolved review threads, merge commits only, force pushes/deletions blocked, CI `test` check verified passing on PRs (`51647627048`, `52113775221`). Remaining caveats: `require_code_owner_review` is `false`, `strict_required_status_checks_policy` is `false`, and the legacy branch-protection endpoint returned HTTP 401. | `Partial` |
| `W0-04` | Every team member (`@Richa-techhub`, `@nishtha1111`, `@Vansu18`) merges one real PR to `main` | 3 merged PRs via merge commit | `3/3` members merged via merge commits: `@Richa-techhub` (PR #1, #4, #6, #7, #8), `@Vansu18` (PR #2, #5), and `@nishtha1111` ([PR #10](https://github.com/Richa-techhub/genesis-singularity/pull/10), `exchange/guide02-post-merge-validation` @ `4970d25` → merge commit `d50a421` on `2026-12-28`, CI `test` passed, approved by `@Richa-techhub` `6528212121` & `@Vansu18` `6528421739`, merged by `@Vansu18`). (`member-a/research` `0c76e04` remains an unmerged research branch.) | `Pass` (3/3) |

### Week 1 — Guide 01 Backtesting Practice & Exercise (`backtester/`, Validator: Member C `@Vansu18`)

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W1-G01-01` | Guide 01 Section 7 practice replay (`backtester/guide01_practice/`, PR #4) + Validator Tests `A–E` | Exact match vs `expected.txt` (`1038.94`), plus Tests `A–E` outputs/errors | Builder verified & merged in PR #4 (`dcf34f4` → `ebd2f0b`); `@Vansu18` (`2026-12-26`, Python `3.14.3`, `dcf34f4`) independently passed Baseline + Tests `A–E` in [`backtester/guide01_own_stock/VALIDATION.md`](https://github.com/Richa-techhub/genesis-singularity/blob/main/backtester/guide01_own_stock/VALIDATION.md). | `Pass` |
| `W1-G01-02` | Guide 01 Section 8 `TATAPOWER` 5-day exercise (`backtester/guide01_own_stock/`, PR #7) | Open-to-open replay (`₹2,005.22`), calculator `2005.2215`, 5 raw NSE rows, zero splits/bonuses | `5/5` unit tests (`f367bce`) merged in PR #7 (`082c8fc` → `bb62d9d`); `@Vansu18` (`2026-12-26`, `f367bce`) verified raw NSE match, `replay.py` vs `actual.txt`, `2005.2215`, and split/bonus-free status in [`backtester/guide01_own_stock/VALIDATION.md`](https://github.com/Richa-techhub/genesis-singularity/blob/main/backtester/guide01_own_stock/VALIDATION.md). | `Pass` |

### Week 1 — Guide 02 Limit Order Book & Matching Engine (`exchange/`, Validator: Member A `@nishtha1111`)

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W1-G02-01` | Guide 02 single-stock LOB & FIFO matching (main 10-order case + 7 `tests/*` folders, PR #5 & PR #10) | All 8 cases match `expected.txt` and hand `worksheet.csv` | PR #5 merged (`22b427d`, CI green); historical 8-case trace on `edc4d73` (`2026-12-27`) preserved in [`exchange/guide02/VALIDATION.md`](https://github.com/Richa-techhub/genesis-singularity/blob/main/exchange/guide02/VALIDATION.md). Independent post-merge rerun completed by `@nishtha1111` (`2026-12-28`, Windows, Python `3.14.7`) on merged `main` `bb62d9d`: all 8 cases (verbatim 14-line main trace + 7 `tests/*` folders) exited `0` matching `expected.txt`, merged in [PR #10](https://github.com/Richa-techhub/genesis-singularity/pull/10) (`4970d25` → `d50a421`, CI `52259880515` passed, approved by `@Richa-techhub` `6528212121` & `@Vansu18` `6528421739`). | `Pass` |

### Week 1 — Data Pipeline (`data/`, Validator: Member A `@nishtha1111`)

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W1-01` | Universe coverage >= 50 NSE stocks across large/mid/small caps (~5 years) | >= 50 stocks, ~5 years daily coverage; validated universe & ticker-mapping rules | `@nishtha1111` (`2026-12-27`): verified `50` stocks (`20/15/15`), `5` substitutions, and `4` existing `ticker_mappings.csv` entries on `c58d6c7`; in approval review `6523090739` (`2026-12-27`) on PR head `b347b44` ([CI run 52125899966](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52125899966) `test` success), verified all `5` tracked reference CSVs untouched and approved `select_universe.py` (import-safe, `NSE Symbol` `mergesort`, overwrite guard, `--force`/`--output`) and `load_ticker_mappings()` (`pd.isna()`, strict date, empty/self/duplicate/chain rejection) + `6` regression tests (`27/27` suite); merged in PR #6 (`94dab06`). | `Pass` |
| `W1-02` | Split and bonus adjustments + one event worked by hand | Adjusted price matches hand calculation; normal ex-date return | `@nishtha1111` (`2026-12-27`): verified `23` `adjust` factors (`0.00e+00` diff; `POWERGRID` `3.33e-12` CSV truncation), `NESTLEIND` double event, and idempotency on `c58d6c7`, and confirmed provisional `factor=1.0` for `4` demergers + `NATCOPHARM` rights; in approval review `6523090739` (`2026-12-27`) on PR head `b347b44` ([CI run 52125899966](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52125899966)), verified `BOSCHLTD` `2026-12-23` -> `adjust`, `DIXON` `out_of_window`, unchanged `2021–2026` adjustments, and incremental activation regression test; merged in PR #6 (`94dab06`). | `Pass` |
| `W1-03` | Section 9 sanity checks (`>0` prices, `low <= open,close <= high`, uniqueness, trading days, ±20% flag log, second-source check) | All checks executed and every flag logged | `@nishtha1111` (`2026-12-27`): verified `89` holidays, `7` special sessions (`1,241` dates), `392` sanity flags, `268` non-`EQ` diagnostic flags (`SCI` `BE` transition traced in raw Bhavcopy), and `2026-12-23` Yahoo 20-row comparison table (`18/20` match; `RELIANCE` & `MOTILALOFS` explained) on `c58d6c7`, and submitted final PR #6 approval (`6523090739` on `b347b44`, [CI run 52125899966](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52125899966), merged `94dab06`). **Explicit limitation:** full `1,241`-file isolated rebuild (`PASS`, live NSE HTTP untested) and Yahoo `2026-12-23` 20-row snapshot remain builder-reported evidence (`@Richa-techhub`), not independently rerun live. | `Pass` |
| `W1-04` | Clean export in Contract 1 schema (`date,ticker,open,high,low,close,volume`) and clean-clone rebuild from `data/README.md` | Exact 7-column schema, rebuildable without manual edits | `@nishtha1111` (`2026-12-27`, Python `3.14.7`, `c58d6c7`, CI run `52113775221`): `18/18` unittest with raw boundary files (`1.211s`), `17 passed / 1 skipped` clean-clone pytest (`50.34s`), `6/6` raw NSE-to-SQLite checks, `61,334` rows / `50` tickers / `1,241` dates, SQLite ↔ CSV parity (`0` mismatches), byte-identical re-export, `--date 2025-09-22` refresh (`0` dupes), exact SHA-256 (`87b12c2...`, `b944fcf...`, `a97f272...`); CLI `--export-only`/`--date` fixes, Gate 2 safeguards, & `27/27` unit tests committed at `b347b44`, passed [CI run 52125899966](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52125899966), approved by `@nishtha1111` (`6523090739`), & merged in PR #6 (`94dab06`). | `Pass` |

### Week 2 — Backtesting Engine (`backtester/`, Validator: Member C `@Vansu18`)

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W2-01` | Signal execution and look-ahead trap prevention (decide day `t`, fill day `t + 1` open) | Passes causal execution and look-ahead unit tests | Builder (`@Richa-techhub`, `c93dd78`): `19/19` local spec tests in `tests/test_backtester_horizon.py`, `54 passed / 1 skipped` full pytest (`6.30s`), and `--network none` Docker verification ([run 52312902111](https://github.com/Richa-techhub/genesis-singularity/actions/runs/52312902111/job/161787711302)). **Pending:** `main`-targeted PR #13 CI run, `@Vansu18` independent validation, and 19 hidden Horizon evaluator cases (`NOT TESTED`). | `Partial` |
| `W2-02` | Transaction cost (`0.001 × value traded` per side), cash/position accounting, and reproducibility | Exact match to hand-worked portfolio calculation | Builder (`@Richa-techhub`, `c93dd78`): verified across `test_bt01`–`test_bt19` (`repr(float)` precision), `0.3747s` Contract 1 real-data smoke test (`1,241` rows, final equity `3678056.6758438027`), and `--network none` Docker run `52312902111`. **Pending:** `@Vansu18` independent validation and official Horizon 19-case portal grading (`NOT TESTED`). | `Partial` |
| `W2-03` | Performance metrics (CAGR, drawdown, turnover, Sharpe + 95% CI) | Matches independent calculation | - | `Not run` |

### Week 2 — Exchange & Matching Engine (`exchange/`, Validator: Member A `@nishtha1111`)

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W2-04` | Order submission, cancellation, and book sorting | Book state matches expected bid/ask queues | - | `Not run` |
| `W2-05` | Price-time priority and partial fills | Better price first; FIFO within price; remainder rests in book | - | `Not run` |

### Week 3 — Market-Making Bots (`bots/`, Validator: Member B `@Richa-techhub`)

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W3-01` | Two-sided quote placement, cancellation, and quote skewing | Quotes update and skew correctly as inventory shifts | - | `Not run` |
| `W3-02` | Inventory cap enforcement (`|q| <= 100`) and adverse-selection behaviour | Session freezes or limits exposure on breach; tested across conditions | - | `Not run` |

### Week 3–4 — Research & Strategy (`research/`, Validator: Member C `@Vansu18`)

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W3-03` | Alpha calculations, rolling-window causality, and zero look-ahead bias | Matches manual formulas; ends at day `t` | - | `Not run` |
| `W4-01` | Walk-forward validation, variant count disclosure, and seeded bootstrap Sharpe 95% CI | Reproducible CI with fixed seed; out-of-sample behaviour documented | - | `Not run` |

## Limits

- **Public repository ruleset status and caveats:** Repository visibility is public and the `Protect main` ruleset (ID `29565290`) is active with PR + 1 approval, dismissed stale reviews, last-push approval, resolved review threads, merge commits only, restricted force pushes/deletions, and required CI `test` check verified passing across PRs (`51647627048`, `52113775221`, `52125899966`). Remaining caveats: `require_code_owner_review` is `false`, `strict_required_status_checks_policy` is `false`, and the legacy branch-protection endpoint returned HTTP 401.
- **Merged vs. unmerged PR / branch status:** PR #1 (`dbbcb44`), PR #2 (`cf2919a`), PR #3 (`39d329c`), PR #4 (`ebd2f0b`), PR #5 (`22b427d`), PR #6 (`b347b44` → `94dab06`, approved by `@nishtha1111` in review `6523090739` with CI run `52125899966`), PR #7 (`bb62d9d`), PR #8 (`80bfa2a` → `dc494cc`, approved by `@nishtha1111` in review `6528063453`), PR #10 (`4970d25` → `d50a421`, approved by `@Richa-techhub` `6528212121` & `@Vansu18` `6528421739` with CI runs `52259880515` & `52259250996`), PR #11 (`d269436` → `0dc812e`), and PR #12 (`e7e384b` → `2cdbb86`, approved by `@nishtha1111` with CI run `52276617475`) are merged on `main`, completing `W0-04` (`3/3`). PR #13 (`backtester/horizon-cli`) and PR #14 (`research/strategy-cli`) remain open awaiting review. Member A's (`@nishtha1111`) earlier `member-a/research` (`0c76e04`) remains an unmerged research branch.
- **Data Pipeline methodological limits & approved Week 1 policies:** Dataset uses June 2026 NIFTY 500 & AMFI inputs across `2021-12-15`–`2026-12-15` (retrospective selection look-ahead & survivorship bias), excludes cash dividends (price-return series only, confirmed by `@nishtha1111`), excludes `BE`/non-`EQ` series (`268` diagnostic flags retained, confirmed by `@nishtha1111`), leaves `4` demergers and `NATCOPHARM` rights provisionally unadjusted (`factor=1.0` with backtesting distortion disclosed, confirmed by `@nishtha1111`), and leaves full `1,241`-file rebuild / live NSE HTTP download & `2026-12-23` Yahoo 20-row comparison as builder-reported rather than independently rerun.
- **Horizon Backtester CLI & Week 2–4 component scope:** Guide 02 (`exchange/`, PR #5 merged `22b427d`) post-merge 8-case validation on merged `main` `bb62d9d` is recorded and merged in PR #10 (`4970d25` → `d50a421`). PR #13 (`backtester/main.py`) implements `backtester_spec_v1.md` (`date,equity` CSV only); portfolio performance metrics (`W2-03`: CAGR, drawdown, turnover, Sharpe + 95% CI), official Horizon 19-case portal evaluation (`NOT TESTED`), and `@Vansu18`'s independent approval remain pending. Week 2–4 Strategy (`research/`, PR #14 open), Exchange TCP (`W2-04`–`W2-05`), and Market-Making Bots (`W3-01`–`W3-02`) deliverables remain unmerged / `Not run`.
