# Week 2 Guide 02 — Validation Report (`exchange/week2_tcp/`)

- **Builder:** Vanshika Shah (`@Vansu18`)
- **Designated Validator (`CODEOWNERS`):** Nishtha Patel (`@nishtha1111`)
- **Date:** 2027-01-02
- **Branch:** `week2/guide02-tcp-exchange`
- **Environment:** Windows, Python 3.14.3

## 1. Builder Verification (Completed)

### 1.1 Automated End-to-End Check (`verify.py`)
- Terminal 1: `python exchange.py`
  - Output: `Ready on 127.0.0.1 port 8765. Engine: ...\exchange\week2_tcp\reference\book.py`
- Terminal 2: `python verify.py`
  - Result: **`PASS | 9 accepted requests, 6 rejected, 5 trades, final bid 99 x 1`**

### 1.2 Pre-Run Predictions (`worksheet.csv`)
| Step | Sender | Action | Ack | Fills | Best Bid | Best Ask | Expired |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Alice | L 1 S 102 4 | ok | none | none | 102x4 | 0 |
| 2 | Alice | L 2 S 101 3 | ok | none | none | 101x3 | 0 |
| 3 | Alice | L 3 S 101 5 | ok | none | none | 101x8 | 0 |
| 4 | Bob | L 4 B 99 6 | ok | none | 99x6 | 101x8 | 0 |
| 5 | Bob | L 5 B 102 6 | ok | 5/2@101x3; 5/3@101x3 | 99x6 | 101x2 | 0 |
| 6 | Alice | cancel 3 | ok | none | 99x6 | 102x4 | 0 |
| 7 | Bob | M 6 B 0 6 | ok | 6/1@102x4 | 99x6 | none | 2 |
| 8 | Bob | L 7 B 99 2 | ok | none | 99x8 | none | 0 |
| 9 | Alice | L 8 S 98 7 | ok | 8/4@99x6; 8/7@99x1 | 99x1 | none | 0 |
| 10 | Bob | cancel 4 | rejected | none | 99x1 | none | 0 |

### 1.3 Manual Client Session & Ownership Check (Alice & Bob)
1. Alice placed sell `102x4`, sell `101x3`, and sell `101x5` -> book reached `bid: null, ask: [101, 8]`.
2. Bob attempted cancel `order_id 3` -> rejected (`"unknown or foreign order"`), book stayed `[101, 8]`.
3. Alice sent cancel `order_id 3` -> accepted (`ok: true, expired: 0`), book dropped to `[101, 3]`.

## 2. Independent Validator Checklist (`@nishtha1111`)
- [ ] Run `python exchange.py` in Terminal 1 and `python verify.py` in Terminal 2; confirm `PASS | 9 accepted requests, 6 rejected, 5 trades, final bid 99 x 1`.
- [ ] Review `DESIGN.md` for accuracy against `exchange.py` behavior.
- [ ] Confirm `W2Guide01/` is excluded from the PR diff.
- [ ] Sign-off status: `PENDING REVIEW`
