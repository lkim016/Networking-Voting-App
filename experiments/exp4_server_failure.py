"""
Experiment 4 - Server Failure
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

print("Experiment 4 - Server Failure Test")
print(f"Sending one VOTE every {PAUSE_BETWEEN}s. Kill the server mid-run to observe failure.")
print("Press Ctrl+C to stop.\n")

success_count = 0
fail_count = 0

try:
    sock = socket.create_connection((HOST, PORT), timeout=5)
    buf = b""

    for i in range(NUM_REQUESTS):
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
            print(f"  Request {i}: OK  {elapsed:.1f} ms  {line.decode()}")

        except (ConnectionError, OSError, BrokenPipeError) as e:
            fail_count += 1
            print(f"  Request {i}: FAILED - {type(e).__name__}: {e}")
            print(f"\n  Connection lost after {success_count} successful request(s).")
            print("  Restart the server, then run this script again to test recovery.")
            break

        time.sleep(PAUSE_BETWEEN)

except ConnectionRefusedError:
    print("  Could not connect - is the server running?")
except KeyboardInterrupt:
    print("\n  Stopped by user.")

print(f"\nSummary: {success_count} succeeded, {fail_count} failed")
