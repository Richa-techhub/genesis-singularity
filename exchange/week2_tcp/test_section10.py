import json, socket, time

def drain(sock, label):
    sock.settimeout(0.2)
    lines = []
    while True:
        try:
            data = sock.recv(4096)
            if not data:
                break
            lines.extend(data.decode("utf-8").splitlines())
        except socket.timeout:
            break
    for line in lines:
        print(f"    [{label}] {line}")

def main():
    alice = socket.create_connection(("127.0.0.1", 8765))
    bob = socket.create_connection(("127.0.0.1", 8765))

    def step(sender_sock, name, msg):
        print(f"\n>>> {name}: {json.dumps(msg)}")
        sender_sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))
        time.sleep(0.15)
        drain(alice, "Alice")
        drain(bob, "Bob")

    step(alice, "Alice -> Sell 2 @ 100", {"type": "new_order", "side": "sell", "price": 100, "quantity": 2})
    step(alice, "Alice -> Sell 3 @ 102", {"type": "new_order", "side": "sell", "price": 102, "quantity": 3})
    step(bob,   "Bob   -> Buy  4 @ 101", {"type": "new_order", "side": "buy",  "price": 101, "quantity": 4})

    alice.close()
    bob.close()

if __name__ == "__main__":
    main()
