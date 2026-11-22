"""
Experiment 2 - TCP under Packet Loss
Run this script twice:
  1. With no tc rule active (baseline)
  2. After: sudo tc qdisc replace dev lo root netem loss 5%

Start tcpdump before each run:
  sudo tcpdump -i lo port 5000 -w results/baseline_loss.pcap
  sudo tcpdump -i lo port 5000 -w results/5pct_loss.pcap

Usage: python3 experiments/exp2_packet_loss.py baseline
       python3 experiments/exp2_packet_loss.py 5pct_loss
"""

import csv
import os
import socket
import statistics
import sys
import time

HOST = "127.0.0.1"
PORT = 5000
NUM_RUNS = 100
VOTE_MSG = "VOTE|voter_id=expuser|poll_id=101|option_id=1\n"

label = sys.argv[1] if len(sys.argv) > 1 else "baseline"
times = []
failures = 0

sock = socket.create_connection((HOST, PORT), timeout=15)
buf = b""

print(f"Running {NUM_RUNS} VOTE requests [{label}]...")

for i in range(NUM_RUNS):
    try:
        start = time.perf_counter()

        sock.sendall(VOTE_MSG.encode())

        while b"\n" not in buf:
            buf += sock.recv(4096)
        line, _, buf = buf.partition(b"\n")

        elapsed = (time.perf_counter() - start) * 1000
        times.append(elapsed)

        if i % 20 == 0:
            print(f"  {i+1:>3}: {elapsed:.3f} ms")

    except Exception as e:
        failures += 1
        print(f"  {i+1:>3}: ERROR - {e}")

sock.close()
total_s = sum(times) / 1000 + failures * 0.001  # rough total

print()
if times:
    print(f"Mean:        {statistics.mean(times):.3f} ms")
    print(f"Min:         {min(times):.3f} ms")
    print(f"Max:         {max(times):.3f} ms")
print(f"Successful:  {len(times)}/{NUM_RUNS}")
print(f"Failed:      {failures}")

results_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(results_dir, exist_ok=True)
csv_path = os.path.join(results_dir, f"exp2_{label}.csv")
with open(csv_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["run", "response_time_ms"])
    for i, t in enumerate(times, 1):
        w.writerow([i, round(t, 4)])

print(f"\nSaved to {csv_path}")
print("Remember to check the .pcap in Wireshark: tcp.analysis.retransmission")
