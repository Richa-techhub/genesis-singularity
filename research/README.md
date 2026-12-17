# Research and Strategy (`research/`)

Develops cross-sectional alpha signals, portfolio construction (z-scoring/ranking, alpha combination, long-only scaling, 20% weight cap, and volatility targeting), walk-forward evaluation, and the final research note.

> **Week 0 Status:** Governance scaffold only. Alpha experiments, strategy weights, and research notes are scheduled for Week 3+.

## Ownership

| Role | Member |
|---|---|
| Builder | Member A (`@nishtha1111`) |
| Validator (`CODEOWNERS`) | Member C (`@Vansu18`) |

## Planned Scope and Rules

- **No look-ahead bias:** Rolling windows end on day `t` and never include `t + 1`; signals on day `t` trade at day `t + 1` open.
- **Required reporting:** Annualized Sharpe ratio with 95% confidence interval (bootstrap with fixed random seed), portfolio turnover, multiple-testing variant count, and comparison against benchmarks after 0.1% one-way transaction costs.
- **Notebook hygiene:** Keep `.ipynb_checkpoints/` out of version control (excluded in [`../.gitignore`](../.gitignore)).

## Prerequisites

- Python 3.11+ and dependencies in [`../requirements.txt`](../requirements.txt) (plus `../data/` and `../backtester/` once merged).

## First Run

No strategy or research script is merged on `main` yet. From the **repository root**, verify the baseline repository tests:

```bash
python -m unittest discover -s tests -v
```

## Troubleshooting

- **Unexpectedly high backtest Sharpe:** Check for look-ahead bias (same-day close fill), unadjusted splits/bonuses, or missing transaction costs (`0.001` per side).

## Verification

See [the validation plan](../VALIDATION.md) for research validation checks (`W3-*` / `W4-*`) and validator sign-off requirements.
