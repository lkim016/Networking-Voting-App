"""
Experiment 1 - Induced Latency
Run this script twice:
  1. With no tc rule active (baseline)
  2. After: sudo tc qdisc replace dev lo root netem delay 100ms

Usage: python3 experiments/exp1_latency.py baseline
       python3 experiments/exp1_latency.py 100ms_delay
"""

import csv
import os
import socket
import statistics
import sys
import time

HOST = "127.0.0.1"
PORT = 5000
NUM_RUNS = 30
VOTE_MSG = "VOTE|voter_id=expuser|poll_id=101|option_id=1\n"

label = sys.argv[1] if len(sys.argv) > 1 else "baseline"
times = []

sock = socket.create_connection((HOST, PORT))
buf = b""

print(f"Running {NUM_RUNS} VOTE requests [{label}]...")

for i in range(NUM_RUNS):
    start = time.perf_counter()
    # send 1 representative operation
    sock.sendall(VOTE_MSG.encode())

    # wait for a full newline-terminated response
    while b"\n" not in buf:
        buf += sock.recv(4096)
    line, _, buf = buf.partition(b"\n")
    reply = line.decode()

    elapsed = (time.perf_counter() - start) * 1000
    times.append(elapsed)
    print(f"  {i+1:>2}: {elapsed:.3f} ms  {reply}")

sock.close()

print()
print(f"Mean:   {statistics.mean(times):.3f} ms")
print(f"Median: {statistics.median(times):.3f} ms")
print(f"Min:    {min(times):.3f} ms")
print(f"Max:    {max(times):.3f} ms")
print(f"Stdev:  {statistics.stdev(times):.3f} ms")

# Store results
results_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(results_dir, exist_ok=True)
csv_path = os.path.join(results_dir, f"exp1_{label}.csv")
with open(csv_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["run", "response_time_ms"])
    for i, t in enumerate(times, 1):
        w.writerow([i, round(t, 4)])

print(f"\nSaved to {csv_path}")
