# Networking Voting App

A distributed voting and polling application built for CS 5700. Clients connect to a server over TCP to view available polls, cast votes, and retrieve current results, using a custom application-layer protocol.

## Status

Work in progress.

- [x] TCP server with thread-per-client concurrency
- [x] Newline-delimited message framing
- [x] `LIST_POLLS`
- [x] `GET_RESULTS`
- [ ] `LOGIN` with per-connection voter identity
- [ ] `VOTE` with atomic vote replacement
- [ ] Input validation and message length limit
- [ ] User-friendly client commands
- [ ] Concurrency and framing tests

## Requirements

- Python 3.8 or newer
- No external packages; only the standard library (`socket`, `threading`)

## Running

Start the server in one terminal:

```
python3 server.py
```

Start a client in another terminal (open several to test concurrent clients):

```
python3 client.py
```

The server listens on `127.0.0.1:5000`. In the client, type protocol messages directly, and type `quit` to exit:

```
> LIST_POLLS
RESPONSE|status=success|polls=101:Favorite language:1:Python:2:Java:3:Go;102:Best office hours:1:Monday:2:Wednesday
> GET_RESULTS|poll_id=101
RESPONSE|status=success|poll_id=101|results=1:0;2:0;3:0
```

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

### Planned messages

| Message | Direction | Meaning |
|---|---|---|
| `LOGIN\|voter_id=V\|token=T` | Client → Server | Bind voter V to this connection |
| `VOTE\|poll_id=P\|option_id=O` | Client → Server | Cast a vote as the logged-in voter; a later vote on the same poll replaces the earlier one |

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

## Project structure

```
server.py   TCP server: framing, request handling, shared poll state
client.py   Interactive client for sending protocol messages
README.md   This file
```