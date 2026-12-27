# Backtesting Engine (`backtester/`)

Replays historical trading strategies one day at a time without look-ahead bias: reads market data up to day `t`, consumes target portfolio weights, fills trades at day `t + 1` open with transaction costs (`0.001 × value traded` per side), and records the portfolio equity curve and performance metrics.

> **Week 0 Status:** Governance scaffold only. Implementation and hidden look-ahead trap tests are scheduled for Week 2+.

## Ownership

| Role | Member |
|---|---|
| Builder | Member B (`@Richa-techhub`) |
| Validator (`CODEOWNERS`) | Member C (`@Vansu18`) |

## Planned Contract and Constraints

- **Inputs:** Daily OHLCV table (`date, ticker, open, high, low, close, volume`) from `../data/` and daily target weights (`weights.csv`).
- **Constraints:** Long-only, no leverage (`w_i >= 0`, `sum(w_i) <= 1`), maximum single-stock weight `0.20`, and strict causal ordering (decide on day `t`, fill at day `t + 1` open).
- **Outputs:** Equity curve, simple portfolio returns, transaction costs, turnover, max drawdown, CAGR, and annualized Sharpe ratio with 95% confidence interval.

## Prerequisites

- Python 3.11+ and packages listed in [`../requirements.txt`](../requirements.txt).

## First Run

No backtester executable is merged on `main` yet. From the **repository root**, verify the baseline repository tests:

```bash
python -m unittest discover -s tests -v
```

## Troubleshooting

- **Import or path errors:** Run commands from the repository root rather than inside `backtester/`.

## Verification

See [the validation plan](../VALIDATION.md) for backtester validation checks (`W2-*`) and validator sign-off requirements.
