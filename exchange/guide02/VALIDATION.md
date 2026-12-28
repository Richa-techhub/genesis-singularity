# Validation log
Validator: Member A (@nishtha1111) | Date: 2026-12-27 | Commit: edc4d7395c5f2796dbb097e131e1427990e39540
Language and version: Windows / Python 3.14.7   Run command: `python order_book.py` (from `exchange/guide02/` for main case); `python ../../order_book.py` (from each folder under `exchange/guide02/tests/`)

Write your prediction BEFORE you run each case.

| Case | My prediction | What the program printed | Pass/Fail |
|------|---------------|--------------------------|-----------|
| Ten events (main folder) | Expected 14-line reference trace | Exact 14-line match | PASS |
| tests/empty | `EXPIRE J 3` | `EXPIRE J 3` | PASS |
| tests/no_cross | `REST A 103 5`<br>`REST B 102 2`<br>`OPEN A S 103 5`<br>`OPEN B B 102 2` | Exact match | PASS |
| tests/fifo | `FILL C Z 100 2`<br>`FILL D Z 100 1`<br>`FILL D A 100 1` | Exact match | PASS |
| tests/levels | `FILL C B 100 1`<br>`REST C 99 2`<br>`OPEN A B 98 3`<br>`OPEN C S 99 2` | Exact match | PASS |
| tests/cancel | `CANCEL K 4`<br>`REJECT K`<br>`REJECT Q`<br>`REJECT K` | Exact match | PASS |
| tests/sweep | `FILL C A 100 1`<br>`FILL C B 103 2`<br>`EXPIRE C 1` | Exact match | PASS |
| tests/my_test (written by us) | `FILL A3 A1 100 5`<br>`FILL A3 A2 100 1`<br>`REJECT A1`<br>`CANCEL A2 2` | Exact match | PASS |

All eight cases completed with exit code 0 and matched their expected/reference outputs.

Problems found, the fix commit, and the rerun: None during the eight test runs.
Not checked yet:
- These tests were run on `edc4d7395c5f2796dbb097e131e1427990e39540`, not rerun on the documentation-only commit `49858aa`.
- The exact 14-line main-case trace was not retained in validator notes; only its exact-match result was recorded.
- The latest required CI run is still pending the sync with `main` (after PR #3 is merged).
Signed: @nishtha1111

---

## Post-merge rerun on merged `main` (2026-12-28)

- **Validator:** Member A (`@nishtha1111`)
- **Date:** `2026-12-28`
- **Commit:** `bb62d9d44dda02803aad6e8648d6cf41f736f886` (`bb62d9d`, detached `HEAD` — merge commit for PR #7; `origin/main` had subsequently advanced to `94dab06` via PR #6)
- **Environment:** Windows / `Python 3.14.7` via `py` launcher (`C:\Users\Nishtha patel\AppData\Local\Programs\Python\Launcher\py.exe`)
- **Command (from repository root):**
  ```powershell
  $ob = (Resolve-Path "exchange/guide02/order_book.py").Path
  py $ob "exchange/guide02/orders.txt"
  foreach ($t in "empty","no_cross","fifo","levels","cancel","sweep","my_test") {
      py $ob "exchange/guide02/tests/$t/orders.txt"
  }
  ```

All 8 cases exited with code `0` and matched their independently hand-traced expected outputs verbatim (including all `REST` lines and the full 14-line main trace):

| Case | Exit | Expected vs. Observed | Status |
|------|------|-----------------------|--------|
| Ten events (`exchange/guide02/orders.txt`) | `0` | Exact 14-line match (verbatim output below) | PASS |
| `tests/empty` | `0` | `EXPIRE J 3` | PASS |
| `tests/no_cross` | `0` | `REST A 103 5`<br>`REST B 102 2`<br>`OPEN A S 103 5`<br>`OPEN B B 102 2` | PASS |
| `tests/fifo` | `0` | `REST Z 100 3`<br>`REST A 100 1`<br>`FILL C Z 100 2`<br>`FILL D Z 100 1`<br>`FILL D A 100 1` | PASS |
| `tests/levels` | `0` | `REST A 98 3`<br>`REST B 100 1`<br>`FILL C B 100 1`<br>`REST C 99 2`<br>`OPEN A B 98 3`<br>`OPEN C S 99 2` | PASS |
| `tests/cancel` | `0` | `REST K 95 4`<br>`CANCEL K 4`<br>`REJECT K`<br>`REJECT Q`<br>`REJECT K` | PASS |
| `tests/sweep` | `0` | `REST A 100 1`<br>`REST B 103 2`<br>`FILL C A 100 1`<br>`FILL C B 103 2`<br>`EXPIRE C 1` | PASS |
| `tests/my_test` | `0` | `REST A1 100 5`<br>`REST A2 100 3`<br>`FILL A3 A1 100 5`<br>`FILL A3 A2 100 1`<br>`REJECT A1`<br>`CANCEL A2 2` | PASS |

### Verbatim 14-line main-case output (`exchange/guide02/orders.txt`)

```text
REST A 102 4
REST B 101 3
REST C 101 5
REST D 99 6
FILL E B 101 3
FILL E C 101 3
CANCEL C 2
FILL F A 102 4
EXPIRE F 2
REST G 99 2
FILL H D 99 6
FILL H G 99 1
REJECT D
OPEN G B 99 1
```

**Problems found:** None.
**Signed:** `@nishtha1111` (2026-12-28)
