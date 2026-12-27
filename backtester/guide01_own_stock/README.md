# Guide 01 Section 8 Personal Five-Day Replay (`backtester/guide01_own_stock/`)

Personal Week 1 Guide 01 (Section 8) five-day account replay on real audited NSE EQ data for **`TATAPOWER`**.

- **Author:** Member B (`@Richa-techhub`)
- **Designated Validator:** Member C (`@Vansu18`) — *Completed independent validation (2026-12-26)*
- **Ticker & ISIN:** `TATAPOWER` (`INE245A01021`, Large Cap in `data/reference/selected_universe.csv`)
- **Data Source:** Raw NSE UDiFF CM Bhavcopy CSVs (`SctySrs=EQ`, unadjusted raw prices, zero splits/bonuses/corporate actions across `2021-12-15`–`2026-12-15`):
  - `data/raw/BhavCopy_NSE_CM_0_0_0_20261209_F_0000.csv`
  - `data/raw/BhavCopy_NSE_CM_0_0_0_20261210_F_0000.csv`
  - `data/raw/BhavCopy_NSE_CM_0_0_0_20261211_F_0000.csv`
  - `data/raw/BhavCopy_NSE_CM_0_0_0_20261214_F_0000.csv`
  - `data/raw/BhavCopy_NSE_CM_0_0_0_20261215_F_0000.csv`

## Input (`lab_prices.csv`)

Five consecutive NSE trading dates, oldest first (`YYYY-MM-DD`):

```csv
date,open,close
2026-12-09,327.00,324.75
2026-12-10,325.55,325.75
2026-12-11,323.90,328.30
2026-12-14,328.30,328.50
2026-12-15,328.70,324.80
```

## Trading Rule & Safeguards

- **Starting cash (`C`):** `₹2,000.00` (`0` initial shares)
- **Day 1 (`2026-12-09`):** Buy `n = 5` shares at Day 1 `open` (`B = ₹327.00`; purchase cost `₹1,635.00`, entry fee `₹1.635`)
- **Days 2–4 (`2026-12-10`, `2026-12-11`, `2026-12-14`):** Hold `5` shares (`trade = 0`)
- **Day 5 (`2026-12-15`):** Sell all `5` shares at Day 5 `open` (`S = ₹328.70`; gross proceeds `₹1,643.50`, exit fee `₹1.6435`)
- **Transaction fee (`r`):** `0.1%` (`0.001`) on both buy and sell
- **Safeguards:**
  - Strict input validation: exactly `5` rows, `5` distinct `YYYY-MM-DD` dates in strictly oldest-first order, finite positive `open`/`close` prices (`Bug E` fixed before any output).
  - Non-negative cash guard: raises `ValueError` before executing any buy whose `cost + fee` exceeds available cash.

## Exact Reproduction Command

From `backtester/guide01_own_stock/`:

```powershell
python replay.py > actual.txt
```

Expected output (`date trade shares fee cash equity simple% log%`):

```text
2026-12-09 5 5 1.64 363.37 1987.12 NA NA
2026-12-10 0 5 0.00 363.37 1992.12 0.31 0.31
2026-12-11 0 5 0.00 363.37 2004.87 0.78 0.78
2026-12-14 0 5 0.00 363.37 2005.87 0.06 0.06
2026-12-15 -5 0 1.64 2005.22 2005.22 -1.13 -1.13
```

## Final Equity Formula Check (to the Paisa)

$$
\text{final equity} = C + n(S - B) - 0.001 \times n(B + S)
$$

$$
= 2000 + 5(328.70 - 327.00) - 0.001 \times 5(327.00 + 328.70) = 2000 + 8.50 - 3.2785 = ₹2,005.2215 \approx ₹2,005.22
$$

Matches Day 5 output equity `2005.22` to the paisa.

## Three-Line Summary (Guide 01 Section 8)

1. **Stock's biggest daily move:** `-1.13%` (`-1.1263%` simple / `-1.13%` log) on `2026-12-15`, when `TATAPOWER` fell from `₹328.50` (`2026-12-14` close) to `₹324.80` (`2026-12-15` close); its largest positive move was `+0.78%` on `2026-12-11` (`₹325.75` → `₹328.30`).
2. **Account's biggest daily change and why:** `-₹12.885` unrounded (`₹2,000.00` → `₹1,987.115`, printed `₹2,000.00` → `₹1,987.12`) on `2026-12-09`, driven by buying `5` shares at Day 1 `open` (`₹327.00`) vs closing at `₹324.75` (`-₹11.25`) plus the `₹1.635` (`₹1.64` printed) entry fee (largest daily gain was `+₹12.75` on `2026-12-11` when the close rose `₹2.55`/share across `5` shares with no trade fee; on `2026-12-15`, selling at Day 5 `open` `₹328.70` insulated the account from the `-1.13%` closing drop).
3. **Total fees paid:** `₹3.2785` exact (`₹3.28` printed sum across `actual.txt`), comprising `₹1.635` (`₹1.64` printed) on the Day 1 purchase (`5 × ₹327.00`) and `₹1.6435` (`₹1.64` printed) on the Day 5 sale (`5 × ₹328.70`).
