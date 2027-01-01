# Backtester Design (`backtester/guide02_portfolio/`)

**Builder:** Richa (`@Richa-techhub`) | **Validator (`CODEOWNERS`):** Vanshika (`@Vansu18`) — **Independent validation COMPLETE (`APPROVED` in [`VALIDATION.md`](./VALIDATION.md))**

> **Validator scope & reconfirmation:** Vanshika's `2026-12-31` `APPROVED` sign-off in [`VALIDATION.md`](./VALIDATION.md) applies to the pre-branch handover package she independently tested (`replay.py`, `strategy.py`, `worksheet.csv`, and `outputs/`). Any subsequent code changes, documentation updates, or final PR contents on `week2/guide01-portfolio-backtester` must be reconfirmed by `@Vansu18`.

---

## 1. The Path From Data to Equity

1. **Load & validate inputs (`load_prices`, `load_weights`):** Parse `prices.csv` (`open`, `close`) and `weights.csv` (`target_weight`) using BOM-safe CSV reading, strict `YYYY-MM-DD` validation, duplicate detection, and chronological sorting. Validate every price date carries the exact universe `names`, every price is finite and `> 0`, every weight date exists in `prices`, all weights are finite `>= 0`, and per-date weight sums satisfy `sum <= 1.0 + 1e-10`.
2. **Execute pending targets at today's open (`simulate_portfolio`):** On trading day `d`, convert yesterday's `pending` integer targets into orders `q = pending[k] - held[k]` and execute sells before buys in `A–Z` ticker order.
3. **Update account state:** Update unrounded `cash` (`cash -= q * fill + cost`) and integer `held[k] += q`, emitting one `FILL` line per non-zero fill.
4. **Value at today's close:** Compute single shared closing `equity = cash + sum(held[k] * close[d, k] for k in names)` and emit `DAY`.
5. **Convert tonight's decision into tomorrow's targets:** Clear `pending = {}`. If day `d` has a decision in `weights`, compute every stock's whole-share `pending[k]` using that exact same closing `equity` and today's close price.

---

## 2. State Tracked Between Days & Causality

| State Variable | Value Initialized | When Updated | Information Allowed |
|---|---|---|---|
| `cash` (`float`) | `initial_cash` (`1000.0` default) | Only on executed `FILL` at day `d` open | Cash prior to open trade, day `d` fill price, `fee`, `slippage` |
| `held` (`dict[str, int]`) | `0` shares per ticker | Only on executed `FILL` at day `d` open | Prior `held` plus executed `q` |
| `pending` (`dict[str, int]`) | `{}` (empty on Day 1) | Reset daily after `DAY`; set after day `d` close if `d in weights` | **Strict causality:** `equity` and `close` on day `d` only (`>= d + 1` forbidden) |

In [`strategy.py`](./strategy.py), rolling close series `history[name]` append one date at a time in sorted chronological order, guaranteeing look-ahead mutations after date `d` never alter weights or trades before date `d`.

---

## 3. Whole-Share Sizing, Rounding Tolerance & Shared Cash Limit

- **Formula:** `pending[k] = math.floor(equity * w[k] / close[d, k] + 1e-10)` where all `k` share the identical day `d` closing `equity`. Computing `equity` once before sizing prevents ticker ordering from affecting target quantities.
- **`1e-10` epsilon guard:** Prevents IEEE-754 representation artifacts (such as `11.999999999999998`) from truncating exact integer ratios down by 1 share.
- **No leverage / non-negative cash cap (`cap` case):** Before executing any buy (`sign > 0`), `q = min(q, math.floor(cash / (fill * (1 + fee)) + 1e-10))`. Unaffordable extra shares are dropped without partial overdraft or retry on future days (matching Guide 01 Section 7: `cap` requests `10` `A` at `100` close, caps at `9` `A` at `102` open + `0.1%` fee leaving `81.0820` cash).

---

## 4. Transaction Costs, Slippage & Trade Ordering

- **Adverse slippage:** `fill = open * (1.0 + sign * slippage)` (`sign = -1` decreases sell proceeds; `sign = +1` increases buy cost).
- **Proportional fee:** `cost = abs(q) * fill * fee` (`0.001` default).
- **Unrounded internal precision (`stress` requirement):** `cash` retains exact IEEE-754 floats between trades (`cost` is only rounded to `:.4f` on stdout formatting). In `stress`, accumulating unrounded fees (`2.069868`) gives `1059.790132 -> 1059.7901`, whereas pre-rounding per-fill fees gives `1059.7902` and fails `verify.py`.
- **Two-pass `sell` then `buy`, `A–Z` ticker order:** Executing all sells across `sorted(names)` before any buys guarantees cash released by selling stock `B`/`A` is immediately available for subsequent buys on cash-tight days (`2026-01-07` in `base`; `2026-01-09` in `cross`). Within the buy pass, `A–Z` ordering deterministically allocates remaining cash when multiple buys compete for limited cash.

---

## 5. Edge Cases & Missing-Data Policy (Section 12 Rules)

### 5.1 Implemented Guide 01 Engine Behavior (`replay.py` & `strategy.py`)

- **Exits (`target_weight = 0`):** Sets `pending[k] = 0`, selling `held[k]` shares at next open (`A` on `2026-01-07`, `B` on `2026-01-09`).
- **Days with no decision:** `weights` does not contain date `d`; `pending` stays empty, zero trades occur next open, and existing `held` quantities drift mark-to-close (`hold` `2026-01-06..2026-01-12`).
- **Final day decision (`future`):** `weights` on the last date (`2026-01-12`) populates `pending`, but the loop ends at `2026-01-12` close so no synthetic trade is invented.
- **Duplicate, incomplete, or overweight inputs:** Rejected cleanly before any output (`Error: ...` on `stderr`, exit `1`), preventing partial corrupt ledgers.
- **Strict rectangular missing-data contract (preserved intentionally):** `replay.py` stops cleanly (`Error: ...`, exit `1`) whenever any date lacks any ticker present in the file (`tests/missing`). Unexplained gaps never silently forward-fill, zero-fill (`0` would corrupt equity and divide-by-zero target sizing), or fill using future prices.

### 5.2 Section 12 50-Stock NSE Policy Matrix (Implemented vs. Future NSE Runner)

Before running a 50-stock NSE panel through this loop, an upstream preprocessor or dedicated NSE-runner adapter is required. Guide 01's two-stock lab engine stays cleanly separated from any future NSE runner or Horizon Contract 1 integration (`backtester/main.py` in PR #13):

| Guide 01 Sec. 12 Situation | Implemented in Guide 01 Engine (`replay.py` / `strategy.py`) | Required Policy (Documented for Future NSE Runner / Preprocessor) |
|---|---|---|
| **1. Not listed yet** | Not supported on sparse panels (`replay.py` rejects dates missing pre-listing tickers; `strategy.py` waits until `len(closes) >= 3` on complete panels). | Mark the stock as not yet listed before its first trading date, omit it from target sizing, and withhold strategy signals until required rolling lookback history exists after listing. |
| **2. Missing row (`A row is missing`)** | **Implemented:** Stops immediately with exit `1` and `Error:` on any missing `(date, ticker)` slot. Never zero-fills, forward-fills, or uses future prices. | Verify against exchange holiday/trading calendars first ([`data/README.md`](../../data/README.md)); if a single-stock gap cannot be explained, stop the run cleanly rather than synthesizing prices. On Contract 1 `data/processed/prices.csv`, known non-`EQ` gaps (`268` flags) and late listings (`716` total sparse slots across `50` tickers / `44` complete-history tickers) require an explicit preprocessor/adapter boundary. |
| **3. Suspended / zero volume** | **Not implemented in `replay.py`:** `replay.py` does not read or gate on `volume` (`high`/`low`/`volume` are optional here). | **Future NSE-runner policy:** A suspended or `volume == 0` stock must **not trade**. Cancel/defer any pending entry or exit order (no synthetic fill on zero volume) and value existing held shares mark-to-market at the last valid observed `close` until trading resumes with `volume > 0`. |
| **4. Split or dividend** | `replay.py` applies no internal split/dividend factors, keeping prices and share quantities on the upstream adjusted basis without double-adjusting. | Upstream [`data/README.md`](../../data/README.md) adjusts `23` in-window splits/bonuses via cumulative `adj_factor`, excludes cash dividends (**price-return series only**, so ex-dividend drops stay in returns), and keeps `4` demergers (`MOTHERSON`, `SCI`, `RELIANCE`, `VEDL`) + `NATCOPHARM` rights at provisional `factor = 1.0` (`flag_unadjusted_provisional`) with residual ex-date negative returns disclosed. Consumers must keep prices and share counts on this identical adjustment basis and never adjust the same corporate action twice. |
| **5. Delisted** | **Not implemented in `replay.py`:** `replay.py` requires rectangular dates across the full horizon and fails if post-delisting rows disappear. | **Future NSE-runner policy:** Preserve the stock's price history and holding record in ledger history, record the actual final market sale or settlement cash proceeds when delisted, and **never invent a synthetic settlement price**. |
| **6. Look-ahead bias** | **Implemented:** `strategy.py` appends `closes` one chronological date at a time per stock and never reads future rows; `replay.py` executes `d` decisions at `d + 1` open and forbids future-price gap filling. | Maintain strict causal rolling windows per ticker across the full NSE panel and never fill missing dates using future closes. **Upstream limitation:** see Survivorship Bias below regarding June 2026 universe look-ahead. |
| **7. Survivorship bias** | N/A for 2-stock fixture; disclosed here for the 50-stock NSE dataset. | The upstream Contract 1 universe ([`data/reference/selected_universe.csv`](../../data/reference/selected_universe.csv), [`data/README.md`](../../data/README.md)) was constructed from a **June 2026 snapshot** (`AverageMarketCapitalization30Jun2026.xlsx` + `ind_nifty500list.csv`), stratified as `20` Large Cap + `15` Mid Cap + `15` Small Cap (`50` stocks) using `random_state=42`, with **five manual substitutions** (`HDFCBANK`, `BOSCHLTD`, `NAVINFLUOR`, `TATAINVEST`, `CENTRALBK`) replacing late-listing tickers. Using this later June 2026 snapshot back to `2021-12-15` introduces survivorship / retrospective selection bias and does **not** recreate a historically point-in-time universe as of December 2021. |

### 5.3 Contract 1 Real NSE Panel Status (`NOT VERIFIED` Here)

- Because `data/processed/prices.csv` is gitignored and **absent** in this isolated `week2/guide01-portfolio-backtester` worktree (`test_contract1_nse_panel_compatibility_preflight` skips cleanly), end-to-end compatibility against real Contract 1 NSE prices has **NOT been verified** here.
- Based on documented schema properties in [`data/README.md`](../../data/README.md), real `data/processed/prices.csv` (`61,334` rows across `1,241` dates and `50` tickers) contains `716` sparse slots and opens up to `161,980.0`. Strict Guide 01 `replay.py` is intentionally kept rectangular rather than claiming direct sparse 50-stock support; running real 50-stock NSE data requires an explicit preprocessing/adapter boundary (e.g. aligned complete-history filtering or a dedicated sparse NSE runner) plus `--cash` scaling.

---

## 6. Intentional Extensions / Differences From Starter Guide

1. **Optional `--cash <amount>` flag (default `1000.0`):** Added to `replay.py` so real NSE experiments can scale capital beyond `1000.0` while preserving 100% compatibility with positional `W2Guide01/verify.py` invocations.
2. **Optional `[fee]` single-rate positional shorthand:** Supports 2, 3, or 4 positional args (`[fee [slippage]]`, defaulting `fee=0.001`, `slippage=0.0`), generalizing the starter reference's 2-or-4 positional check without breaking `verify.py`.
3. **Strict `YYYY-MM-DD` date validation:** Uses `parse_iso_date` upfront so malformed calendar dates fail fast before simulation (`csv` errors / `ValueError` caught in `main()` -> exit `1`).
4. **Separate from Horizon Contract 1 (`backtester/main.py`):** Horizon's fractional-open engine (`weight`, `date,equity` CSV, R1–R12) stays cleanly untouched in PR #13 / `horizon.yaml`.
