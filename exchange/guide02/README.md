# Order book (Guide 02)

- **Owner:** Vanshika Shah (@Vansu18, Member C)
- **Validator:** Nishtha (@nishtha1111, Member A)
- **Language and version:** Python 3.14.3 (Windows)
- **Run from this folder:** python order_book.py
- **Input:** orders.txt, one row per event (L, M, or X), in arrival order
- **Output:** REST, FILL, EXPIRE, CANCEL, REJECT lines, then OPEN for every order left
- **Limits:** one stock, whole-rupee prices, positive whole-share quantities, well-formed rows only
- **Design:** see DESIGN.md | **Checks:** see VALIDATION.md

## Test cases (8 total)

Run from each folder with python ../../order_book.py (or python order_book.py for the main example) and compare against expected.txt:

1. **Main example** (exchange/guide02/orders.txt) — 10-order trace matching worksheet.csv and expected.txt
2. tests/cancel/ — cancel resting orders
3. tests/empty/ — empty/unfilled book behavior
4. tests/fifo/ — price-time (FIFO) priority matching
5. tests/levels/ — multiple price levels
6. tests/no_cross/ — resting orders that do not cross
7. tests/sweep/ — aggressive order sweeping multiple levels
8. tests/my_test/ — custom test case
