"""Automated UDP players for multiplayer experiments."""

import argparse
import random
import time
import threading

from client import GameClient
from telemetry import ClientTelemetry
from pathlib import Path

from config import (
    DEFAULT_SERVER_IP,
    SERVER_PORT,
    INPUT_RATE,
    FPS,
    MOVE_UP,
    MOVE_DOWN,
    MOVE_LEFT,
    MOVE_RIGHT,
)

from protocol import encode_ready


class Bot(GameClient):
    def __init__(
        self,
        host,
        port,
        name,
        mode="interpolation",
        seed=None,
        strategy="random",
    ):
        super().__init__(host, port, name, mode)

        self.random = random.Random(seed)
        self.strategy = strategy
        self.direction = 0
        self.next_direction_change = 0

    def choose_direction(self, now):
        if self.strategy == "coin":
            player = self.players.get(self.player_id)

            if player is None or self.coin is None:
                return 0

            dx = self.coin[0] - player["x"]
            dy = self.coin[1] - player["y"]

            direction = 0

            if dx > 3:
                direction |= MOVE_RIGHT
            elif dx < -3:
                direction |= MOVE_LEFT

            if dy > 3:
                direction |= MOVE_DOWN
            elif dy < -3:
                direction |= MOVE_UP

            return direction

        if now >= self.next_direction_change:
            self.direction = self.random.choice([
                0,
                MOVE_UP,
                MOVE_DOWN,
                MOVE_LEFT,
                MOVE_RIGHT,
                MOVE_UP | MOVE_LEFT,
                MOVE_UP | MOVE_RIGHT,
                MOVE_DOWN | MOVE_LEFT,
                MOVE_DOWN | MOVE_RIGHT,
            ])

            self.next_direction_change = (
                now + self.random.uniform(0.3, 1.5)
            )

        return self.direction

    def run_bot(self, duration, stop_event):
        try:
            if not self.connect():
                print(
                    f"[BOT] {self.name}: {self.status}",
                    flush=True,
                )
                return False

            started = time.monotonic()
            next_input = started
            next_frame = started

            while not stop_event.is_set():
                now = time.monotonic()

                if now - started >= duration:
                    break

                self.receive_packets()

                if now >= next_input:
                    direction = self.choose_direction(now)

                    self.send_input(direction)

                    if self.phase == 2:
                        self.send(
                            encode_ready(
                                self.get_sequence(),
                                self.player_id,
                            )
                        )

                    next_input += 1 / INPUT_RATE

                    if next_input <= now:
                        next_input = now + 1 / INPUT_RATE

                if now >= next_frame:
                    self.render_state()

                    next_frame += 1 / FPS

                    if next_frame <= now:
                        next_frame = now + 1 / FPS

                stop_event.wait(0.002)

            print(
                f"[BOT] {self.name} | "
                f"Snapshots: {self.received_snapshots} | "
                f"Loss: {self.packet_loss():.2f}% | "
                f"RTT: {self.rtt} ms",
                flush=True,
            )

            return True

        except OSError as error:
            print(
                f"[BOT] {self.name}: {error}",
                flush=True,
            )
            return False

        finally:
            self.close()


def main():
    parser = argparse.ArgumentParser(
        description="Automated LAN game clients"
    )

    parser.add_argument("--host", default=DEFAULT_SERVER_IP)
    parser.add_argument("--port", type=int, default=SERVER_PORT)
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--duration", type=float, default=120)
    parser.add_argument("--seed", type=int, default=42)

    parser.add_argument(
        "--mode",
        choices=["direct", "interpolation"],
        default="interpolation",
    )

    parser.add_argument(
        "--strategy",
        choices=["random", "coin"],
        default="random",
    )

    parser.add_argument(
        "--log-dir",
        default=None,
        help="Directory for individual bot telemetry",
    )

    args = parser.parse_args()

    if not 1 <= args.count <= 255:
        parser.error("Count must be between 1 and 255")

    if args.duration <= 0:
        parser.error("Duration must be positive")

    stop_event = threading.Event()
    threads = []
    outcomes = {}

    def worker(index):
        bot = Bot(
            args.host,
            args.port,
            f"Bot{index + 1}",
            mode=args.mode,
            seed=args.seed + index,
            strategy=args.strategy,
        )

        if args.log_dir:
            bot.telemetry = ClientTelemetry(
                Path(args.log_dir)
                / f"bot_{index + 1:02d}.csv"
            )

        outcomes[index] = bot.run_bot(
            args.duration,
            stop_event,
        )

    print(
        f"[BOTS] Starting {args.count} automated players",
        flush=True,
    )

    try:
        for index in range(args.count):
            thread = threading.Thread(
                target=worker,
                args=(index,),
            )

            threads.append(thread)
            thread.start()

        while any(thread.is_alive() for thread in threads):
            for thread in threads:
                thread.join(timeout=0.1)

    except KeyboardInterrupt:
        print("\n[BOTS] Stopping...")

    finally:
        stop_event.set()

        for thread in threads:
            thread.join()

    successful = sum(outcomes.values())

    print(
        f"[BOTS] Completed: {successful}/{args.count}",
        flush=True,
    )

    return 0 if successful == args.count else 1


if __name__ == "__main__":
    raise SystemExit(main())
