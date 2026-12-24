# Genesis 2.0 — Singularity

Quantitative trading system built from scratch for the Genesis 2.0 Singularity track. The project consists of two halves: an NSE daily data pipeline, look-ahead-free backtesting engine, and strategy research note (Research Half), plus a limit order book, matching engine, and market-making bot (Execution Half).

> **Current Scope (Week 0):** Repository governance, documentation, baseline structure tests, and CI configuration are prepared on `chore/week0-governance`. PR #1 has merged [`TEAM.md`](./TEAM.md) and initial `data/` pipeline scripts onto `main` (Week 1 corporate-action adjustments, Section 9 sanity-check logging, and Member A validation remain pending), while `backtester/`, `exchange/`, `bots/`, and `research/` remain Week 0 scaffolds.

## Repository Structure

| Folder | Component | Builder | Validator (`CODEOWNERS`) | Documentation |
|---|---|---|---|---|
| `data/` | NSE daily data pipeline | Member B (`@Richa-techhub`) | Member A (`@nishtha1111`) | [Data README](./data/README.md) |
| `backtester/` | Look-ahead-free backtesting engine | Member B (`@Richa-techhub`) | Member C (`@Vansu18`) | [Backtester README](./backtester/README.md) |
| `exchange/` | Limit order book and matching engine | Member C (`@Vansu18`) | Member A (`@nishtha1111`) | [Exchange README](./exchange/README.md) |
| `bots/` | Market-making trading bot | Member C (`@Vansu18`) | Member B (`@Richa-techhub`) | [Bots README](./bots/README.md) |
| `research/` | Alphas, strategy, and research note | Member A (`@nishtha1111`) | Member C (`@Vansu18`) | [Research README](./research/README.md) |
| `tests/` | Automated unit and baseline tests | All members | Cross-validators | [Validation Plan](./VALIDATION.md) |

## Prerequisites

1. **Git** with `user.name` and verified GitHub `user.email` configured locally.
2. **Python 3.11+** (baseline checks verified on Python 3.13.17).
3. **Python packages** listed in [`requirements.txt`](./requirements.txt) (needed for `pytest` and upcoming Week 1+ data/analysis scripts).
4. **Environment configuration:** Never commit real credentials, API keys, or raw datasets. Store any local environment variables in `.env` (already excluded by [`.gitignore`](./.gitignore)).

To install Python dependencies into an active virtual environment:

```bash
python -m venv .venv
pip install -r requirements.txt
```

## First Run

Run the baseline Week 0 repository and governance tests from the **repository root**:

```bash
python -m unittest discover -s tests -v
```

If `pytest` is installed (used by CI in [`.github/workflows/ci.yml`](./.github/workflows/ci.yml)):

```bash
pytest -v
```

Expected output: all baseline Week 0 structure, governance, `.gitignore`, `CODEOWNERS`, and Markdown relative-link checks pass (`OK` / `passed`) with exit code `0`. Running these tests does not modify repository files or write output datasets.

## Development Workflow

- Never commit directly to `main`.
- Cut one branch per task from updated `main` using `component/task` naming (for example, `data/split-adjust`).
- Commit small, descriptive changes from your own verified GitHub identity.
- Open a pull request using [`.github/pull_request_template.md`](./.github/pull_request_template.md) and request the component's validator (auto-requested via [`.github/CODEOWNERS`](./.github/CODEOWNERS)).
- Merge using a **merge commit** (never squash) after CI passes and the validator approves.

## Troubleshooting

- **`No module named pytest`:** Install dependencies with `pip install -r requirements.txt`, or run the standard-library command `python -m unittest discover -s tests -v` from the repository root.
- **Tests fail with missing file or path errors:** Confirm your terminal working directory is the repository root (`genesis-singularity/`) before running the test command.
- **GitHub ruleset enforcement:** This repository is public, so the Protect main GitHub Ruleset is enforced (note: GitHub Rulesets on private repositories require GitHub Pro, included in the GitHub Student Developer Pack).

## Verification and Support

- See [team members and responsibilities](./TEAM.md).
- See [the validation plan and test record](./VALIDATION.md) for acceptance criteria, reproduction commands, and known limits.
- Report bugs or audit findings as GitHub Issues (one issue per problem) and reference them in fix PRs with `Fixes #<issue-number>`. Include the exact command run, Python version, OS, and terminal output (without secrets or private data).
