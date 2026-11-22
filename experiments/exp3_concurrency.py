"""
Experiment 3 - Concurrent Clients
Spawns N clients simultaneously, each sending 20 VOTE requests.
Tests: 1, 3, and 5 concurrent clients.

Usage: python3 experiments/exp3_concurrency.py 1
       python3 experiments/exp3_concurrency.py 3
       python3 experiments/exp3_concurrency.py 5
"""

import csv
import os
import socket
import statistics
import sys
import threading
import time

HOST = "127.0.0.1"
PORT = 5000
OPS_PER_CLIENT = 20

num_clients = int(sys.argv[1]) if len(sys.argv) > 1 else 1

results = []  # list of (client_id, response_time_ms)
results_lock = threading.Lock()


def run_client(client_id):
    vote_msg = f"VOTE|voter_id=client{client_id}|poll_id=101|option_id=1\n"
    times = []

    try:
        sock = socket.create_connection((HOST, PORT), timeout=10)
        buf = b""

        for _ in range(OPS_PER_CLIENT):
            start = time.perf_counter()

            sock.sendall(vote_msg.encode())

            while b"\n" not in buf:
                buf += sock.recv(4096)
            _, _, buf = buf.partition(b"\n")

            elapsed = (time.perf_counter() - start) * 1000
            times.append(elapsed)

        sock.close()
    except Exception as e:
        print(f"  Client {client_id} error: {e}")

    with results_lock:
        for t in times:
            results.append((client_id, t))

    mean = statistics.mean(times) if times else 0
    print(f"  Client {client_id} done: {len(times)} ops, mean {mean:.3f} ms")


print(f"Experiment 3 - {num_clients} concurrent client(s), {OPS_PER_CLIENT} ops each")

threads = [threading.Thread(target=run_client, args=(i,)) for i in range(num_clients)]

wall_start = time.perf_counter()
for t in threads:
    t.start()
for t in threads:
    t.join()
wall_time = time.perf_counter() - wall_start

all_times = [t for _, t in results]
total_ops = len(all_times)

print()
print(f"Clients:        {num_clients}")
print(f"Total ops:      {total_ops}")
print(f"Wall time:      {wall_time:.3f} s")
print(f"Throughput:     {total_ops / wall_time:.2f} ops/s")
if all_times:
    print(f"Mean resp time: {statistics.mean(all_times):.3f} ms")
    print(f"Min:            {min(all_times):.3f} ms")
    print(f"Max:            {max(all_times):.3f} ms")

os.makedirs("experiments/results", exist_ok=True)
with open(f"experiments/results/exp3_{num_clients}client.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["client_id", "response_time_ms"])
    for cid, t in results:
        w.writerow([cid, round(t, 4)])

print(f"\nSaved to experiments/results/exp3_{num_clients}client.csv")
