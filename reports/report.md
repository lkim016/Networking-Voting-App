# CS 5700 — Project Report
# Distributed Voting Application

---

## 1. System and Protocol Design

### Application Purpose and Architecture

The application is a simple voting system where clients connect to a server over TCP and can do three things: list the available polls, cast a vote, and check the current results. The server keeps a fixed set of polls in memory when it starts up. Votes are associated with a voter ID, and if the same voter votes on the same poll twice, the second vote replaces the first.

**Architecture diagram:**

```mermaid
graph LR
    A[Client A] -->|TCP 127.0.0.1:5000| S[Server\nTCPServer.py]
    B[Client B] -->|TCP 127.0.0.1:5000| S
    C[Client C] -->|TCP 127.0.0.1:5000| S
    S --> M[(In-Memory State\nPOLLS\nCOUNTS\nVOTES)]
```

<!--
  Client A ──────┐
                 │  TCP connections (127.0.0.1:5000)
  Client B ──────┤──────────────────────────────► Server (TCPServer.py)
                 │                                  │
  Client C ──────┘                            ┌─────┴──────┐
                                              │  POLLS     │  (in-memory)
                                              │  COUNTS    │
                                              │  VOTES     │
                                              └────────────┘
-->

Each client gets its own thread on the server. The main thread only accepts connections.

### Application-Layer Protocol

Messages are plain UTF-8 text. Every message starts with a type (like `VOTE` or `LIST_POLLS`), followed by `key=value` fields separated by `|`, and ends with a newline. Response data that contains lists uses `;` between items and `:` within an item.

The reserved characters are `|`, `=`, `;`, `:`, and newline — none of these can appear inside field values. Voter IDs are limited to letters and digits.

A typical exchange looks like this:

```
Client: VOTE|voter_id=alice|poll_id=101|option_id=2
Server: RESPONSE|status=success|message=Vote recorded

Client: GET_RESULTS|poll_id=101
Server: RESPONSE|status=success|poll_id=101|results=1:0;2:1;3:0
```

### Message Types

| Message | Direction | Meaning |
|---|---|---|
| `LIST_POLLS` | Client → Server | Get all polls and their options |
| `VOTE\|voter_id=V\|poll_id=P\|option_id=O` | Client → Server | Cast a vote; replaces earlier vote by same voter on same poll |
| `GET_RESULTS\|poll_id=P` | Client → Server | Get current vote counts for a poll |
| `RESPONSE\|status=success\|...` | Server → Client | Success response with any requested data |
| `RESPONSE\|status=error\|code=C` | Server → Client | Error response with an error code |

### Error Codes

| Code | Meaning |
|---|---|
| `MALFORMED_MESSAGE` | Bad field format, duplicate field, or invalid UTF-8 |
| `UNKNOWN_COMMAND` | Message type not recognized |
| `MISSING_FIELD` | Required field not included |
| `UNEXPECTED_FIELD` | Field included that the command doesn't take |
| `UNKNOWN_POLL` | Poll ID doesn't exist |
| `UNKNOWN_OPTION` | Option ID doesn't exist for that poll |
| `INVALID_VOTER_ID` | Voter ID has non-alphanumeric characters |

### TCP Message Framing

TCP doesn't deliver messages — it delivers bytes. A single `recv()` might return half a message, or two messages at once. To deal with this, both sides keep a buffer and only process a message when they see a `\n`. Anything left in the buffer after the newline stays there for the next read.

### Transport-Layer Reasoning

The main reason TCP made sense here is reliability. If a vote gets lost in transit, the user has no way of knowing — the server just never records it. TCP retransmits lost data automatically, so the application doesn't have to handle that itself.

Ordered delivery also matters. If a voter sends two votes on the same poll, the server needs to see them in order so the second one correctly replaces the first. TCP guarantees that.

With UDP, none of that is built in. Getting reliable, ordered delivery over UDP would mean implementing acknowledgments and sequencing in the application, which is a lot of work for not much benefit here.

One important thing TCP does *not* do is preserve message boundaries. The byte stream doesn't have any built-in concept of where one message ends and the next begins. That's why the protocol uses newline framing — the receiver keeps buffering until it sees a `\n`, then processes one message at a time.

### Concurrency Approach

The server uses one thread per client. When a new TCP connection comes in, the main thread immediately spawns a new thread to handle it and goes back to waiting for the next connection. This means a slow or stuck client doesn't block anyone else — each client runs independently. The assignment allows threads as a valid concurrency mechanism, and this approach satisfies the five-simultaneous-client requirement.

The only shared resource is the vote data (`COUNTS` and `VOTES` dictionaries). A single lock (`LOCK`) protects writes to both. Reads that need a consistent snapshot — like `GET_RESULTS` — also hold the lock briefly. The lock is never held for more than a few dictionary operations, so contention stays low.

### Representative Operation

The Representative Operation (RO) for all experiments is a single `VOTE` request and its response:

```
Client: VOTE|voter_id=expuser|poll_id=101|option_id=1
Server: RESPONSE|status=success|message=Vote recorded
```

This is the core operation of the application. It goes through parsing, field validation, lock acquisition, a dictionary update, and response serialization — it exercises most of the server's code path. It represents normal use because casting votes is the main purpose of the application. The same voter ID, poll, and option are used every time to keep message size and server-side work consistent across runs.

---

## 2. Experimental Methodology

### Environment

- **OS:** Ubuntu 26.04.1 Desktop (64-bit)
- **Hardware:** VM with 2 CPU cores, 4 GB RAM, 20 GB Hard Disk
- **Network:** Both client and server ran on the same machine communicating over loopback (`127.0.0.1:5000`)
- **Tools:** `tc` / `netem` for network emulation, `ping` for verification, `tcpdump` for packet capture, Wireshark for capture analysis

### Representative Operation and Workload

The RO used in all experiments is one `VOTE|voter_id=expuser|poll_id=101|option_id=1` request and its `RESPONSE` confirmation. The same voter ID, poll, and option were used for every run so the message size and server work stayed the same across all conditions.

| Experiment | Workload | Metric |
|---|---|---|
| Induced Latency | 30 RO executions per condition | Mean response time (ms) |
| Packet Loss | 100 RO executions per condition | Mean response time, TCP retransmissions |
| Concurrent Clients | 20 RO executions per client × 1, 3, 5 clients | Mean response time |
| Server Failure | ROs until failure, then restart | Error type, ops before/after failure |

### Measurement Procedure

Response time was measured by recording `time.perf_counter()` immediately before `sock.sendall()` and immediately after receiving a complete newline-terminated response. This follows the application's framing contract — the timer stops only after a full message has arrived, not after a single `recv()` call.

```python
start = time.perf_counter()
sock.sendall(message.encode())
while b"\n" not in buf:
    buf += sock.recv(4096)
line, _, buf = buf.partition(b"\n")
elapsed_ms = (time.perf_counter() - start) * 1000
```

Network conditions were applied using `tc qdisc` on the loopback interface (`lo`) and verified with `ping -c 20 127.0.0.1` before each run. The environment was reset with `sudo tc qdisc del dev lo root` between experiments.

All results were saved to CSV files in `experiments/results/`.

---

## 3. Results and Network Analysis

### Experiment 1 — Induced Latency

The goal was to see how adding network delay affects response time. Delay was added with `tc netem` on the loopback interface.

**Baseline verification (no delay):**
```
ping -c 20 127.0.0.1
```

#### Baseline Ping Result:
![ping output](imgs/image.png)

Avg RTT Calculation:
- Packets sent: 20
- Packets received: 20
- Packet loss: 0%
- $\Sigma$ individual RTTs = 5.463

Avg RTT = $\Sigma$ individual RTTs / number of packets
- Average RTT: approx. 0.27315 ms

Baseline ping RTT: **0.27315 ms**

#### Measuring Request/Response Time
![alt text](imgs/image1.png)

**Baseline mean response time** = 0.400 ms

**Analysis:** The first seven requests were notably slower (1.3–1.8ms) compared to the remaining 23 (0.036–0.099ms). This is likely due to OS and socket warmup on the first few requests. The median of 0.044ms better represents steady-state performance than the mean of 0.400ms, which is skewed by the early outliers.

**After adding 100ms delay:**
```
sudo tc qdisc replace dev lo root netem delay 100ms
ping -c 20 127.0.0.1
```

#### Induced-Delay Ping Result:
![100ms delay](imgs/image2.png)

![Induced delay ping output](imgs/image3.png)

Induced-delay ping RTT: **251.101 ms**

#### Representative Operation Results:

![alt text](imgs/image4.png)

| Condition | Runs | Mean | Min | Max | Stdev |
|---|---|---|---|---|---|
| Baseline | 30 | 0.400 ms | 0.036 ms | 1.779 ms | 0.612 ms |
| 100 ms delay | 30 | 270.624 ms | 202.102 ms | 494.623 ms | 83.015 ms |

**Analysis:**

The response time went up by about 270 ms, which is roughly double the configured 100 ms. That makes sense — the delay is on the loopback interface, which both directions of traffic go through. The request gets delayed going to the server, and the response gets delayed coming back. With 100 ms each way, the total added latency is around 200 ms.

The numbers aren't exactly 200 ms on top of baseline because there's also server processing time and OS scheduling overhead, but those are small compared to the induced delay.

---

### Experiment 2 — TCP under Packet Loss

This experiment tested how 5% packet loss affects the application. The same 100-request VOTE workload was run under baseline conditions and then with packet loss active. Traffic was captured with `tcpdump` and analyzed in Wireshark.

**Wireshark filter used:** `tcp.analysis.retransmission`

#### Results:

| Condition | Runs | Mean Response Time | Successful | TCP Retransmissions |
|---|---|---|---|---|
| Baseline | 100 | 0.189 ms | 100/100 | 0 |
| 5% packet loss | 100 | 26.999 ms | 100/100 | 13 |

#### Packet Capture Observations:
![alt text](imgs/image5.png)

**Baseline (no loss):** The capture (208 packets) shows a single TCP
connection between client port 46164 and server port 5000. The
three-way handshake appears once (frames 1–3), confirming the client
reuses one connection for all VOTE requests. After that, traffic
follows a strict request/response pattern: the client sends a 46-byte
request and the server replies with a 46-byte response. Sequence numbers advance by exactly 46 bytes per message (Seq=1, 47, 93, 139, …), and each side's Ack number matches the other side's next expected Seq. No retransmissions, duplicate ACKs, or out-of-order segments appeared (the `tcp.analysis.flags` filter returned no packets).

![alt text](imgs/image6.png)

- There are no retransmissions  
![alt text](imgs/image7.png)

**With induced loss:** The capture (233 packets) shows 13 retransmissions — 11 standard and 2 spurious. Most happened 205–261 ms after the original segment (median ≈ 213 ms), which lines up with Linux's minimum RTO of 200 ms even though the actual loopback RTT was only ~75 µs. Since only one request is in flight at a time, the sender never gets three duplicate ACKs, so fast retransmit never kicks in — TCP just waits for the timeout. Three retransmissions (frames 66, 119, 196) came in much sooner (9–40 ms), likely due to early-retransmit behavior after a retransmission in the opposite direction. The 2 spurious retransmissions (frames 155, 206) had no RTO value, meaning the segment had already been delivered when TCP retransmitted it. Even with all of this, all 100 VOTE requests completed successfully — TCP handled the loss silently and the application never saw a failure.

![alt text](imgs/image8.png)
![alt text](imgs/image9.png)

**Retransmissions:**
![alt text](imgs/image10.png)

**Analysis:**

TCP retransmissions increased significantly under the 5% loss condition — 13 retransmissions appeared compared to 0 in the baseline. Even so, all 100 application-level VOTE requests completed successfully. The mean response time jumped from 0.189 ms to 26.999 ms, and the max hit 432.136 ms — that's a request that had to wait through a full RTO before TCP could retransmit. This shows the key difference between network-level loss and application-level loss: TCP detects missing segments and retransmits them before the application ever sees the data. The application just sees some requests taking longer than usual. 5% configured packet loss does not mean 5% of votes get dropped — it means some requests take significantly longer while TCP recovers.

---

### Experiment 3 — Concurrent Clients

This tested whether the server could handle multiple clients at once. No network impairment was active. Each client sent 20 VOTE requests simultaneously.

#### Results:

| Clients | Ops Each | Total Ops | Mean Response Time | Successful |
|---|---|---|---|---|
| 1 | 20 | 20 | 0.919 ms | 20/20 |
| 3 | 20 | 60 | 0.682 ms | 60/60 |
| 5 | 20 | 100 | 2.911 ms | 100/100 |

**Graph:**  
![alt text](../graph/graph.png)

**Analysis:**

All requests completed successfully across all three conditions (20/20, 60/60, 100/100), so the server handled the concurrency without dropping any requests.

The mean response times were 0.919 ms (1 client), 0.682 ms (3 clients), and 2.911 ms (5 clients). The 1-client and 3-client means are close — the small difference is within normal run-to-run variance. The jump at 5 clients is more significant. One likely factor is lock contention — with 5 threads all competing to cast votes at the same time, some threads may have to wait longer for the lock. With 5 clients, high-latency spikes appeared scattered throughout the run rather than just at startup, which is consistent with threads occasionally blocking each other mid-run. OS thread scheduling overhead with more active threads may also contribute.

The thread-per-client model handled 5 simultaneous clients without any failures. The lock is only held for a brief dictionary update, so contention doesn't cause failures — it just adds wait time.

---

### Experiment 4 — Server Failure

The client sent VOTE requests at one-second intervals while the server was running, then the server was killed mid-run to observe the client's behavior. The server was then restarted to test recovery.

**During the failure:**

- Successful requests before failure: **8**
- Error the client saw: **ConnectionError: Server closed the connection (EOF)**
- Time from server termination to client error detection: **roughly 1 second** (the script pauses 1 second between requests)

**After restarting the server:**

A new client connection succeeded immediately. The server came back with no memory of the previous session — vote data resets on restart since it's stored in memory.

**Analysis:**

The failure was introduced by killing the server process with `Ctrl+C` while the client had an active TCP connection.

- **What the client observed:** `ConnectionError: Server closed the connection (EOF)` after 8 successful VOTE requests.
- **Event type:** EOF — the server's clean shutdown sent a TCP FIN, so the client's `recv()` returned empty bytes rather than raising a hard reset error.
- **Failure detection time:** roughly 1 second. The script sends one request per second (`PAUSE_BETWEEN = 1.0`), so the client attempts the next request at most 1 second after the server goes down. That is when the failure is detected.
- **What happened to the TCP connection:** the OS closed it from the server side when the process was killed, sending a FIN to the client. The existing connection was torn down and cannot be reused.
- **What happened after the server restarted:** a new client run connected immediately and all requests succeeded. The server had no memory of the previous session since vote data is stored in memory only.

TCP connections are stateful — once broken, the application has to open a new one manually. There is no automatic reconnection built in. One limitation is that if the server died between a client sending a request and receiving the response, the client has no way to know whether the vote was actually recorded.

**Screenshots:**
1. _Client:_  
![alt text](../experiments/imgs/exp4_client.png)

2. _Server:_  
![alt text](../experiments/imgs/exp4_server.png)

---

## 4. Network Mystery

**Observation:** The client reports ConnectionResetError: [Errno 104] Connection reset by peer after receiving one valid UNEXPECTED_FIELD error response.

![alt text](imgs/image11.png)

**Hypothesis:** The server may be closing the TCP connection after detecting a protocol violation such as an unexpected field, rather than keeping the connection open for further requests.

**Evidence:** `ss -ltn` verifies that the server was actually listening on port 5000 which rules out a port misconfiguration as the cause of error. sudo tcpdump -i lo port 5000 -w experiments/results/network_mystery.pcap captures the packet trace. The [RST, ACK] packet in frame 9 confirms the server (port 5000) reset the connection to the client (port 39394). The RST was sent immediately after the UNEXPECTED_FIELD error response in frame 6, confirming the server closed the connection as a result of receiving the malformed message.

![alt text](imgs/image15.png)

_Client:_
![alt text](imgs/image12.png)

_Server:_
![alt text](imgs/image13.png)

_TCPDUMP:_
![alt text](imgs/image14.png)

_Wireshark Capture:_
![alt text](../capture/Part6/NetworkMystery.png)

**Diagnosis:** The client sent a VOTE message with an extra field, and the server was coded to close the TCP connection after detecting the protocol violation.

**Fix:** I removed the extra field from the client and removed the if "UNEXPECTED_FIELD" in reply: return from the server.

---

## 5. System Improvement

**Limitation identified:** When the server encounters a failure, the client loses the TCP connection and raises a `ConnectionError: Server closed the connection (EOF)`. There is no automatic reconnection — the client crashes and all remaining requests are lost. The user has to manually restart the client to resume communication.

**Evidence that motivated it:** During the server failure the client encountered a ConnectionError: Server closed the connection (EOF). The time from server termination to client error detection was approximately 1 second. The OS then closed the TCP connection from the server side by sending a FIN to the client. The existing connection was torn down and could not be reused. Full details are in the [experiment 4 - Server Failure](#experiment-4--server-failure) write-up.

**Modification:** A ConnectionCheck() function was added in a new script, exp4-2_Improve_System_and_Mesaure.py, which extends the original exp4_server_failure.py with automatic reconnection logic. When the client catches a ConnectionError, instead of crashing it calls ConnectionCheck(), which attempts to reopen the TCP connection up to 5 times with a 2-second delay between attempts. If the connection is restored, the client resets its buffer and continues sending requests on the new socket. Since the server itself recovers cleanly on restart, the only barrier to continued communication is the broken TCP connection on the client side. Automatically reopening that connection after failure should allow the client to resume without user intervention.

**Before/after comparison:**

| Metric | Before | After |
|---|---|---|
| Successful operations after server restart | 0/20 | 20/20 |

**Before:**  
_Client:_  
![alt text](imgs/image18.png)

_Server:_  
![alt text](imgs/image19.png)

**After:**  
_Client:_  
![alt text](imgs/image20.png)

_Server:_  
1. ![alt text](imgs/image21.png)
2. ![alt text](imgs/image22.png)


**Result:** The improvement worked as expected. After the server was killed and restarted, the client automatically reconnected and completed all 20 requests (20/20 successful). Without the improvement, the client crashed after the failure and 0 requests completed after restart. The main trade-off is that the retry window is fixed — if the server takes longer than 10 seconds to restart (5 retries × 2 seconds), the client gives up and all remaining requests are lost.

---

## 6. Discussion and Lessons Learned

1. **Which network condition had the largest effect on your application?**
_Induced latency_ had the largest effect on the application. Mean response time jumped from 0.400 ms at baseline to 270.624 ms with 100 ms of added delay — an increase of roughly 270x. _Packet loss_ increased mean response time from 0.189 ms to 26.999 ms, and _concurrency_ increased it from 0.919 ms to 2.911 ms at 5 clients, but neither came close to the magnitude of the latency effect.

2. **How did TCP behave under packet loss?**
Under 5% packet loss, TCP handled the loss transparently — all 100 VOTE requests completed successfully. When a segment was lost, TCP detected the missing data and retransmitted it before the application ever saw it. The application only observed the effect indirectly: mean response time increased from 0.189 ms to 26.999 ms as requests waited for retransmissions to complete.

3. **What retransmission behavior did you observe?**
13 retransmissions were observed across 233 packets — 11 standard and 2 spurious. Most occurred 205–261 ms after the original segment (median ~213 ms) as indicated by the "The RTO for this segment was" column, consistent with Linux's minimum RTO of 200 ms. Fast retransmit never triggered because only one request was in flight at a time, meaning the sender never accumulated three duplicate ACKs needed to trigger it. TCP simply waited for the timeout before retransmitting.

4. **How did concurrency affect the system?**
Concurrency increased mean response time as the number of clients grew — 0.919 ms with 1 client, 0.682 ms with 3 clients, and 2.911 ms with 5 clients. The 1-client and 3-client means are close and the difference is within normal run-to-run variance. The jump at 5 clients is more significant — one likely factor is lock contention. All clients share the same lock when casting votes, so when multiple threads compete for it simultaneously, some have to wait before their vote can be recorded. Despite this, all requests completed successfully across all conditions (20/20, 60/60, 100/100).

5. **What happened to the TCP connection when the server failed?**
When the server was killed, the OS closed the TCP connection from the server side by sending a FIN to the client. The client's next `recv()` returned empty bytes — the EOF condition — which raised a `ConnectionError: Server closed the connection (EOF)`. Failure detection took approximately 1 second since the script sends one request per second. The existing connection was torn down and could not be reused — TCP connections are stateful, so the client had to open a new one manually after the server restarted.

6. **Which packet-level observation helped you understand application behavior?**
The most useful packet-level observation was the RST packet in frame 9 of the NetworkMystery.pcap capture. The client error alone — `ConnectionResetError` — indicated the connection was closed, but not why or when. The Wireshark capture showed the RST arriving immediately after the server's `UNEXPECTED_FIELD` error response in frame 6, which confirmed that the server closed the connection as a direct result of receiving the malformed message rather than any other cause.

7. **Did your improvement produce the expected result?**
Yes, the improvement produced the expected result. After the server was killed and restarted, the client automatically attempted to reopen the TCP connection up to 5 times with a 2-second delay between attempts. Once the connection was restored, the client reset its buffer and continued sending requests on the new socket. All 20 requests completed successfully (20/20) compared to 0 after restart without the improvement.

8. **What trade-offs did the improvement introduce?**
The main trade-off is that the retry window is fixed — if the server takes longer than 10 seconds to restart (5 retries × 2 seconds), the client gives up and all remaining requests are lost.

9. **In what situation might UDP have been preferable?**
UDP would not be appropriate for this voting application since every vote must be reliably recorded — a lost packet means a lost vote, which is unacceptable. However, if the application were a live poll showing real-time approximate results (e.g. an audience poll during a presentation), UDP could be preferable. In that scenario, losing an occasional vote packet is acceptable because the results are approximate by nature, the data is time-sensitive, and the lower overhead of UDP would allow faster updates with less latency.

10. **What would you redesign if the system had to support significantly more clients?**
The thread-per-client model doesn't scale well because each thread consumes OS memory and resources. With hundreds or thousands of clients, the system would run out of threads before the application logic became the bottleneck. A thread pool would cap the number of threads at a fixed size, reusing them across clients. Alternatively, async I/O (such as Python's `asyncio`) would handle many connections in a single thread by switching between them whenever one is waiting for data, which is far more efficient at scale.
