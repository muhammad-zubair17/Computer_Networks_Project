"""Authoritative UDP multiplayer game server."""

import argparse
import csv
import socket
import time
from dataclasses import dataclass
from pathlib import Path

from config import (
    SERVER_HOST,
    SERVER_PORT,
    MAX_PLAYERS,
    MIN_PLAYERS,
    BUFFER_SIZE,
    TICK_RATE,
    SNAPSHOT_RATE,
    DISCONNECT_TIMEOUT,
    ARENA_WIDTH,
    ARENA_HEIGHT,
)

from game import Game

from protocol import (
    PacketType,
    ProtocolError,
    decode_packet,
    encode_welcome,
    encode_snapshot,
    encode_full,
    next_sequence,
    is_newer,
    sequence_gap,
)


@dataclass
class Session:
    player_id: int
    address: tuple
    last_seen: float
    last_input_sequence: int | None = None
    client_time: int = 0
    input_gaps: int = 0
    ignored_inputs: int = 0


class GameServer:
    def __init__(
        self,
        host=SERVER_HOST,
        port=SERVER_PORT,
        max_players=MAX_PLAYERS,
        log_path="results/server_metrics.csv",
        min_players=MIN_PLAYERS,
    ):
        if min_players not in (2, 3, 4):
            raise ValueError('Minimum players must be 2, 3 or 4')

        if not min_players <= max_players <= 255:
            raise ValueError("Invalid maximum player count")

        self.game = Game(min_players=min_players)
        self.min_players = min_players
        self.max_players = max_players
        self.sessions = {}

        self.packet_sequence = 0
        self.snapshot_id = 0

        self.running = False
        self.closed = False
        self.invalid_packets = 0
        self.bytes_sent = 0
        self.packets_sent = 0
        self.snapshot_bytes = 0
        self.snapshot_packets = 0

        self.sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM,
        )

        self.sock.bind((host, port))
        self.sock.setblocking(False)

        self.address = self.sock.getsockname()

        path = Path(log_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        self.log_file = path.open(
            "w",
            newline="",
            encoding="utf-8",
        )

        self.logger = csv.writer(self.log_file)

        trace_path = path.with_name(
            path.stem + "_positions.csv"
        )

        self.trace_file = trace_path.open(
            "w",
            newline="",
            encoding="utf-8",
        )

        self.trace_logger = csv.writer(self.trace_file)

        self.trace_logger.writerow([
            "timestamp",
            "server_tick",
            "round_id",
            "phase",
            "player_id",
            "x",
            "y",
            "score",
        ])

        self.logger.writerow([
            "timestamp",
            "tick",
            "players",
            "tick_duration_ms",
            "snapshot_packets",
            "snapshot_payload_bytes",
            "snapshot_wire_bytes",
            "invalid_packets",
            "input_gaps",
            "ignored_inputs",
        ])

    def get_sequence(self):
        sequence = self.packet_sequence
        self.packet_sequence = next_sequence(sequence)
        return sequence

    def send(self, data, address):
        try:
            sent = self.sock.sendto(data, address)
        except OSError:
            return False

        self.bytes_sent += sent
        self.packets_sent += 1
        return True

    def allocate_player_id(self):
        for player_id in range(1, self.max_players + 1):
            if player_id not in self.game.players:
                return player_id

        return None

    def handle_join(self, packet, address, now):
        if address in self.sessions:
            session = self.sessions[address]
            session.last_seen = now

        else:
            if len(self.sessions) >= self.max_players:
                self.send(
                    encode_full(self.get_sequence()),
                    address,
                )
                return

            player_id = self.allocate_player_id()

            session = Session(
                player_id=player_id,
                address=address,
                last_seen=now,
            )

            self.sessions[address] = session

            self.game.add_player(
                player_id,
                packet["name"],
            )

            print(
                f"[JOIN] Player {player_id}: "
                f"{packet['name']} from {address}",
                flush=True,
            )

        self.send(
            encode_welcome(
                self.get_sequence(),
                session.player_id,
                TICK_RATE,
                ARENA_WIDTH,
                ARENA_HEIGHT,
            ),
            address,
        )

    def handle_input(self, packet, address, now):
        session = self.sessions.get(address)

        if session is None:
            return

        if packet["player_id"] != session.player_id:
            self.invalid_packets += 1
            return

        session.last_seen = now
        accepted = False

        for sequence, direction in packet["records"]:
            previous = session.last_input_sequence

            if previous is not None:
                if not is_newer(sequence, previous):
                    session.ignored_inputs += 1
                    continue

                session.input_gaps += sequence_gap(
                    sequence,
                    previous,
                )

            if self.game.set_direction(
                session.player_id,
                direction,
            ):
                session.last_input_sequence = sequence
                accepted = True

        if accepted:
            session.client_time = packet["client_time"]

    def remove_session(self, address, reason):
        session = self.sessions.pop(address, None)

        if session is None:
            return

        self.game.remove_player(session.player_id)

        print(
            f"[DISCONNECT] Player {session.player_id}: "
            f"{reason}",
            flush=True,
        )

    def handle_leave(self, packet, address):
        session = self.sessions.get(address)

        if (
            session is not None
            and packet["player_id"] == session.player_id
        ):
            self.remove_session(address, "clean exit")

    def handle_packet(self, data, address, now=None):
        if now is None:
            now = time.monotonic()

        try:
            packet = decode_packet(data)
        except ProtocolError:
            self.invalid_packets += 1
            return

        packet_type = packet["type"]

        if packet_type == PacketType.JOIN:
            self.handle_join(packet, address, now)

        elif packet_type == PacketType.INPUT:
            self.handle_input(packet, address, now)

        elif packet_type == PacketType.READY:
            session = self.sessions.get(address)

            if (
                session is not None
                and session.player_id == packet["player_id"]
            ):
                session.last_seen = now
                self.game.mark_ready(session.player_id)

        elif packet_type == PacketType.LEAVE:
            self.handle_leave(packet, address)

    def receive_packets(self):
        for _ in range(256):
            try:
                data, address = self.sock.recvfrom(
                    BUFFER_SIZE
                )
            except BlockingIOError:
                break
            except ConnectionResetError:
                continue

            self.handle_packet(data, address)

    def check_disconnects(self, now):
        for address, session in list(
            self.sessions.items()
        ):
            if now - session.last_seen >= DISCONNECT_TIMEOUT:
                self.remove_session(address, "timeout")

    def broadcast_snapshot(self):
        players = self.game.get_players()

        snapshot_id = self.snapshot_id
        self.snapshot_id = next_sequence(snapshot_id)

        for address, session in self.sessions.items():
            last_input = session.last_input_sequence

            if last_input is None:
                last_input = 65535

            data = encode_snapshot(
                self.get_sequence(),
                snapshot_id,
                self.game.tick,
                last_input,
                session.client_time,
                players,
                self.game.coin,
                match_state=self.game.match_state(),
            )

            if self.send(data, address):
                self.snapshot_packets += 1
                self.snapshot_bytes += len(data)

    def log_positions(self):
        timestamp = time.time()
        phase = self.game.match_state()[0]

        for player in self.game.players.values():
            self.trace_logger.writerow([
                timestamp,
                self.game.tick,
                self.game.round_id,
                phase,
                player.id,
                round(player.x, 6),
                round(player.y, 6),
                player.score,
            ])

        if self.game.tick % TICK_RATE == 0:
            self.trace_file.flush()

    def log_tick(self, duration_ms):
        self.logger.writerow([
            time.time(),
            self.game.tick,
            len(self.sessions),
            round(duration_ms, 6),
            self.snapshot_packets,
            self.snapshot_bytes,
            self.snapshot_bytes + self.snapshot_packets * 28,
            self.invalid_packets,
            sum(
                s.input_gaps
                for s in self.sessions.values()
            ),
            sum(
                s.ignored_inputs
                for s in self.sessions.values()
            ),
        ])

        if self.game.tick % TICK_RATE == 0:
            self.log_file.flush()

    def run(self):
        self.running = True

        tick_interval = 1 / TICK_RATE
        snapshot_interval = 1 / SNAPSHOT_RATE

        next_tick = time.monotonic()
        next_snapshot = next_tick

        print(
            f"[SERVER] Listening on "
            f"{self.address[0]}:{self.address[1]}",
            flush=True,
        )

        print(
            f"[SERVER] Tick rate: {TICK_RATE} Hz | "
            f"Snapshots: {SNAPSHOT_RATE} Hz",
            flush=True,
        )

        print(
            f"[SERVER] Waiting for {self.min_players} players...",
            flush=True,
        )

        try:
            while self.running:
                self.receive_packets()

                now = time.monotonic()

                if now >= next_tick:
                    round_before = self.game.round_id
                    finished_before = self.game.finished

                    start = time.perf_counter()

                    self.check_disconnects(now)
                    self.game.update()

                    duration_ms = (
                        time.perf_counter() - start
                    ) * 1000

                    self.log_tick(duration_ms)
                    self.log_positions()

                    if self.game.round_id != round_before:
                        print(
                            "[MATCH] Match started",
                            flush=True,
                        )

                    if self.game.finished and not finished_before:
                        print(
                            f"[MATCH] Finished. Winners: "
                            f"{self.game.get_winners()}",
                            flush=True,
                        )

                    next_tick += tick_interval

                    if now - next_tick > tick_interval * 5:
                        next_tick = now + tick_interval

                if now >= next_snapshot:
                    self.broadcast_snapshot()

                    next_snapshot += snapshot_interval

                    if next_snapshot <= now:
                        next_snapshot = now + snapshot_interval

                sleep_time = min(
                    next_tick,
                    next_snapshot,
                ) - time.monotonic()

                if sleep_time > 0:
                    time.sleep(min(sleep_time, 0.002))

        except KeyboardInterrupt:
            print("\n[SERVER] Stopping...")

        finally:
            self.close()

    def close(self):
        if self.closed:
            return

        self.running = False
        self.closed = True

        self.log_file.flush()
        self.log_file.close()
        self.trace_file.flush()
        self.trace_file.close()
        self.sock.close()


def main():
    parser = argparse.ArgumentParser(
        description="LAN multiplayer UDP server"
    )

    parser.add_argument("--host", default=SERVER_HOST)
    parser.add_argument("--port", type=int, default=SERVER_PORT)

    parser.add_argument(
        "--max-players",
        type=int,
        default=MAX_PLAYERS,
    )

    parser.add_argument(
        "--log",
        default="results/server_metrics.csv",
    )

    parser.add_argument(
        "--min-players",
        type=int,
        choices=(2, 3, 4),
        default=MIN_PLAYERS,
        help="Minimum players required to start a match",
    )

    args = parser.parse_args()

    if not args.min_players <= args.max_players <= 255:
        parser.error("Maximum players must be between the minimum and 255")

    server = GameServer(
        host=args.host,
        port=args.port,
        max_players=args.max_players,
        min_players=args.min_players,
        log_path=args.log,
    )

    server.run()


if __name__ == "__main__":
    main()
