"""
test_concurrency.py - checks that the server serves several clients at once.

Run the server first, then:  python3 test_concurrency.py
"""
import socket
import threading
import time

HOST = "127.0.0.1"
PORT = 5000
NUM_CLIENTS = 5

all_connected = threading.Barrier(NUM_CLIENTS)
results = []
results_lock = threading.Lock()


def request(sock, message):
    """Send one message and read one reply line."""
    sock.sendall((message + "\n").encode("utf-8"))
    buffer = b""
    while b"\n" not in buffer:
        data = sock.recv(1024)
        if not data:
            raise ConnectionError("server closed the connection")
        buffer += data
    return buffer.split(b"\n", 1)[0].decode("utf-8")


def client(i):
    try:
        with socket.create_connection((HOST, PORT), timeout=5) as sock:
            all_connected.wait(timeout=5)   # wait until all clients are connected
            reply = request(sock, "GET_RESULTS|poll_id=101")
            ok = reply.startswith("RESPONSE|status=success")
            all_connected.wait(timeout=5)   # nobody disconnects until all have replies
        with results_lock:
            results.append((i, ok, reply))
    except Exception as e:
        with results_lock:
            results.append((i, False, repr(e)))


def main():
    # A client that connects and sends half a message, then goes quiet.
    # If the server weren't concurrent, it would be stuck waiting on this one.
    stuck = socket.create_connection((HOST, PORT))
    stuck.sendall(b"GET_RESU")

    start = time.perf_counter()
    threads = [threading.Thread(target=client, args=(i,)) for i in range(NUM_CLIENTS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.perf_counter() - start
    stuck.close()

    for i, ok, reply in sorted(results):
        print(f"client {i}: {'OK  ' if ok else 'FAIL'} {reply}")
    passed = len(results) == NUM_CLIENTS and all(ok for _, ok, _ in results)
    print(f"\n{NUM_CLIENTS} clients connected at once, plus 1 stalled client, in {elapsed:.3f}s")
    print("PASS" if passed else "FAIL")


if __name__ == "__main__":
    main()