# Guide 02 — Limit Order Book Design

## Data Structure
The resting order book is stored as a single Python list of `Order` dataclass instances (`order_id`, `side`, `price`, `qty`) kept in arrival order. A `seen` set tracks all submitted order IDs to prevent reuse.

## Why This Structure
For the Week 1 lab scale, a flat list with an explicit scan keeps the logic simple, readable, and easy to audit for price-time priority bugs before optimizing with heaps or price-level deques in later weeks.

## Matching & Tie-Breaking Rules
- Incoming orders match against the opposite side.
- **Price priority:** Lowest ask wins for incoming buys; highest bid wins for incoming sells.
- **Time priority:** When prices are equal, only a strictly better price replaces the current best pick, so the earliest arriving order wins ties.
- **Execution price:** Trades execute at the resting (maker) order's price.
- **Partial fills:** A partially filled resting order stays in place in the list, preserving its time priority.
- **Leftovers:** Unfilled limit order quantity rests in the book (`REST`); unfilled market order quantity expires (`EXPIRE`).

## Cancellations & ID Rules
- `X <id>` removes the resting order if present and emits `CANCEL <id> <remaining_qty>`.
- Cancelling an unknown, already-filled, or already-cancelled ID emits `REJECT <id>`.
- Order IDs cannot be reused (`seen` set check).

## Known Limitations / Future Work
- Linear scan matching is $O(n)$ per fill; later weeks can upgrade to price-level queues if needed for speed.
- No self-trade prevention, stop orders, or tick-size validation yet.