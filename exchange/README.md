# Exchange and Matching Engine (`exchange/`)

Simulates a limit order book and continuous matching engine enforcing strict price-time priority, partial fills, order cancellations, and bid-ask book consistency.

> **Week 0 Status:** Governance scaffold only. Order book and matching engine implementation is scheduled for Week 2+.

## Ownership

| Role | Member |
|---|---|
| Builder | Member C (`@Vansu18`) |
| Validator (`CODEOWNERS`) | Member A (`@nishtha1111`) |

## Planned Scope and Constraints

- **Order Types:** Limit orders, market orders, and cancellations.
- **Matching Rules:** Better price executes first; at the same price level, earlier timestamp executes first (FIFO price-time priority). Partial fills leave remaining limit quantity resting in the book.
- **Exclusions:** Real network brokerage connectivity is out of scope; the engine runs in deterministic simulation sessions.

## Prerequisites

- Runtime and test runner matching the team's chosen language setup (see [`../README.md`](../README.md) and [`../requirements.txt`](../requirements.txt)).

## First Run

No exchange executable is merged on `main` yet. From the **repository root**, verify the baseline repository tests:

```bash
python -m unittest discover -s tests -v
```

## Troubleshooting

- **Build/test failures after adding compiled components:** Ensure any compiled build outputs are excluded in [`../.gitignore`](../.gitignore) and added to CI in [`../.github/workflows/ci.yml`](../.github/workflows/ci.yml).

## Verification

See [the validation plan](../VALIDATION.md) for exchange validation checks (`W2-*`) and validator sign-off requirements.
