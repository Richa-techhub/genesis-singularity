# Exchange Design (`exchange/week2_tcp/`)

**Owner (Builder):** Vanshika Shah (`@Vansu18`) | **Validator (`CODEOWNERS`):** Nishtha Patel (`@nishtha1111`) | **Branch:** `week2/guide02-tcp-exchange`
**Engine Language & Version:** Python 3.14.3 (stdlib only) — TCP server (`exchange.py`) wrapping `reference/book.py`

## One Request, Start to Finish
1. Client sends a single newline-delimited JSON request over TCP (`127.0.0.1:8765`).
2. `exchange.py` parses JSON and validates the request (`type`, `side`, `quantity`, `price`, or cancel ownership).
3. Invalid requests immediately receive `{"type": "ack", "ok": false, "error": "..."}` with no state change.
4. Valid requests append to the server's in-memory order history, write `orders.txt` to a temporary directory, and invoke the matching engine subprocess (`reference/book.py` by default, or any Week 1 compatible engine).
5. Server parses engine stdout (`REST`, `FILL`, `EXPIRE`, `CANCEL`, `REJECT`, `OPEN`).
6. Server sends `ack` to the sender, broadcasts each `fill` to all connected clients, and broadcasts `book_update` (best bid and best ask) to all connected clients when the top of book changes.

## IDs and Owners
- Order IDs are monotonically increasing integers (`1, 2, 3, ...`) assigned by `exchange.py`.
- Each accepted order ID is mapped to the TCP connection object that submitted it.
- Cancel requests (`X`) succeed only if the requesting connection owns that order ID and the order is still open.

## Matching Rules
- **Price-time (FIFO) priority:** Best price matches first; ties break by earliest arrival order.
- **Fill price:** Trades execute at the **resting** order's price.
- **Partial fills:** Remaining quantity stays resting in the book (for limit orders) or expires immediately (for market orders, reported via `expired` in `ack`).

## What Gets Rejected
- Malformed JSON (`Expecting value...`)
- Invalid side, non-positive/bad quantity, or bad price (`bad quantity`, etc.)
- Unknown order ID or cancel from a non-owner connection (`unknown or foreign order`)
- Cancelling an order that is already filled, expired, or cancelled (`order no longer open`)
- Rejected requests return `{"type": "ack", "ok": false, "error": "<reason>"}` strictly to the sender.

## Who Receives What
1. **`ack`** -> Sender only (sent first, including assigned `order_id` and `expired` count on accept).
2. **`fill`** -> Broadcast to all connected clients (one message per trade, in execution order).
3. **`book_update`** -> Broadcast to all connected clients (best bid `[price, qty]` or `null`, best ask `[price, qty]` or `null`).

## Disconnect and Restart
- **Client disconnect:** Resting orders remain live in the book (other clients can still match against them).
- **Server restart:** State is strictly in-memory; stopping `exchange.py` (`Ctrl+C`) clears all orders and resets IDs to `1`.

## Changes from the Lab
- Added repo-ready documentation (`DESIGN.md`, updated `VALIDATION.md` with Builder/Validator roles matching `CODEOWNERS`).
- `exchange.py`, `client.py`, `verify.py`, and `reference/` are preserved unchanged from the Week 2 Guide 02 package so `verify.py` runs out of the box.
