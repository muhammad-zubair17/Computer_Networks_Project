"""Bidirectional UDP network impairment proxy."""

import argparse
import heapq
import itertools
import random
import selectors
import socket
import time
from dataclasses import dataclass

from config import BUFFER_SIZE, SERVER_PORT


@dataclass
class NetworkStats:
    received: int = 0
    forwarded: int = 0
    dropped: int = 0
    errors: int = 0


class NetworkImpairment:
    def __init__(self, delay_ms=0, jitter_ms=0, loss=0, seed=None):
        if delay_ms < 0 or jitter_ms < 0:
            raise ValueError("Delay and jitter must be non-negative")

        if not 0 <= loss <= 100:
            raise ValueError("Loss must be between 0 and 100")

        self.delay_ms = delay_ms
        self.jitter_ms = jitter_ms
        self.loss = loss
        self.random = random.Random(seed)

    def should_drop(self):
        return self.random.random() < self.loss / 100

    def get_delay(self):
        jitter = self.random.uniform(
            -self.jitter_ms,
            self.jitter_ms,
        )

        return max(0, self.delay_ms + jitter) / 1000


class UDPProxy:
    def __init__(
        self,
        listen_host="0.0.0.0",
        listen_port=5001,
        server_host="127.0.0.1",
        server_port=SERVER_PORT,
        delay_ms=0,
        jitter_ms=0,
        loss=0,
        seed=None,
    ):
        self.server_address = (
            socket.gethostbyname(server_host),
            server_port,
        )

        self.impairment = NetworkImpairment(
            delay_ms, jitter_ms, loss, seed
        )

        self.selector = selectors.DefaultSelector()

        self.listener = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM,
        )

        self.listener.bind((listen_host, listen_port))
        self.listener.setblocking(False)

        self.selector.register(
            self.listener,
            selectors.EVENT_READ,
            None,
        )

        self.address = self.listener.getsockname()
        self.clients = {}

        self.queue = []
        self.counter = itertools.count()

        self.upstream = NetworkStats()
        self.downstream = NetworkStats()

        self.running = False
        self.closed = False

    def get_client_socket(self, address):
        if address not in self.clients:
            upstream = socket.socket(
                socket.AF_INET,
                socket.SOCK_DGRAM,
            )

            upstream.bind(("0.0.0.0", 0))
            upstream.setblocking(False)

            self.clients[address] = upstream

            self.selector.register(
                upstream,
                selectors.EVENT_READ,
                address,
            )

            print(
                f"[PROXY] New client: {address}",
                flush=True,
            )

        return self.clients[address]

    def schedule(self, data, sock, destination, stats):
        stats.received += 1

        if self.impairment.should_drop():
            stats.dropped += 1
            return False

        delivery_time = (
            time.monotonic()
            + self.impairment.get_delay()
        )

        heapq.heappush(
            self.queue,
            (
                delivery_time,
                next(self.counter),
                data,
                sock,
                destination,
                stats,
            ),
        )

        return True

    def flush_queue(self):
        now = time.monotonic()

        while self.queue and self.queue[0][0] <= now:
            (
                _,
                _,
                data,
                sock,
                destination,
                stats,
            ) = heapq.heappop(self.queue)

            try:
                sock.sendto(data, destination)
                stats.forwarded += 1
            except OSError:
                stats.errors += 1

    def receive_client(self):
        try:
            data, address = self.listener.recvfrom(
                BUFFER_SIZE
            )
        except (BlockingIOError, ConnectionResetError):
            return

        upstream = self.get_client_socket(address)

        self.schedule(
            data,
            upstream,
            self.server_address,
            self.upstream,
        )

    def receive_server(self, sock, client_address):
        try:
            data, address = sock.recvfrom(BUFFER_SIZE)
        except (BlockingIOError, ConnectionResetError):
            return

        if address != self.server_address:
            return

        self.schedule(
            data,
            self.listener,
            client_address,
            self.downstream,
        )

    def print_stats(self):
        for name, stats in [
            ("Client -> Server", self.upstream),
            ("Server -> Client", self.downstream),
        ]:
            loss = (
                stats.dropped / stats.received * 100
                if stats.received else 0
            )

            print(
                f"[STATS] {name} | "
                f"Received: {stats.received} | "
                f"Forwarded: {stats.forwarded} | "
                f"Dropped: {stats.dropped} | "
                f"Loss: {loss:.2f}% | "
                f"Errors: {stats.errors}",
                flush=True,
            )

    def run(self):
        self.running = True

        print(
            f"[PROXY] Listening on "
            f"{self.address[0]}:{self.address[1]}",
            flush=True,
        )

        print(
            f"[PROXY] Target: {self.server_address}",
            flush=True,
        )

        print(
            f"[PROXY] Delay: {self.impairment.delay_ms} ms | "
            f"Jitter: +/-{self.impairment.jitter_ms} ms | "
            f"Loss: {self.impairment.loss}%",
            flush=True,
        )

        next_report = time.monotonic() + 5

        try:
            while self.running:
                self.flush_queue()

                timeout = 0.01

                if self.queue:
                    timeout = min(
                        timeout,
                        max(
                            0,
                            self.queue[0][0] - time.monotonic(),
                        ),
                    )

                for key, _ in self.selector.select(timeout):
                    if key.data is None:
                        self.receive_client()
                    else:
                        self.receive_server(
                            key.fileobj,
                            key.data,
                        )

                self.flush_queue()

                if time.monotonic() >= next_report:
                    self.print_stats()
                    next_report = time.monotonic() + 5

        except KeyboardInterrupt:
            print("\n[PROXY] Stopping...")

        finally:
            self.print_stats()
            self.close()

    def close(self):
        if self.closed:
            return

        self.running = False
        self.closed = True

        self.selector.close()

        for sock in self.clients.values():
            sock.close()

        self.clients.clear()
        self.listener.close()
        self.queue.clear()


def main():
    parser = argparse.ArgumentParser(
        description="UDP network impairment proxy"
    )

    parser.add_argument("--listen-host", default="0.0.0.0")
    parser.add_argument("--listen-port", type=int, default=5001)
    parser.add_argument("--server-host", default="127.0.0.1")
    parser.add_argument("--server-port", type=int, default=SERVER_PORT)
    parser.add_argument("--delay", type=float, default=0)
    parser.add_argument("--jitter", type=float, default=0)
    parser.add_argument("--loss", type=float, default=0)
    parser.add_argument("--seed", type=int, default=None)

    args = parser.parse_args()

    proxy = UDPProxy(
        listen_host=args.listen_host,
        listen_port=args.listen_port,
        server_host=args.server_host,
        server_port=args.server_port,
        delay_ms=args.delay,
        jitter_ms=args.jitter,
        loss=args.loss,
        seed=args.seed,
    )

    proxy.run()


if __name__ == "__main__":
    main()
