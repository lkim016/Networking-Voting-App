# Networking Voting App

A distributed voting and polling application built for CS 5700. Clients connect to a server over TCP to view available polls, cast votes, and retrieve current results, using a custom application-layer protocol.

## Requirements

- Python 3.8 or newer
  ## TODO - do I need this or should I re-word this?
- No external packages; only the standard library (`socket`, `threading`)

## Running

Start the server in one terminal:

```
python3 TCPServer.py
```

Start a client in another terminal:

```
python3 TCPClient.py
```

To test multiple concurrent clients, open several terminals and run the client in each:

```
python3 TCPClient.py &
python3 TCPClient.py &
python3 TCPClient.py &
wait
```

The server listens on `127.0.0.1:5000`.

## Protocol

Messages are UTF-8 text. Each message starts with a message type, followed by `key=value` fields separated by `|`, and ends with a newline. Lists inside a value use `;` between items and `:` within an item.

The characters `|` `=` `;` `:` and newline are reserved and may not appear in field values.

### Implemented messages

| Message | Direction | Meaning |
|---|---|---|
| `LIST_POLLS` | Client → Server | Request the available polls and their options |
| `GET_RESULTS\|poll_id=P` | Client → Server | Request current vote totals for poll P |
| `RESPONSE\|status=success\|...` | Server → Client | Success, with any requested data |
| `RESPONSE\|status=error\|code=C` | Server → Client | Error, with an error code |

### Error codes

| Code | Meaning |
|---|---|
| `MALFORMED_MESSAGE` | A field is not in `key=value` form, a field is repeated, or the bytes are not valid UTF-8 |
| `UNKNOWN_COMMAND` | Unrecognized message type |
| `MISSING_FIELD` | A required field is absent |
| `UNEXPECTED_FIELD` | The message contains a field the command does not accept |
| `UNKNOWN_POLL` | No poll with that ID |

## Design

**Framing.** TCP delivers a byte stream, not messages, so a single `recv()` can return part of a message or several messages at once. Both sides buffer incoming bytes and process a message only when a newline arrives, keeping any leftover bytes for the next message.

**Concurrency.** The main thread only accepts connections. Each client gets its own thread, so one slow or idle client never blocks the others. Shared vote totals are protected by a single lock.

## Project structure - TODO

```
TCPServer.py              TCP server: framing, request handling, shared poll state
TCPClient.py              Performance measurement client
experiments/
  exp1_latency.py         Experiment 1 — Induced Latency
  exp2_packet_loss.py     Experiment 2 — Packet Loss
  exp3_concurrency.py     Experiment 3 — Concurrent Clients
  exp4_server_failure.py  Experiment 4 — Server Failure
  results/                CSVs and packet captures saved here
README.md                 This file
```

## Experiments

### Environment

All experiments were run on Ubuntu. Both the client and server run on the same machine and communicate over the loopback interface (`127.0.0.1:5000`). No physical network or second machine is needed.

Install the required tools before running any experiment:

```
sudo apt update
sudo apt install iproute2 iputils-ping tcpdump
```

### Representative Operation

Every experiment uses the same representative operation (RO): one `VOTE` request and its `RESPONSE` confirmation.

```
Client → Server: VOTE|voter_id=expuser|poll_id=101|option_id=1
Server → Client: RESPONSE|status=success|message=Vote recorded
```

The same voter ID, poll, and option are used for every run across all experiments and both conditions (baseline and impaired). This keeps the message size and server-side work identical so results are comparable.

### Workload and Metrics Summary

| Experiment | Conditions | Runs per condition | Metrics collected |
|---|---|---|---|
| 1 — Induced Latency | Baseline, 100 ms delay | 30 | Mean, min, max response time (ms) |
| 2 — Packet Loss | Baseline, 5% loss | 100 | Mean response time (ms), TCP retransmissions |
| 3 — Concurrent Clients | No impairment | 20 ops × 1, 3, 5 clients | Mean response time (ms), throughput (ops/s) |
| 4 — Server Failure | No impairment | Until failure, then restart | Error type, successful ops before/after |

### Measurement

Response time is measured from immediately before `sendall()` to immediately after a complete newline-terminated response has been received and decoded. A single `recv()` is not assumed to be one full message — the client buffers bytes until it sees `\n` before stopping the timer. All individual measurements and summary statistics are saved as CSVs to `experiments/results/`.

---

### Experiment 1 — Induced Latency

This experiment measures how 100 ms of added network delay affects the application's response time. The delay is applied to the loopback interface using `tc netem`, which affects traffic in both directions, so the expected increase in response time is approximately 200 ms (100 ms each way).

**Terminal 1 — start the server (keep this running for the entire experiment):**

```
python3 TCPServer.py
```

**Terminal 2 — Step 1: Baseline (no delay)**

Clear any existing tc rules, verify the baseline ping RTT, then run the measurement:

```
sudo tc qdisc del dev lo root 2>/dev/null; true
ping -c 20 127.0.0.1
python3 experiments/exp1_latency.py baseline
```

Results are saved to `experiments/results/exp1_baseline.csv`.

**Terminal 2 — Step 2: Add 100 ms delay**

Apply the delay, verify it with ping (expected ~200 ms RTT), then repeat the same measurement:

```
sudo tc qdisc replace dev lo root netem delay 100ms
ping -c 20 127.0.0.1
python3 experiments/exp1_latency.py 100ms_delay
```

Results are saved to `experiments/results/exp1_100ms_delay.csv`.

**Terminal 2 — Step 3: Restore**

```
sudo tc qdisc del dev lo root
```

---

### Experiment 2 — Packet Loss

This experiment tests how TCP handles 5% packet loss. A `tcpdump` capture is taken during each run so TCP retransmissions can be counted in Wireshark afterward using the filter `tcp.analysis.retransmission`.

**Terminal 1 — start the server (keep running for the entire experiment):**

```
python3 TCPServer.py
```

**Terminal 2 — Step 1: Baseline**

```
# Terminal 1
sudo tcpdump -i lo port 5000 -w experiments/results/baseline_loss.pcap

# Terminal 2
sudo tc qdisc del dev lo root 2>/dev/null; true
python3 experiments/exp2_packet_loss.py baseline

# Once the script finishes, go to Terminal 2 and press Ctrl+C to stop tcpdump.
kill %2
```

**Terminal 2 — Step 2: 5% packet loss**

Apply loss, confirm it is active with `tc qdisc show`, then run the same 100-request workload:

```
# Terminal 2
sudo tcpdump -i lo port 5000 -w experiments/results/5pct_loss.pcap

# Terminal 3
sudo tc qdisc replace dev lo root netem loss 5%
tc qdisc show dev lo
python3 experiments/exp2_packet_loss.py 5pct_loss

# Stop tcpdump in Terminal 2 when done.
kill %2

# Terminal 3 — restore:
sudo tc qdisc del dev lo root
```

Open `baseline_loss.pcap` and `5pct_loss.pcap` in Wireshark. Use the filter `tcp.analysis.retransmission` to compare retransmission counts between the two conditions.

---

### Experiment 3 — Concurrent Clients

This experiment tests how the server handles multiple clients sending requests at the same time. No network impairment is needed. Each client sends 20 VOTE requests over its own TCP connection. All clients start simultaneously using `&` and `wait`.

**Terminal 1 — start the server (keep running for the entire experiment):**

```
python3 TCPServer.py
```

**Terminal 2 — 1 client:**

```
python3 experiments/exp3_concurrency.py > results_1client.txt &
wait
cat results_1client.txt
```

**Terminal 2 — 3 clients:**

```
python3 experiments/exp3_concurrency.py > results_3client_1.txt &
python3 experiments/exp3_concurrency.py > results_3client_2.txt &
python3 experiments/exp3_concurrency.py > results_3client_3.txt &
wait
cat results_3client_1.txt results_3client_2.txt results_3client_3.txt
```

**Terminal 2 — 5 clients:**

```
python3 experiments/exp3_concurrency.py > results_5client_1.txt &
python3 experiments/exp3_concurrency.py > results_5client_2.txt &
python3 experiments/exp3_concurrency.py > results_5client_3.txt &
python3 experiments/exp3_concurrency.py > results_5client_4.txt &
python3 experiments/exp3_concurrency.py > results_5client_5.txt &
wait
cat results_5client_*.txt
```

Each output file contains the mean, min, max, and individual response times for that client. Record the mean response time from each client and average them for the report table.

---

### Experiment 4 — Server Failure

This experiment observes what happens to an active TCP connection when the server is killed mid-run, and whether the client can reconnect after the server restarts.

**Terminal 1 — start the server:**

```
python3 TCPServer.py
```

**Terminal 2 — start the failure test:**

```
python3 experiments/exp4_server_failure.py
```

The script sends one VOTE request per second and prints each result. While it is running, go to Terminal 1 and press `Ctrl+C` to kill the server. Observe the error the client reports in Terminal 2.

To test recovery, restart the server in Terminal 1:

```
python3 TCPServer.py
```

Then run the script again in Terminal 2 to confirm a new connection succeeds.

---

### Part 6 — Network Mystery

This scenario deliberately introduces a networking problem — the server unexpectedly closing a TCP connection — and diagnoses it using networking evidence following the structure: Observation → Hypothesis → Evidence → Diagnosis → Fix.

The problem is triggered by sending a VOTE message with an extra field, which causes the server to return an `UNEXPECTED_FIELD` error and immediately close the connection. The client then tries to continue and receives an EOF.

**Terminal 1 — start the packet capture:**

```
sudo tcpdump -i lo port 5000 -w experiments/results/network_mystery.pcap
```

**Terminal 2 — start the server (with the modified handle_client that closes on UNEXPECTED_FIELD):**

```
python3 TCPServer.py
```

**Terminal 3 — run the mystery client:**

```
python3 experiments/NetworkMystery.py
```

Observe the error the client reports. After the client exits, stop `tcpdump` in Terminal 1 with `Ctrl+C`. Open `network_mystery.pcap` in Wireshark and look for the TCP FIN sent by the server immediately after the `UNEXPECTED_FIELD` error response.

**Fix:** Remove the extra field from the VOTE message in `NetworkMystery.py` so the message conforms to the protocol. Reconnect and confirm all requests succeed.