# TCP Client
import socket

HOST = "127.0.0.1"
PORT = 5000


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
    with socket.create_connection((HOST, PORT)) as sock:
        buffer = b""
        while True:
            message = input("> ").strip()
            if message.lower() == "quit":
                break
            if message:
                reply, buffer = send_request(sock, buffer, message)
                print(reply)


if __name__ == "__main__":
    main()