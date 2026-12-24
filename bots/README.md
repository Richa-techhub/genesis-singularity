# Market-Making Bots (`bots/`)

Implements automated market-making bots that quote two-sided bid/ask prices on the team's exchange against simulated noise traders and informed traders while managing inventory risk.

> **Week 0 Status:** Governance scaffold only. Market-making bot implementation is scheduled for Week 3+.

## Ownership

| Role | Member |
|---|---|
| Builder | Member C (`@Vansu18`) |
| Validator (`CODEOWNERS`) | Member B (`@Richa-techhub`) |

## Planned Scope and Constraints

- **Strategy:** Maintain two-sided quotes (bid and ask), earn the spread from noise flow, and skew quotes to control inventory and adverse selection.
- **Risk Limit:** Inventory `q` is capped at ±100 units (long or short); exceeding the cap freezes the bot for the simulated session.

## Prerequisites

- Python 3.11+ and dependencies in [`../requirements.txt`](../requirements.txt) (plus the matching engine in `../exchange/` once implemented).

## First Run

No bot executable is merged on `main` yet. From the **repository root**, verify the baseline repository tests:

```bash
python -m unittest discover -s tests -v
```

## Troubleshooting

- **Bot tests fail on missing exchange module:** Ensure `../exchange/` interfaces are merged and run commands from the repository root.

## Verification

See [the validation plan](../VALIDATION.md) for market-making bot validation checks (`W3-*`) and validator sign-off requirements.
