"""
Experiment 4-1 - Improve the System and Measure the Difference
Sends VOTE requests in a loop. While it's running, kill the server
with Ctrl+C in the server terminal and observe what this client reports.
Then restart the server and run again to verify recovery.

Usage: python3 experiments/exp4_server_failure.py
"""

import socket
import time

HOST = "127.0.0.1"
PORT = 5000
VOTE_MSG = "VOTE|voter_id=expuser|poll_id=101|option_id=1\n"
PAUSE_BETWEEN = 1.0  # seconds between requests - gives time to kill server

NUM_REQUESTS = 20

def ConnectionCheck(host, port, retries=5, delay=2):
    # 1. Try socket.create_connection()
    # 2. If it gets ConnectionRefusedError (server still down), wait 2 seconds and try again
    # 3. After 5 failed attempts, give up
    # 4. If it succeeds, continue the request loop with the new socket
    for attempt in range(1, retries + 1):
        try:
            # attempt to create a new connection
            sock = socket.create_connection((HOST, PORT), timeout=5)
            # if connection is successful then where should I have the socket
            return sock
        except ConnectionRefusedError:
            print(f"  Reconnect attempt {attempt}/{retries} failed. Retrying in {delay}s...")
            # wait before next attempt
            time.sleep(delay)

    print("  Could not reconnect after all attempts.")
    return None


print("Experiment 4 - Server Failure Test")
print(f"Sending one VOTE every {PAUSE_BETWEEN}s. Kill the server mid-run to observe failure.")
print("Press Ctrl+C to stop.\n")

success_count = 0
fail_count = 0

try:
    sock = socket.create_connection((HOST, PORT), timeout=5)
    buf = b""
    i = 0

    while i < NUM_REQUESTS:
        try:
            start = time.perf_counter()
            sock.sendall(VOTE_MSG.encode())

            while b"\n" not in buf:
                data = sock.recv(4096)
                if not data:
                    raise ConnectionError("Server closed the connection (EOF)")
                buf += data
            line, _, buf = buf.partition(b"\n")
            elapsed = (time.perf_counter() - start) * 1000

            success_count += 1
            i += 1
            print(f"  Request {i}: OK  {elapsed:.1f} ms  {line.decode()}")

        except (ConnectionError, OSError, BrokenPipeError) as e:
            print(f"  Request {i}: FAILED - {type(e).__name__}: {e}")
            print("  Attempting to reconnect...")
            sock = ConnectionCheck(HOST, PORT)
            buf = b""
            if sock is None:
                break

        time.sleep(PAUSE_BETWEEN)

except ConnectionRefusedError:
    print("  Could not connect - is the server running?")
except KeyboardInterrupt:
    print("\n  Stopped by user.")

print(f"\nSummary: {success_count} succeeded, {fail_count} failed")
