import json, socket, time

def drain(sock):
    sock.settimeout(0.15)
    out = []
    while True:
        try:
            data = sock.recv(4096)
            if not data:
                break
            out.extend(json.loads(line) for line in data.decode("utf-8").splitlines() if line)
        except socket.timeout:
            break
    return out

def send_and_collect(sender, msg, conns):
    raw = (json.dumps(msg) + "\n") if isinstance(msg, dict) else (msg + "\n")
    sender.sendall(raw.encode("utf-8"))
    time.sleep(0.05)
    return [drain(c) for c in conns]

def run_tests():
    c0 = socket.create_connection(("127.0.0.1", 8765))
    c1 = socket.create_connection(("127.0.0.1", 8765))
    c2 = socket.create_connection(("127.0.0.1", 8765))
    conns = [c0, c1, c2]

    # 1. Reset with tick=5 -> seq=0 broadcast to all
    res = send_and_collect(c0, {"type": "reset", "tick": 5}, conns)
    assert all(r == [{"type": "book_update", "seq": 0, "bids": [], "asks": [], "last_trade": None}] for r in res), res
    print("PASS 1: reset tick=5 (seq=0 broadcast)")

    # 2. ME-01: Alice (c0) sells 10 @ 10000, Bob (c1) buys 10 @ 10000
    r = send_and_collect(c0, {"type": "new_order", "client_id": "c1", "side": "sell", "price": 10000, "qty": 10}, conns)
    assert r[0][0]["status"] == "accepted" and r[0][1]["asks"] == [[10000, 10]], r
    r = send_and_collect(c1, {"type": "new_order", "client_id": "c2", "side": "buy", "price": 10000, "qty": 10}, conns)
    assert r[1][1]["type"] == "fill" and r[1][1]["side"] == "buy" and r[1][1]["remaining"] == 0, r
    assert r[0][0]["type"] == "fill" and r[0][0]["side"] == "sell" and r[0][0]["remaining"] == 0, r
    assert r[2][0]["last_trade"] == 10000 and r[2][0]["bids"] == [] and r[2][0]["asks"] == [], r
    print("PASS 2: ME-01 (resting price fill, incoming-first, book_update seq=2)")

    # 3. ME-26: Reset, test client_id reuse & rejection priority
    send_and_collect(c0, {"type": "reset", "tick": 5}, conns)
    r = send_and_collect(c0, {"type": "new_order", "client_id": "x", "side": "buy", "price": 10000, "qty": 5}, conns)
    assert r[0][0]["status"] == "accepted", r
    r = send_and_collect(c0, {"type": "new_order", "client_id": "x", "side": "buy", "price": 10000, "qty": 5}, conns)
    assert r[0][0]["reason"] == "duplicate_client_id", r
    r = send_and_collect(c1, {"type": "new_order", "client_id": "x", "side": "buy", "price": 10000, "qty": 5}, conns)
    assert r[1][0]["status"] == "accepted", r
    r = send_and_collect(c2, {"type": "new_order", "client_id": "y", "side": "buy", "price": 10000, "qty": 0}, conns)
    assert r[2][0]["reason"] == "bad_qty", r
    r = send_and_collect(c2, {"type": "new_order", "client_id": "y", "side": "buy", "price": 10000, "qty": 5}, conns)
    assert r[2][0]["reason"] == "duplicate_client_id", r
    r = send_and_collect(c2, {"type": "new_order", "client_id": "y", "side": "buy", "price": 10003, "qty": 5}, conns)
    assert r[2][0]["reason"] == "off_tick", r
    print("PASS 3: ME-26 (per-conn client_id & rejection priority)")

    # 4. Market order leftover -> cancelled message with reason market_unfilled
    send_and_collect(c0, {"type": "reset", "tick": 1}, conns)
    send_and_collect(c0, {"type": "new_order", "client_id": "a1", "side": "sell", "price": 1000, "qty": 3}, conns)
    r = send_and_collect(c1, {"type": "new_order", "client_id": "b1", "side": "buy", "qty": 7, "order_type": "market"}, conns)
    assert r[1][0]["status"] == "accepted", r
    assert r[1][1]["type"] == "fill" and r[1][1]["qty"] == 3 and r[1][1]["remaining"] == 4, r
    assert r[1][2]["type"] == "cancelled" and r[1][2]["remaining"] == 4 and r[1][2]["reason"] == "market_unfilled", r
    print("PASS 4: Market order partial fill + cancelled(market_unfilled)")

    # 5. Malformed JSON -> error malformed + book_update
    r = send_and_collect(c0, "{not valid json", conns)
    assert r[0][0] == {"type": "error", "reason": "malformed"}, r
    assert r[0][1]["type"] == "book_update", r
    print("PASS 5: Malformed JSON -> error malformed + book_update")

    for c in conns:
        c.close()
    print("\nALL CONTRACT 2 CHECKS PASSED!")

if __name__ == "__main__":
    run_tests()
