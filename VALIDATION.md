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
- **CI evidence:** [CI run 50892819984](https://github.com/Richa-techhub/genesis-singularity/actions/runs/50892819984) on `1e82c19` (passed); [CI run 50254445110](https://github.com/Richa-techhub/genesis-singularity/actions/runs/50254445110) on `868c0e4` (passed, preserved)

## Reproduce

From the repository root, run the baseline Week 0 checks:

```bash
python -m unittest discover -s tests -v
```

With `pytest` installed (as run in GitHub Actions CI):

```bash
pytest -v
```

## Results

### Week 0 — Repository Governance and Baseline Checks

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W0-01` | Baseline structure, CODEOWNERS, PR template, `.gitignore`, and Markdown link tests (`tests/test_week0_governance.py`) | Exit code `0`, all test cases pass | Builder (`@Richa-techhub`, `2026-12-21`, commit `868c0e4`, Windows `10.0.26300`, Python `3.13.17`): 7 passed, 0 failed. Validator (`@nishtha1111`, `2026-12-24`, branch `chore/week0-governance`, commit `1e82c19`, Windows 11 `10.0.26300` AMD64, Python `3.14.7`, clean tree before/after): `python -m unittest discover -s tests -v` — 7 tests passed, 0 failed (`0.013s`, exit code `0`). | `Pass` |
| `W0-02` | GitHub Actions CI workflow on PR to `main` | Workflow passes `pytest -v` on PR | [CI run 50892819984](https://github.com/Richa-techhub/genesis-singularity/actions/runs/50892819984) on `1e82c19` (passed); [CI run 50254445110](https://github.com/Richa-techhub/genesis-singularity/actions/runs/50254445110) on `868c0e4` (passed, preserved) | `Pass` |
| `W0-03` | GitHub `Protect main` ruleset active & enforced | PR + 1 approval + block force push + required CI check enforced | Active ruleset `Protect main` (ID `29565290`) on public repo: PR required with 1 approval, stale reviews dismissed, last-push approval required, review threads must be resolved, merge commits only, force pushes and branch deletion restricted, required status check `CI / test (pull_request)`. Caveats: `require_code_owner_review` is `false`, `strict_required_status_checks_policy` is `false`, required check context vs actual test check-run name still needs GitHub UI confirmation, and legacy branch-protection endpoint returned HTTP 401. | `Partial` |
| `W0-04` | Every team member (`@Richa-techhub`, `@nishtha1111`, `@Vansu18`) merges one real PR to `main` | 3 merged PRs via merge commit | - | `Not run` |

### Week 1 — Data Pipeline (`data/`, Validator: Member A `@nishtha1111`)

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W1-01` | Universe coverage >= 50 NSE stocks across large/mid/small caps (~5 years) | >= 50 stocks, ~5 years daily coverage | - | `Not run` |
| `W1-02` | Split and bonus adjustments + one event worked by hand | Adjusted price matches hand calculation; normal ex-date return | - | `Not run` |
| `W1-03` | Section 9 sanity checks (`>0` prices, `low <= open,close <= high`, uniqueness, trading days, ±20% flag log, second-source check) | All checks executed and every flag logged | - | `Not run` |
| `W1-04` | Clean export in Contract 1 schema (`date,ticker,open,high,low,close,volume`) and clean-clone rebuild from `data/README.md` | Exact 7-column schema, rebuildable without manual edits | - | `Not run` |

### Week 2 — Backtesting Engine (`backtester/`, Validator: Member C `@Vansu18`)

| ID | Check | Expected | Observed | Status |
|---|---|---|---|---|
| `W2-01` | Signal execution and look-ahead trap prevention (decide day `t`, fill day `t + 1` open) | Passes causal execution and look-ahead unit tests | - | `Not run` |
| `W2-02` | Transaction cost (`0.001 × value traded` per side), cash/position accounting, and reproducibility | Exact match to hand-worked portfolio calculation | - | `Not run` |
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

- **Public repository ruleset status and caveats:** Repository visibility is public and the `Protect main` ruleset (ID `29565290`) is active with PR + 1 approval, dismissed stale reviews, last-push approval, resolved review threads, merge commits only, restricted force pushes/deletions, and required check `CI / test (pull_request)`. Remaining caveats: `require_code_owner_review` is `false`, `strict_required_status_checks_policy` is `false`, the required check context versus actual test check-run name still needs GitHub UI confirmation, and the legacy branch-protection endpoint returned HTTP 401.
- **Pending Week 0 / Week 1 items:** PR #1 merged `TEAM.md` and initial `data/` scripts (`select_universe.py`, `download_bhavcopy.py`, `process_bhavcopy.py`) plus `data/reference/*.csv` onto `main`, and PR #2 merged `CODEOWNERS`; PR #3 (`chore/week0-governance`) and Member A's unmerged branch (`member-a/research`) remain pending on `main`, and Week 1 corporate-action adjustments, Section 9 check logs, and Member A (`@nishtha1111`) validation sign-off remain pending.
- **Component scope:** Week 1–4 functional test cases remain `Not run` until their respective feature PRs are opened.
