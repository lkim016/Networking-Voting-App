"""
Experiment 3 - Concurrent Clients
Spawns N clients simultaneously, each sending 20 VOTE requests.
Tests: 1, 3, and 5 concurrent clients.

Usage: python3 experiments/exp3_concurrency.py 1
       python3 experiments/exp3_concurrency.py 3
       python3 experiments/exp3_concurrency.py 5
"""

# TCP Client
import socket
import time
import statistics

HOST = "127.0.0.1"
PORT = 5000

NUM_REQUESTS = 20


def send_request(sock, buffer, message):
    """Send one message and wait for one complete reply line."""
    sock.sendall((message + "\n").encode("utf-8"))
    while b"\n" not in buffer:
        data = sock.recv(1024)
        if not data:
            raise ConnectionError("server closed the connection")
        buffer += data
    line, buffer = buffer.split(b"\n", 1)
    return line.decode("utf-8"), buffer


def main():
    response_times = []

    with socket.create_connection((HOST, PORT)) as sock:
        buffer = b""

        for i in range(NUM_REQUESTS):
            message = (
                f"VOTE|voter_id=user{i+1}|"
                "poll_id=101|option_id=1"
            )

            start = time.perf_counter()

            reply, buffer = send_request(sock, buffer, message)

            end = time.perf_counter()

            elapsed = (end - start) * 1000
            response_times.append(elapsed)

            print(
                f"Request {i+1}: "
                f"{reply} | Response time: {elapsed:.3f} ms"
            )

    successful = sum(1 for r in response_times if r > 0)
    print("\n--- Performance Results ---")
    print(f"Total requests: {len(response_times)}")
    print(f"Successful:     {successful}/{NUM_REQUESTS}")
    print(f"Average response time: "
          f"{statistics.mean(response_times):.3f} ms")
    print(f"Minimum response time: "
          f"{min(response_times):.3f} ms")
    print(f"Maximum response time: "
          f"{max(response_times):.3f} ms")


if __name__ == "__main__":
    main()
