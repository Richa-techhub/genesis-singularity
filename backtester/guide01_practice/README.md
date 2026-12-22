# Guide 01 Practice Replay (`backtester/guide01_practice/`)

Independent Python implementation of the Week 1 Guide 01 five-day account replay on the organiser-supplied `lab_prices.csv`.

- **Owner:** Member B (`@Richa-techhub`)
- **Validator:** Member C (`@Vansu18`)
- **Input:** `lab_prices.csv` (exactly 5 rows with 5 distinct `YYYY-MM-DD` dates in strictly oldest-first chronological order, and finite positive `open`/`close` prices)
- **Validation:** Rejects missing/extra rows, duplicate dates, non-`YYYY-MM-DD` or out-of-order dates, and non-positive/invalid prices before printing any output.
- **Rule:** Start with `₹1,000.00` cash, `0` shares; buy `5` shares at Day 2 open; sell `5` shares at Day 5 open; `0.1%` (`0.001`) fee on every buy and sale.
- **Output:** `date trade shares fee cash equity simple% log%` matching `expected.txt`.
- **Limits:** Practice replay only; one stock, five days, fills at open, no slippage; validator Tests `A`–`E` (with Test E now caught and rejected by the Bug E duplicate-date check) and the own-stock 5-day exercise are tracked separately.

## Run

From `backtester/guide01_practice/`:

```bash
python replay.py > actual.txt
```

Compare against `expected.txt` (PowerShell):

```powershell
Compare-Object (Get-Content actual.txt) (Get-Content expected.txt)
```

Expected: no differences printed (`exit code 0`).
