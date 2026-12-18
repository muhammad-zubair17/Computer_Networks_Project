"""Pygame multiplayer UDP client."""

import argparse
import socket
import time
from collections import deque

import pygame

from interpolation import SnapshotInterpolator
from telemetry import ClientTelemetry

from config import *
from protocol import (
    PacketType,
    ProtocolError,
    encode_join,
    encode_input,
    encode_leave,
    encode_ready,
    decode_packet,
    next_sequence,
    is_newer,
    sequence_gap,
)


class GameClient:
    def __init__(self, host, port, name, mode="interpolation"):
        self.address = (socket.gethostbyname(host), port)
        self.name = name
        self.mode = mode
        self.interpolator = SnapshotInterpolator()
        self.render_mode = "buffering"
        self.rendered_players = {}
        self.telemetry = None

        self.sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM,
        )

        self.sock.setblocking(False)

        self.player_id = None
        self.packet_sequence = 0
        self.input_sequence = 0

        self.input_history = deque(
            maxlen=INPUT_HISTORY_SIZE
        )

        self.players = {}
        self.coin = None
        self.last_snapshot = None
        self.last_received = time.monotonic()

        self.received_snapshots = 0
        self.missing_snapshots = 0
        self.ignored_snapshots = 0

        self.rtt = 0
        self.rtt_samples = deque(maxlen=30)
        self.last_rtt_refresh = 0
        self.last_echoed_time = None
        self.phase = 0
        self.round_id = None
        self.remaining_ticks = MATCH_DURATION * TICK_RATE
        self.ready_count = 0
        self.ready_requested = False
        self.server_tick = 0
        self.match_start_tick = None
        self.running = True
        self.status = "Connecting"

        self.width = ARENA_WIDTH
        self.height = ARENA_HEIGHT
        self.tick_rate = TICK_RATE

    def get_sequence(self):
        sequence = self.packet_sequence
        self.packet_sequence = next_sequence(sequence)
        return sequence

    def send(self, data):
        self.sock.sendto(data, self.address)

    def connect(self):
        for attempt in range(JOIN_MAX_ATTEMPTS):
            self.send(
                encode_join(
                    self.get_sequence(),
                    self.name,
                )
            )

            deadline = (
                time.monotonic() + JOIN_RETRY_INTERVAL
            )

            while time.monotonic() < deadline:
                try:
                    data, address = self.sock.recvfrom(
                        BUFFER_SIZE
                    )
                except BlockingIOError:
                    time.sleep(0.005)
                    continue
                except ConnectionResetError:
                    time.sleep(0.005)
                    continue

                if address != self.address:
                    continue

                try:
                    packet = decode_packet(data)
                except ProtocolError:
                    continue

                if packet["type"] == PacketType.FULL:
                    self.status = "Server full"
                    return False

                if packet["type"] == PacketType.WELCOME:
                    self.player_id = packet["player_id"]
                    self.width = packet["width"]
                    self.height = packet["height"]
                    self.tick_rate = packet["tick_rate"]

                    self.interpolator = SnapshotInterpolator(
                        tick_rate=self.tick_rate
                    )
                    self.last_received = time.monotonic()
                    self.status = "Connected"

                    print(
                        f"[CLIENT] Connected as player "
                        f"{self.player_id}"
                    )

                    return True

            print(
                f"[CLIENT] Join attempt "
                f"{attempt + 1} timed out"
            )

        self.status = "Connection failed"
        return False

    def send_input(self, direction):
        sequence = self.input_sequence

        self.input_sequence = next_sequence(sequence)

        self.input_history.append(
            (sequence, direction)
        )

        client_time = (
            int(time.monotonic() * 1000) & 0xFFFFFFFF
        )

        self.send(
            encode_input(
                self.get_sequence(),
                self.player_id,
                client_time,
                self.input_history,
            )
        )

    def receive_packets(self):
        for _ in range(256):
            try:
                data, address = self.sock.recvfrom(
                    BUFFER_SIZE
                )
            except BlockingIOError:
                break
            except ConnectionResetError:
                break

            if address != self.address:
                continue

            try:
                packet = decode_packet(data)
            except ProtocolError:
                continue

            if packet["type"] != PacketType.SNAPSHOT:
                continue

            self.handle_snapshot(packet)

    def measurement_state(self, now):
        if self.mode == "interpolation" and self.phase == 1:
            players, mode = self.interpolator.preview(now)
            target = self.interpolator.target_tick(now)
        else:
            players = self.players
            mode = "direct"
            target = self.server_tick

        players = {
            pid: dict(player)
            for pid, player in players.items()
            if pid in self.players
        }

        return players, target, mode

    def render_state(self, now=None):
        if now is None:
            now = time.monotonic()

        if self.mode == "interpolation" and self.phase == 1:
            players, mode = self.interpolator.render(now)
            target = self.interpolator.target_tick(now)
        else:
            players = self.players
            mode = "direct"
            target = self.server_tick

        self.rendered_players = {
            pid: player
            for pid, player in players.items()
            if pid in self.players
        }

        self.render_mode = mode

        if self.telemetry is not None:
            self.telemetry.frame(
                self,
                now,
                self.rendered_players,
                target,
                mode,
            )

    def handle_snapshot(self, packet):
        snapshot_id = packet["snapshot_id"]

        if self.last_snapshot is not None:
            if not is_newer(
                snapshot_id,
                self.last_snapshot,
            ):
                self.ignored_snapshots += 1
                return

            self.missing_snapshots += sequence_gap(
                snapshot_id,
                self.last_snapshot,
            )

        received_at = time.monotonic()

        before = {}
        previous_round = self.round_id
        previous_phase = self.phase

        if self.telemetry is not None:
            before, _, _ = self.measurement_state(
                received_at
            )

        self.interpolator.add_snapshot(
            packet,
            received_at=received_at,
        )

        self.last_snapshot = snapshot_id
        self.received_snapshots += 1
        self.last_received = time.monotonic()

        self.players = {
            player["id"]: player
            for player in packet["players"]
        }

        self.coin = packet["coin"]
        self.server_tick = packet["server_tick"]

        self.phase = packet.get("phase", 0)
        new_round = packet.get("round_id", 0)

        if new_round != self.round_id:
            self.round_id = new_round
            self.ready_requested = False

        if self.phase != 2:
            self.ready_requested = False

        self.remaining_ticks = packet.get(
            "remaining_ticks",
            MATCH_DURATION * self.tick_rate,
        )

        self.ready_count = packet.get("ready_count", 0)

        if (
            self.match_start_tick is None
            and self.phase == 1
        ):
            self.match_start_tick = self.server_tick

        echoed_time = packet["echoed_client_time"]

        if echoed_time and echoed_time != self.last_echoed_time:
            self.last_echoed_time = echoed_time
            current_time = (
                int(time.monotonic() * 1000)
                & 0xFFFFFFFF
            )

            sample = (
                current_time - echoed_time
            ) & 0xFFFFFFFF

            self.rtt_samples.append(sample)

            now = time.monotonic()

            if now - self.last_rtt_refresh >= 1.0:
                self.rtt = round(
                    sum(self.rtt_samples) / len(self.rtt_samples)
                )
                self.last_rtt_refresh = now

        if self.telemetry is not None:
            after, target, mode = self.measurement_state(
                received_at
            )

            if (
                previous_round != self.round_id
                or previous_phase != 1
                or self.phase != 1
            ):
                before = {}

            self.telemetry.snapshot(
                self,
                received_at,
                before,
                after,
                target,
                mode,
            )

    def packet_loss(self):
        total = (
            self.received_snapshots
            + self.missing_snapshots
        )

        if not total:
            return 0

        return self.missing_snapshots / total * 100

    def remaining_time(self):
        return max(
            0, self.remaining_ticks / self.tick_rate
        )

    def get_direction(self):
        keys = pygame.key.get_pressed()
        direction = 0

        if keys[pygame.K_w] or keys[pygame.K_UP]:
            direction |= MOVE_UP

        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            direction |= MOVE_DOWN

        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            direction |= MOVE_LEFT

        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            direction |= MOVE_RIGHT

        return direction

    def run(self):
        pygame.init()

        screen = pygame.display.set_mode(
            (self.width + 260, self.height + 100)
        )

        pygame.display.set_caption(
            f"LAN Coin Rush - {self.name}"
        )

        clock = pygame.time.Clock()

        title_font = pygame.font.SysFont(
            "Segoe UI", 25, bold=True
        )

        font = pygame.font.SysFont("Segoe UI", 17)
        small_font = pygame.font.SysFont("Segoe UI", 14)

        def text(value, x, y, color=TEXT_COLOR, f=font):
            screen.blit(
                f.render(str(value), True, color),
                (x, y),
            )

        next_input = time.monotonic()

        try:
            while self.running:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        self.running = False

                    elif event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            self.running = False

                        elif event.key == pygame.K_r:
                            if self.phase == 2:
                                self.ready_requested = True

                now = time.monotonic()

                if now >= next_input:
                    self.send_input(
                        self.get_direction()
                    )

                    if self.ready_requested and self.phase == 2:
                        self.send(
                            encode_ready(
                                self.get_sequence(),
                                self.player_id,
                            )
                        )

                    next_input += 1 / INPUT_RATE

                    if next_input <= now:
                        next_input = now + 1 / INPUT_RATE

                self.receive_packets()

                self.render_state()

                silence = now - self.last_received

                if silence >= DISCONNECT_TIMEOUT:
                    self.status = "Disconnected"
                elif silence >= MAX_EXTRAPOLATION:
                    self.status = "Connection unstable"
                else:
                    self.status = "Connected"

                screen.fill(BACKGROUND_COLOR)

                text(
                    "LAN COIN RUSH",
                    20, 12,
                    f=title_font,
                )

                text(
                    f"Player {self.player_id} | {self.name}",
                    20, 43,
                    (148, 163, 184),
                )

                arena = pygame.Rect(
                    10, 75,
                    self.width,
                    self.height,
                )

                pygame.draw.rect(
                    screen, ARENA_COLOR, arena
                )

                for x in range(0, self.width, 40):
                    pygame.draw.line(
                        screen,
                        GRID_COLOR,
                        (x + 10, 75),
                        (x + 10, 75 + self.height),
                    )

                for y in range(0, self.height, 40):
                    pygame.draw.line(
                        screen,
                        GRID_COLOR,
                        (10, y + 75),
                        (10 + self.width, y + 75),
                    )

                if self.coin is not None:
                    cx = self.coin[0] + 10
                    cy = self.coin[1] + 75

                    pygame.draw.circle(
                        screen,
                        (161, 98, 7),
                        (cx, cy),
                        COIN_RADIUS + 4,
                    )

                    pygame.draw.circle(
                        screen,
                        COIN_COLOR,
                        (cx, cy),
                        COIN_RADIUS,
                    )

                for player_id, player in self.rendered_players.items():
                    if player_id not in self.players:
                        continue
                    color = PLAYER_COLORS[
                        (player_id - 1) % len(PLAYER_COLORS)
                    ]

                    x = round(player["x"]) + 10
                    y = round(player["y"]) + 75

                    pygame.draw.circle(
                        screen,
                        color,
                        (x, y),
                        PLAYER_RADIUS,
                    )

                    if player_id == self.player_id:
                        pygame.draw.circle(
                            screen,
                            TEXT_COLOR,
                            (x, y),
                            PLAYER_RADIUS + 4,
                            2,
                        )

                    label = small_font.render(
                        f"P{player_id}",
                        True,
                        TEXT_COLOR,
                    )

                    screen.blit(
                        label,
                        label.get_rect(
                            center=(x, y - 26)
                        ),
                    )

                sx = self.width + 30

                text("MATCH", sx, 85, f=title_font)

                remaining = (
                    self.remaining_ticks + self.tick_rate - 1
                ) // self.tick_rate

                text(
                    f"Time: {remaining // 60:02d}:"
                    f"{remaining % 60:02d}",
                    sx, 125,
                )

                text(
                    f"Players: {len(self.players)}",
                    sx, 155,
                )

                text("LEADERBOARD", sx, 205, f=title_font)

                ranked = sorted(
                    self.players.values(),
                    key=lambda p: (-p["score"], p["id"]),
                )

                for index, player in enumerate(ranked):
                    player_id = player["id"]

                    color = PLAYER_COLORS[
                        (player_id - 1) % len(PLAYER_COLORS)
                    ]

                    y = 245 + index * 23

                    pygame.draw.circle(
                        screen, color, (sx + 7, y + 9), 6
                    )

                    label = f"Player {player_id}"

                    if player_id == self.player_id:
                        label += " (You)"

                    text(label, sx + 20, y, f=small_font)

                    text(
                        player["score"],
                        sx + 190, y,
                        f=small_font,
                    )

                text("NETWORK", sx, 535, f=title_font)

                status_color = (
                    (74, 222, 128)
                    if self.status == "Connected"
                    else (248, 113, 113)
                )

                text(
                    self.status,
                    sx, 570,
                    status_color,
                    small_font,
                )

                text(
                    f"RTT: {self.rtt} ms",
                    sx, 595,
                    f=small_font,
                )

                text(
                    f"Snapshot loss: {self.packet_loss():.1f}%",
                    sx, 615,
                    f=small_font,
                )

                text(
                    f"Mode: {self.render_mode.capitalize()}",
                    sx, 635,
                    f=small_font,
                )

                if self.phase == 0:
                    message = (
                        f"Waiting for players "
                        f"({len(self.players)} connected)"
                    )
                elif self.phase == 2:
                    if ranked:
                        highest = ranked[0]["score"]

                        winners = [
                            f"P{p['id']}"
                            for p in ranked
                            if p["score"] == highest
                        ]

                        if len(winners) > 1:
                            message = (
                                "Match over | Draw: "
                                + ", ".join(winners)
                            )
                        else:
                            message = (
                                "Match over | Winner: "
                                + winners[0]
                            )
                    else:
                        message = "Match over"
                else:
                    message = None

                if message:
                    overlay = pygame.Surface(
                        (self.width, 110),
                        pygame.SRCALPHA,
                    )

                    overlay.fill((15, 23, 42, 220))

                    screen.blit(
                        overlay,
                        (10, 75 + self.height // 2 - 55),
                    )

                    label = title_font.render(
                        message, True, TEXT_COLOR
                    )

                    screen.blit(
                        label,
                        label.get_rect(
                            center=(
                                arena.centerx,
                                arena.centery - 20,
                            )
                        ),
                    )

                    if self.phase == 2:
                        replay_text = (
                            "Waiting for other players"
                            if self.ready_requested
                            else "Press R to play again"
                        )

                        replay_text += (
                            f" | Ready: {self.ready_count}/"
                            f"{len(self.players)}"
                        )

                        label = font.render(
                            replay_text, True, COIN_COLOR
                        )

                        screen.blit(
                            label,
                            label.get_rect(
                                center=(
                                    arena.centerx,
                                    arena.centery + 20,
                                )
                            ),
                        )

                text(
                    "WASD / Arrow keys: Move | ESC: Exit",
                    20,
                    self.height + 78,
                    (148, 163, 184),
                    small_font,
                )

                pygame.display.flip()
                clock.tick(FPS)

        finally:
            self.close()
            pygame.quit()

    def close(self):
        if self.player_id is not None:
            try:
                self.send(
                    encode_leave(
                        self.get_sequence(),
                        self.player_id,
                    )
                )
            except OSError:
                pass

        self.sock.close()

        if self.telemetry is not None:
            self.telemetry.close()


def main():
    parser = argparse.ArgumentParser(
        description="LAN Coin Rush client"
    )

    parser.add_argument(
        "--host",
        default=DEFAULT_SERVER_IP,
    )

    parser.add_argument(
        "--port",
        type=int,
        default=SERVER_PORT,
    )

    parser.add_argument(
        "--name",
        default="Player",
    )

    parser.add_argument(
        "--mode",
        choices=["direct", "interpolation"],
        default="interpolation",
        help="Select network rendering mode",
    )

    parser.add_argument(
        "--log",
        default=None,
        help="Optional client telemetry CSV",
    )

    args = parser.parse_args()

    client = GameClient(
        args.host,
        args.port,
        args.name,
        mode=args.mode,
    )

    if args.log:
        client.telemetry = ClientTelemetry(args.log)

    if not client.connect():
        print(f"[CLIENT] {client.status}")
        client.close()
        return

    client.run()


if __name__ == "__main__":
    main()
