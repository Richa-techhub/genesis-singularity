# Week 2, Guide 02: the exchange server

Open terminals inside this W2Guide02 folder. You need Python 3.10 or newer
for the server and the checker. Nothing extra to install. If `python`
doesn't work, use `python3` or `py -3`.

## Terminal 1: start the exchange
Pick ONE engine. Leave the terminal open once it prints Ready.

    Python   python exchange.py
    R        python exchange.py Rscript reference/book.R
    C++      g++ -std=c++17 reference/book.cpp -o bookcpp
             python exchange.py ./bookcpp          (Windows: .\bookcpp.exe)
    Rust     rustc reference/book.rs -o bookrs
             python exchange.py ./bookrs           (Windows: .\bookrs.exe)

The server remembers every order until it stops. Press Ctrl+C and start
it again before every new run.

## Terminal 2: check it
    python verify.py

It prints every message Alice and Bob receive, then one of:

    PASS | 9 accepted requests, 6 rejected, 5 trades, final bid 99 x 1
    FAIL | <the first wrong message and what was expected>

The full correct trace is in expected.txt.

## Play it by hand
Restart the server. Open two more terminals and run `python client.py`
in each, one for Alice and one for Bob. Paste the lines of manual.jsonl
one at a time: Alice sends lines 1, 2, 3, 6, 9 and Bob sends 4, 5, 7, 8, 10.
Wait for the reply before the next line.

## Plug in your Week 1 engine
    python exchange.py python path/to/your_book.py
    python exchange.py ./your_engine

For every request the server writes the whole history to orders.txt in a
temporary folder and runs your engine there. Your engine reads these rows:

    L id B|S price qty       limit order
    M id B|S 0 qty           market order
    X id                     cancel

and prints only these lines to stdout:

    REST id price qty
    FILL incoming resting price qty
    EXPIRE id qty
    CANCEL id qty
    REJECT id
    OPEN id B|S price qty    orders still open at the end

Debug prints go to stderr. Any other line on stdout stops the request, and
Terminal 1 says which line it was. Exit with a non-zero code on an error.

## What this lab leaves out
One made-up stock, whole ticks, whole shares. Only the best bid and best
ask are sent. No accounts, balances, login, saved state or delays. Self-trades
are allowed. A client that disconnects leaves its orders in the book.
The server only listens on your own computer (127.0.0.1, port 8765).

Field names, rejection messages and depth in this lab are for practice.
The submission portal tests its own full version of Contract 2, so check
its test list before you submit.
