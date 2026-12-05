import socket
import threading

HOST = "127.0.0.1"
PORT = 5000

# Hardcoded polls for now: poll_id -> (question, {option_id: label})
POLLS = {
    "101": ("Favorite language", {"1": "Python", "2": "Java", "3": "Go"}),
    "102": ("Best office hours", {"1": "Monday", "2": "Wednesday"}),
}

# Shared, changing state: poll_id -> {option_id: vote count}.
COUNTS = {pid: {oid: 0 for oid in options} for pid, (_, options) in POLLS.items()}
# (voter_id, poll_id) -> option_id; tracks each voter's current choice per poll.
VOTES = {}
LOCK = threading.Lock()

_client_counter = 0
_counter_lock = threading.Lock()


def error(code):
    return f"RESPONSE|status=error|code={code}"


def parse_fields(parts):
    """Turn ['poll_id=101', 'option_id=2'] into {'poll_id': '101', 'option_id': '2'}.
    Returns None if any field is malformed or repeated."""
    fields = {}
    for part in parts:
        key, sep, value = part.partition("=")
        if not sep or not key or "=" in value or key in fields:
            return None
        fields[key] = value
    return fields


def handle_message(line):
    """Take one complete message (no newline) and return the reply string."""
    parts = line.split("|")
    msg_type = parts[0]
    fields = parse_fields(parts[1:])
    if fields is None:
        return error("MALFORMED_MESSAGE")

    if msg_type == "LIST_POLLS":
        if fields:
            return error("UNEXPECTED_FIELD")
        items = []
        for pid, (question, options) in POLLS.items():
            opts = ":".join(f"{oid}:{label}" for oid, label in options.items())
            items.append(f"{pid}:{question}:{opts}")
        return "RESPONSE|status=success|polls=" + ";".join(items)

    if msg_type == "GET_RESULTS":
        if "poll_id" not in fields:
            return error("MISSING_FIELD")
        if len(fields) != 1:
            return error("UNEXPECTED_FIELD")
        poll_id = fields["poll_id"]
        if poll_id not in POLLS:
            return error("UNKNOWN_POLL")
        with LOCK:
            # Copy the counts while holding the lock so the reply is a
            # consistent snapshot, even once votes are arriving.
            snapshot = list(COUNTS[poll_id].items())
        results = ";".join(f"{oid}:{count}" for oid, count in snapshot)
        return f"RESPONSE|status=success|poll_id={poll_id}|results={results}"

    if msg_type == "VOTE":
        for required in ("voter_id", "poll_id", "option_id"):
            if required not in fields:
                return error("MISSING_FIELD")
        if len(fields) != 3:
            return error("UNEXPECTED_FIELD")
        voter_id = fields["voter_id"]
        poll_id = fields["poll_id"]
        option_id = fields["option_id"]
        if not voter_id.isalnum():
            return error("INVALID_VOTER_ID")
        if poll_id not in POLLS:
            return error("UNKNOWN_POLL")
        if option_id not in POLLS[poll_id][1]:
            return error("UNKNOWN_OPTION")
        with LOCK:
            prior = VOTES.get((voter_id, poll_id))
            if prior is not None:
                COUNTS[poll_id][prior] -= 1
            VOTES[(voter_id, poll_id)] = option_id
            COUNTS[poll_id][option_id] += 1
        return "RESPONSE|status=success|message=Vote recorded"

    return error("UNKNOWN_COMMAND")


def handle_client(conn, addr):
    global _client_counter
    with _counter_lock:
        _client_counter += 1
        client_id = f"Client {_client_counter}"

    print(f"Connected: {client_id} ({addr})")
    buffer = b""
    op_count = 0
    success_count = 0
    with conn:
        while True:
            data = conn.recv(1024)
            if not data:              # client closed the connection
                break
            buffer += data
            # A recv() can contain part of a message or several messages,
            # so only process complete lines and keep the leftover bytes.
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                op_count += 1
                try:
                    text = line.decode("utf-8")
                except UnicodeDecodeError:
                    reply = error("MALFORMED_MESSAGE")
                else:
                    reply = handle_message(text)
                conn.sendall((reply + "\n").encode("utf-8"))
                if "status=success" in reply:
                    success_count += 1
                if "UNEXPECTED_FIELD" in reply:
                    return
                print(f"{client_id}: Operation {op_count} completed")
    print(f"{client_id}: {success_count}/{op_count} successful operations")
    print(f"Disconnected: {client_id}")


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    print(f"Listening on {HOST}:{PORT}")
    while True:
        conn, addr = server.accept()
        # One thread per client, so clients don't wait on each other.
        threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    main()