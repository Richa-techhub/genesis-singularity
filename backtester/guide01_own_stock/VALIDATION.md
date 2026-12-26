# Guide 01 Validation Record — Practice & Section 8 Personal Exercise

- **Author / Builder:** Member B (`@Richa-techhub`)
- **Designated Validator:** Member C (`@Vansu18`)
- **Target Component:** `backtester/guide01_practice/` and `backtester/guide01_own_stock/`
- **Independent Validation Status:** **Validated and signed off by Member C (`@Vansu18`)**

*(Note: Kept inside `backtester/guide01_own_stock/VALIDATION.md` per Guide 01 Section 8 so it does not alter or conflict with root `VALIDATION.md` on `chore/week0-governance` or `data/corporate-actions`.)*

---

## 1. Builder Local Verification Record (Section 8 — `TATAPOWER`)

- **Run Date:** `2026-12-23`
- **Performed By:** `@Richa-techhub` (Builder local verification; **not** independent validator sign-off)
- **Branch:** `backtester/guide01-own-stock` (branched from `backtester/guide01-practice` at `dcf34f4`)
- **OS / Runtime:** Windows (`10.0.26300`), Python `3.13.17`
- **Input Dataset:** `backtester/guide01_own_stock/lab_prices.csv` (`TATAPOWER`, NSE UDiFF CM Bhavcopies `2026-12-09` through `2026-12-15`, zero splits/bonuses verified)
- **Reproduce Command:** `cd backtester/guide01_own_stock && python replay.py > actual.txt`
- **Automated Test Command:** `python -m unittest discover -s tests -v`

### Local Verification Results Table

| ID | Check | Expected | Observed | Status |
| --- | --- | --- | --- | --- |
| G01-S8-01 | Exact 5-day `TATAPOWER` replay output (`C=2000`, Buy Day 1 open `327.00`, Sell Day 5 open `328.70`, `n=5`, fee `0.1%`) | 5 lines matching manual arithmetic, Day 5 equity `2005.22` | Exact 5 lines saved in `actual.txt`, Day 5 equity `2005.22` | Pass (Builder check) |
| G01-S8-02 | Guide 01 closed-form final equity check $C + n(S - B) - 0.001 n(B + S)$ to the paisa | `2000 + 8.50 - 3.2785 = 2005.2215` (`₹2005.22`) | `2005.2215` (`2005.22` rounded to 2 d.p.) | Pass (Builder check) |
| G01-S8-03 | Non-negative cash guard before buying | Raises `ValueError` if `cost + fee > cash` | Verified in `test_non_negative_cash_guard_before_buy` | Pass (Builder check) |
| G01-S8-04 | Strict 5-distinct chronological ISO dates & finite positive prices | Rejects <5/>5 rows, duplicates (Bug E), out-of-order, bad dates, non-positive prices before output | Verified in unit tests | Pass (Builder check) |

---

## 2. Independent Validator Checklist (`@Vansu18`) — Completed

- **Run Date:** `2026-12-26`
- **Performed By:** Member C (`@Vansu18`)
- **Environment:** Windows (PowerShell), Python `3.14.3`
- **Commit SHAs Verified:** `dcf34f4` (`backtester/guide01_practice/`), `f367bce` (`backtester/guide01_own_stock/`)
- **Implementation Changes:** None (original files restored cleanly after every practice test)

| Test ID | Required Check | Target Folder | Status | Validator Result / Notes |
| --- | --- | --- | --- | --- |
| G01-VAL-0 | Practice Test 0 (Baseline): unmodified `lab_prices.csv` vs `expected.txt` | `backtester/guide01_practice/` | **PASS** | Exit `0`; exact match vs `expected.txt` (final equity `1038.94`) |
| G01-VAL-A | Practice Test A: fee rate `0` → final equity `1040.00` | `backtester/guide01_practice/` | **PASS** | Exit `0`; all fees `0.00`, final equity `1040.00` |
| G01-VAL-B | Practice Test B: all open/close `100` → final equity `999.00` | `backtester/guide01_practice/` | **PASS** | Exit `0`; two `0.50` fees, final equity `999.00` |
| G01-VAL-C | Practice Test C: change Day 5 open `110 → 90` → Days 1–4 unchanged, final equity `939.04` | `backtester/guide01_practice/` | **PASS** | Exit `0`; Days 1–4 unchanged, final fee `0.45`, final equity `939.04` |
| G01-VAL-D | Practice Test D: Day 3 close `0` → `Bad price on 2026-01-07` | `backtester/guide01_practice/` | **PASS** | Exit `1`; printed `Bad price on 2026-01-07` with no partial daily output |
| G01-VAL-E | Practice Test E: duplicate Day 2 → rejected cleanly before partial output | `backtester/guide01_practice/` | **PASS** | Exit `1`; printed `Duplicate date: 2026-01-06` (Bug E fix verified) |
| G01-VAL-S8 | Own-stock raw NSE source check (`TATAPOWER_Section8_NSE_Source_Evidence.zip`) | `backtester/guide01_own_stock/` | **PASS** | All 5 raw `TATAPOWER` `EQ` rows (`2026-12-09` to `2026-12-15`) match `lab_prices.csv` exactly (`327.00/324.75`, `325.55/325.75`, `323.90/328.30`, `328.30/328.50`, `328.70/324.80`) |

**Validator Sign-off:** Signed off by `@Vansu18` (Member C) on `2026-12-26` (Python `3.14.3`, Windows PowerShell; commits `dcf34f4` and `f367bce`).

### Additional Section 8 Validation Checks (`@Vansu18`, `2026-12-26`)

| Test ID | Check | Status | Validator Result / Notes |
| --- | --- | --- | --- |
| G01-VAL-S8-RUN | Independently run `backtester/guide01_own_stock/replay.py` and compare against `actual.txt` | **PASS** | Python `3.14.3` (Windows PowerShell); `Compare-Object` returned no differences (`EXACT MATCH`, final equity `2005.22`) |
| G01-VAL-S8-MATH | Closed-form verification: `2000 + 5(328.70 - 327.00) - 0.001 * 5(327.00 + 328.70)` | **PASS** | Independently computed `2005.2215` (`₹2,005.22` rounded to 2 d.p.), matching Day 5 output |
| G01-VAL-S8-CA | Split/bonus adjustment check for `TATAPOWER` (`2026-12-09` to `2026-12-15`) | **PASS** | Confirmed no split or bonus adjustment applies during the five exercise dates |

**Updated Sign-off:** All Section 7 and Section 8 checks independently verified and signed off by `@Vansu18` (Member C) on `2026-12-26` (Python `3.14.3`, Windows PowerShell; no implementation changes made).
