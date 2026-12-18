"""Automated multiplayer network experiments."""

import argparse
import csv
import random
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server import GameServer
from proxy import UDPProxy
from bot import Bot
from telemetry import ClientTelemetry


def run_trial(
    output,
    players,
    delay,
    jitter,
    loss,
    duration,
    seed,
    mixed=True,
):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)

    random.seed(seed)

    server = GameServer(
        host="127.0.0.1",
        port=0,
        max_players=max(4, players),
        log_path=str(output / "server.csv"),
    )

    proxy = UDPProxy(
        listen_host="127.0.0.1",
        listen_port=0,
        server_host="127.0.0.1",
        server_port=server.address[1],
        delay_ms=delay,
        jitter_ms=jitter,
        loss=loss,
        seed=seed,
    )

    server_thread = threading.Thread(target=server.run)
    proxy_thread = threading.Thread(target=proxy.run)

    stop_event = threading.Event()
    start_event = threading.Event()

    outcomes = {}
    threads = []

    def worker(index):
        mode = (
            "direct"
            if mixed and index % 2 == 0
            else "interpolation"
        )

        bot = Bot(
            "127.0.0.1",
            proxy.address[1],
            f"Bot{index + 1}",
            mode=mode,
            seed=seed + index,
        )

        bot.telemetry = ClientTelemetry(
            output / mode / f"bot_{index + 1:02d}.csv"
        )

        start_event.wait()

        outcomes[index] = bot.run_bot(
            duration,
            stop_event,
        )

    print(
        f"\n[TRIAL] {output.name} | "
        f"Players={players} | "
        f"Delay={delay}ms | "
        f"Jitter={jitter}ms | "
        f"Loss={loss}% | Seed={seed}",
        flush=True,
    )

    server_thread.start()
    proxy_thread.start()

    try:
        time.sleep(0.2)

        for index in range(players):
            thread = threading.Thread(
                target=worker,
                args=(index,),
            )

            threads.append(thread)
            thread.start()

        start_event.set()

        while any(t.is_alive() for t in threads):
            for thread in threads:
                thread.join(timeout=0.1)

    finally:
        stop_event.set()
        start_event.set()

        for thread in threads:
            thread.join()

        # Allow delayed LEAVE packets to reach the server.
        time.sleep(max(0.5, (delay + jitter) / 1000 + 0.2))

        proxy.running = False
        proxy_thread.join()

        server.running = False
        server_thread.join()

    successful = sum(outcomes.values())

    with (output / "trial.csv").open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.writer(file)

        writer.writerow([
            "players",
            "delay_ms",
            "jitter_ms",
            "loss_pct",
            "duration_s",
            "seed",
            "successful_bots",
            "upstream_received",
            "upstream_dropped",
            "downstream_received",
            "downstream_dropped",
        ])

        writer.writerow([
            players,
            delay,
            jitter,
            loss,
            duration,
            seed,
            successful,
            proxy.upstream.received,
            proxy.upstream.dropped,
            proxy.downstream.received,
            proxy.downstream.dropped,
        ])

    print(
        f"[TRIAL] Completed: {successful}/{players}",
        flush=True,
    )

    if successful != players:
        raise RuntimeError("Incomplete trial")

    for filename in (
        "server.csv",
        "server_positions.csv",
        "trial.csv",
    ):
        if (output / filename).stat().st_size == 0:
            raise RuntimeError(
                f"Empty experiment file: {filename}"
            )


def build_scenarios(suite):
    scenarios = []

    if suite in ("normal", "all"):
        scenarios.append(
            ("S1_normal", 4, 0, 0, 0)
        )

    if suite in ("delay", "all"):
        for delay in (0, 50, 100, 200):
            for jitter in (0, 20):
                scenarios.append((
                    f"S2_delay{delay}_jitter{jitter}",
                    4,
                    delay,
                    jitter,
                    0,
                ))

    if suite in ("loss", "all"):
        for loss in (0, 5, 10, 20):
            scenarios.append((
                f"S3_loss{loss}",
                4,
                50,
                0,
                loss,
            ))

    if suite in ("load", "all"):
        for players in (4, 8, 12):
            scenarios.append((
                f"S4_load{players}",
                players,
                0,
                0,
                0,
            ))

    if suite in ("combined", "all"):
        scenarios.append((
            "combined_delay100_jitter20_loss5",
            4,
            100,
            20,
            5,
        ))

    if suite == "smoke":
        scenarios.append((
            "smoke",
            4,
            100,
            20,
            5,
        ))

    return scenarios


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--suite",
        choices=[
            "smoke",
            "normal",
            "delay",
            "loss",
            "load",
            "combined",
            "all",
        ],
        default="smoke",
    )

    parser.add_argument("--duration", type=float, default=30)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default="results/experiments")

    args = parser.parse_args()

    if args.duration <= 0 or args.repeats <= 0:
        parser.error("Duration and repeats must be positive")

    scenarios = build_scenarios(args.suite)

    total = len(scenarios) * args.repeats
    completed = 0

    print(f"[EXPERIMENTS] Total trials: {total}")

    for name, players, delay, jitter, loss in scenarios:
        for repeat in range(1, args.repeats + 1):
            output = (
                Path(args.output)
                / name
                / f"run_{repeat:02d}"
            )

            run_trial(
                output=output,
                players=players,
                delay=delay,
                jitter=jitter,
                loss=loss,
                duration=args.duration,
                seed=args.seed + repeat - 1,
                mixed=not name.startswith("S4"),
            )

            completed += 1

            print(
                f"[PROGRESS] {completed}/{total}",
                flush=True,
            )

    print("[EXPERIMENTS] All trials completed.")


if __name__ == "__main__":
    main()
