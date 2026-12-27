import sys
from dataclasses import dataclass
from typing import List


@dataclass
class Order:
    order_id: str
    side: str   # "B" or "S"
    price: int
    qty: int


def run_orders(path: str) -> List[str]:
    book: List[Order] = []   # kept in arrival order
    seen = set()
    out: List[str] = []

    with open(path, "r", encoding="utf-8-sig") as f:
        for raw_line in f:
            parts = raw_line.strip().split()
            if not parts:
                continue

            kind = parts[0]
            oid = parts[1]

            if kind == "X":
                match_idx = next(
                    (i for i, o in enumerate(book) if o.order_id == oid),
                    None,
                )
                if match_idx is None:
                    out.append(f"REJECT {oid}")
                else:
                    out.append(f"CANCEL {oid} {book[match_idx].qty}")
                    book.pop(match_idx)
                continue

            side = parts[2]
            price = int(parts[3])
            left = int(parts[4])

            if oid in seen:
                out.append(f"REJECT {oid}")
                continue
            seen.add(oid)

            is_buy = side == "B"

            while left > 0:
                best_idx = None
                for i, o in enumerate(book):
                    if o.side == side:
                        continue
                    # Only a strictly better price replaces best, so earliest wins ties
                    if best_idx is None:
                        best_idx = i
                    elif is_buy and o.price < book[best_idx].price:
                        best_idx = i
                    elif not is_buy and o.price > book[best_idx].price:
                        best_idx = i

                if best_idx is None:
                    break

                best = book[best_idx]
                p = best.price
                if kind == "L" and (p > price if is_buy else p < price):
                    break

                size = min(left, best.qty)
                out.append(f"FILL {oid} {best.order_id} {p} {size}")
                left -= size
                best.qty -= size
                if best.qty == 0:
                    book.pop(best_idx)

            if left > 0 and kind == "L":
                book.append(Order(oid, side, price, left))
                out.append(f"REST {oid} {price} {left}")
            elif left > 0:
                out.append(f"EXPIRE {oid} {left}")

    for o in book:
        out.append(f"OPEN {o.order_id} {o.side} {o.price} {o.qty}")

    return out


if __name__ == "__main__":
    orders_path = sys.argv[1] if len(sys.argv) > 1 else "orders.txt"
    for line in run_orders(orders_path):
        print(line)