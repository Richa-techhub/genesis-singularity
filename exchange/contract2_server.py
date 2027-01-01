import asyncio
import json
import sys
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

MAX_LINE_BYTES = 4096
VALID_TICKS = {1, 5, 10}


def is_strict_int(val) -> bool:
    """True only for JSON integers (rejects bool, float, str)."""
    return isinstance(val, int) and not isinstance(val, bool)


@dataclass
class Order:
    order_id: int
    owner: int  # connection id
    side: str   # "buy" or "sell"
    price: Optional[int]  # paise for limit, None for market
    remaining: int
    status: str = "open"  # "open", "filled", "cancelled"


class MatchingEngine:
    def __init__(self) -> None:
        self.tick: int = 1
        self.reset(tick=1)

    def reset(self, tick: Optional[int] = None) -> None:
        if tick is not None:
            self.tick = tick
        self.bids: Dict[int, deque[Order]] = {}  # price -> FIFO queue
        self.asks: Dict[int, deque[Order]] = {}  # price -> FIFO queue
        self.orders: Dict[int, Order] = {}
        self.used_client_ids: Dict[int, set[str]] = {}  # conn_id -> set of client_ids
        self.next_order_id: int = 1
        self.next_trade_id: int = 1
        self.seq: int = 0
        self.last_trade: Optional[int] = None

    def _top_levels(self, book: Dict[int, deque[Order]], descending: bool) -> List[List[int]]:
        prices = sorted(book.keys(), reverse=descending)
        levels: List[List[int]] = []
        for p in prices:
            total = sum(o.remaining for o in book[p] if o.status == "open" and o.remaining > 0)
            if total > 0:
                levels.append([p, total])
            if len(levels) == 5:
                break
        return levels

    def book_update(self, increment_seq: bool = True) -> dict:
        if increment_seq:
            self.seq += 1
        return {
            "type": "book_update",
            "seq": self.seq,
            "bids": self._top_levels(self.bids, descending=True),
            "asks": self._top_levels(self.asks, descending=False),
            "last_trade": self.last_trade,
        }

    def _match(self, incoming: Order) -> Tuple[List[Tuple[int, dict]], Optional[dict]]:
        """Matches incoming order against resting book. Returns (fills_to_send, cancelled_msg)."""
        fills: List[Tuple[int, dict]] = []
        opp_book = self.asks if incoming.side == "buy" else self.bids

        while incoming.remaining > 0 and opp_book:
            best_price = min(opp_book.keys()) if incoming.side == "buy" else max(opp_book.keys())

            if incoming.price is not None:
                if incoming.side == "buy" and best_price > incoming.price:
                    break
                if incoming.side == "sell" and best_price < incoming.price:
                    break

            queue = opp_book[best_price]
            while queue and incoming.remaining > 0:
                resting = queue[0]
                if resting.status != "open" or resting.remaining <= 0:
                    queue.popleft()
                    continue

                qty = min(incoming.remaining, resting.remaining)
                trade_id = self.next_trade_id
                self.next_trade_id += 1
                trade_price = resting.price  # trade at resting order's price

                incoming.remaining -= qty
                resting.remaining -= qty
                self.last_trade = trade_price

                if resting.remaining == 0:
                    resting.status = "filled"
                    queue.popleft()

                # Spec §5: incoming order's fill first, then resting order's
                fills.append((
                    incoming.owner,
                    {
                        "type": "fill",
                        "order_id": incoming.order_id,
                        "trade_id": trade_id,
                        "side": incoming.side,
                        "price": trade_price,
                        "qty": qty,
                        "remaining": incoming.remaining,
                    },
                ))
                fills.append((
                    resting.owner,
                    {
                        "type": "fill",
                        "order_id": resting.order_id,
                        "trade_id": trade_id,
                        "side": resting.side,
                        "price": trade_price,
                        "qty": qty,
                        "remaining": resting.remaining,
                    },
                ))

            if not queue:
                del opp_book[best_price]

        cancelled_msg: Optional[dict] = None
        if incoming.remaining == 0:
            incoming.status = "filled"
        elif incoming.price is None:
            # Market order leftover is discarded
            leftover = incoming.remaining
            incoming.remaining = 0
            incoming.status = "cancelled"
            cancelled_msg = {
                "type": "cancelled",
                "order_id": incoming.order_id,
                "remaining": leftover,
                "reason": "market_unfilled",
            }
        else:
            # Rest remaining limit order in book
            own_book = self.bids if incoming.side == "buy" else self.asks
            own_book.setdefault(incoming.price, deque()).append(incoming)

        return fills, cancelled_msg

    def process_line(self, conn_id: int, raw: bytes) -> Tuple[List[Tuple[int, dict]], dict]:
        """
        Handles one raw TCP line atomically.
        Returns (directed_messages, broadcast_book_update).
        """
        directed: List[Tuple[int, dict]] = []

        # Transport checks (§8)
        if (
            not raw
            or len(raw) > MAX_LINE_BYTES
            or raw.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM
        ):
            directed.append((conn_id, {"type": "error", "reason": "malformed"}))
            return directed, self.book_update(increment_seq=True)

        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            directed.append((conn_id, {"type": "error", "reason": "malformed"}))
            return directed, self.book_update(increment_seq=True)

        if text.endswith("\n"):
            text = text[:-1]
        if text == "" or "\n" in text:
            directed.append((conn_id, {"type": "error", "reason": "malformed"}))
            return directed, self.book_update(increment_seq=True)

        try:
            msg = json.loads(text)
        except json.JSONDecodeError:
            directed.append((conn_id, {"type": "error", "reason": "malformed"}))
            return directed, self.book_update(increment_seq=True)

        if not isinstance(msg, dict):
            directed.append((conn_id, {"type": "error", "reason": "malformed"}))
            return directed, self.book_update(increment_seq=True)

        msg_type = msg.get("type")

        # --- RESET ---
        if msg_type == "reset":
            if "tick" in msg:
                new_tick = msg["tick"]
                if not is_strict_int(new_tick) or new_tick not in VALID_TICKS:
                    directed.append((conn_id, {"type": "error", "reason": "malformed"}))
                    return directed, self.book_update(increment_seq=True)
                self.reset(tick=new_tick)
            else:
                self.reset(tick=None)
            return [], self.book_update(increment_seq=False)  # seq is 0

        # --- NEW ORDER ---
        if msg_type == "new_order":
            client_id = msg.get("client_id")
            if not isinstance(client_id, str) or not (1 <= len(client_id) <= 32):
                directed.append((conn_id, {"type": "error", "reason": "malformed"}))
                return directed, self.book_update(increment_seq=True)

            order_type = msg.get("order_type", "limit")
            if order_type not in ("limit", "market"):
                directed.append((conn_id, {"type": "error", "reason": "malformed"}))
                return directed, self.book_update(increment_seq=True)

            # Rejection priority order (§7)
            used = self.used_client_ids.setdefault(conn_id, set())

            side = msg.get("side")
            if side not in ("buy", "sell"):
                used.add(client_id)
                directed.append((conn_id, {
                    "type": "ack", "for": "new_order", "client_id": client_id,
                    "status": "rejected", "reason": "bad_side",
                }))
                return directed, self.book_update(increment_seq=True)

            qty = msg.get("qty")
            if not is_strict_int(qty) or qty < 1:
                used.add(client_id)
                directed.append((conn_id, {
                    "type": "ack", "for": "new_order", "client_id": client_id,
                    "status": "rejected", "reason": "bad_qty",
                }))
                return directed, self.book_update(increment_seq=True)

            price: Optional[int] = None
            if order_type == "limit":
                price = msg.get("price")
                if not is_strict_int(price) or price <= 0:
                    used.add(client_id)
                    directed.append((conn_id, {
                        "type": "ack", "for": "new_order", "client_id": client_id,
                        "status": "rejected", "reason": "bad_price",
                    }))
                    return directed, self.book_update(increment_seq=True)
                if price % self.tick != 0:
                    used.add(client_id)
                    directed.append((conn_id, {
                        "type": "ack", "for": "new_order", "client_id": client_id,
                        "status": "rejected", "reason": "off_tick",
                    }))
                    return directed, self.book_update(increment_seq=True)

            if client_id in used:
                directed.append((conn_id, {
                    "type": "ack", "for": "new_order", "client_id": client_id,
                    "status": "rejected", "reason": "duplicate_client_id",
                }))
                return directed, self.book_update(increment_seq=True)

            # Accepted
            used.add(client_id)
            order_id = self.next_order_id
            self.next_order_id += 1
            order = Order(order_id=order_id, owner=conn_id, side=side, price=price, remaining=qty)
            self.orders[order_id] = order

            directed.append((conn_id, {
                "type": "ack", "for": "new_order", "client_id": client_id,
                "order_id": order_id, "status": "accepted",
            }))

            fills, cancelled_msg = self._match(order)
            directed.extend(fills)
            if cancelled_msg is not None:
                directed.append((conn_id, cancelled_msg))

            return directed, self.book_update(increment_seq=True)

        # --- CANCEL ---
        if msg_type == "cancel":
            order_id = msg.get("order_id")
            if not is_strict_int(order_id):
                directed.append((conn_id, {"type": "error", "reason": "malformed"}))
                return directed, self.book_update(increment_seq=True)

            order = self.orders.get(order_id)
            if order is None:
                directed.append((conn_id, {
                    "type": "ack", "for": "cancel", "order_id": order_id,
                    "status": "rejected", "reason": "unknown_order",
                }))
                return directed, self.book_update(increment_seq=True)

            if order.status == "filled":
                directed.append((conn_id, {
                    "type": "ack", "for": "cancel", "order_id": order_id,
                    "status": "rejected", "reason": "already_filled",
                }))
                return directed, self.book_update(increment_seq=True)

            if order.status == "cancelled":
                directed.append((conn_id, {
                    "type": "ack", "for": "cancel", "order_id": order_id,
                    "status": "rejected", "reason": "already_cancelled",
                }))
                return directed, self.book_update(increment_seq=True)

            if order.owner != conn_id:
                directed.append((conn_id, {
                    "type": "ack", "for": "cancel", "order_id": order_id,
                    "status": "rejected", "reason": "not_owner",
                }))
                return directed, self.book_update(increment_seq=True)

            # Perform cancel
            remaining = order.remaining
            order.remaining = 0
            order.status = "cancelled"
            book = self.bids if order.side == "buy" else self.asks
            if order.price in book:
                try:
                    book[order.price].remove(order)
                except ValueError:
                    pass
                if not book[order.price]:
                    del book[order.price]

            directed.append((conn_id, {
                "type": "ack", "for": "cancel", "order_id": order_id,
                "status": "cancelled", "remaining": remaining,
            }))
            return directed, self.book_update(increment_seq=True)

        # Unknown or disallowed message type
        directed.append((conn_id, {"type": "error", "reason": "malformed"}))
        return directed, self.book_update(increment_seq=True)


class ExchangeServer:
    def __init__(self) -> None:
        self.engine = MatchingEngine()
        self.clients: Dict[int, asyncio.StreamWriter] = {}
        self.next_conn_id: int = 0
        self.lock = asyncio.Lock()

    async def _send(self, writer: asyncio.StreamWriter, payload: dict) -> None:
        data = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
        writer.write(data)
        await writer.drain()

    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        conn_id = self.next_conn_id
        self.next_conn_id += 1
        self.clients[conn_id] = writer

        try:
            while True:
                raw = await reader.readline()
                if not raw:
                    break
                if not raw.endswith(b"\n"):
                    break  # incomplete line on disconnect

                async with self.lock:
                    directed, bcast = self.engine.process_line(conn_id, raw)

                    # Send directed messages in order
                    for target_id, payload in directed:
                        target_writer = self.clients.get(target_id)
                        if target_writer is not None and not target_writer.is_closing():
                            try:
                                await self._send(target_writer, payload)
                            except (ConnectionResetError, BrokenPipeError):
                                pass

                    # Broadcast book_update to every connected client
                    for target_id, target_writer in list(self.clients.items()):
                        if not target_writer.is_closing():
                            try:
                                await self._send(target_writer, bcast)
                            except (ConnectionResetError, BrokenPipeError):
                                pass
        except (ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError):
            pass
        finally:
            self.clients.pop(conn_id, None)
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass


async def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python contract2_server.py <port>", file=sys.stderr)
        sys.exit(1)

    port = int(sys.argv[1])
    srv = ExchangeServer()
    server = await asyncio.start_server(srv.handle_client, "127.0.0.1", port, backlog=64)
    print(f"Contract 2 exchange listening on 127.0.0.1:{port}", file=sys.stderr, flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())