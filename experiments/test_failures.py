"""Network failure and authoritative input validation experiments."""

import argparse
import csv
import math
import random
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server import GameServer
from proxy import UDPProxy
from client import GameClient
from config import (
    PLAYER_SPEED,
    TICK_RATE,
    DISCONNECT_TIMEOUT,
    MOVE_RIGHT,
    MOVE_LEFT,
)
from protocol import encode_join, encode_input


def wait_until(predicate, timeout=5):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        if predicate():
            return True

        time.sleep(0.005)

    return predicate()


def write_csv(path, rows):
    if not rows:
        return

    with path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(rows[0])
        )

        writer.writeheader()
        writer.writerows(rows)


def network_failure(output, scenario, outage, seed):
    output.mkdir(parents=True, exist_ok=True)

    random.seed(seed)

    server = GameServer(
        host="127.0.0.1",
        port=0,
        log_path=output / "server.csv",
    )

    proxy = UDPProxy(
        listen_host="127.0.0.1",
        listen_port=0,
        server_host="127.0.0.1",
        server_port=server.address[1],
        seed=seed,
    )

    server_thread = threading.Thread(target=server.run)
    proxy_thread = threading.Thread(target=proxy.run)

    clients = []
    timeline = []

    server_thread.start()
    proxy_thread.start()

    try:
        for index in range(4):
            port = (
                proxy.address[1]
                if index == 0
                else server.address[1]
            )

            client = GameClient(
                "127.0.0.1",
                port,
                f"Failure{index + 1}",
            )

            clients.append(client)

            if not client.connect():
                raise RuntimeError("Client connection failed")

        victim = clients[0]
        victim_id = victim.player_id

        if not wait_until(lambda: server.game.started):
            raise RuntimeError("Match did not start")

        victim_address = next(
            address
            for address, session in server.sessions.items()
            if session.player_id == victim_id
        )

        started = time.monotonic()
        outage_start = 2.0
        outage_end = outage_start + outage

        interrupted = False
        restored = False
        disconnected_at = None
        recovered_at = None
        last_input = 0
        last_frame = 0
        received_before = 0
        modes = set()

        while True:
            now = time.monotonic()
            elapsed = now - started

            if elapsed >= outage_end + 3:
                break

            if elapsed >= outage_start and not interrupted:
                interrupted = True
                received_before = victim.received_snapshots

                if scenario == "abrupt":
                    victim.sock.close()
                else:
                    proxy.impairment.loss = 100

            if (
                scenario != "abrupt"
                and interrupted
                and not restored
                and elapsed >= outage_end
            ):
                proxy.impairment.loss = 0
                restored = True

            active_clients = (
                clients[1:]
                if scenario == "abrupt" and interrupted
                else clients
            )

            for client in active_clients:
                client.receive_packets()

            if now - last_input >= 1 / TICK_RATE:
                for client in active_clients:
                    client.send_input(MOVE_RIGHT)

                last_input = now

            present = victim_id in server.game.players

            if (
                interrupted
                and not present
                and disconnected_at is None
            ):
                disconnected_at = elapsed

            if now - last_frame >= 1 / 60:
                victim.render_state(now)

                mode = victim.render_mode

                if interrupted and not restored:
                    modes.add(mode)

                if (
                    restored
                    and present
                    and recovered_at is None
                    and victim.received_snapshots > received_before
                    and mode == "interpolating"
                    and victim.interpolator.recovery_start is None
                ):
                    recovered_at = elapsed

                timeline.append({
                    "elapsed_s": round(elapsed, 6),
                    "scenario": scenario,
                    "outage_active": int(
                        interrupted and not restored
                    ),
                    "server_has_client": int(present),
                    "server_players": len(server.game.players),
                    "render_mode": mode,
                    "received_snapshots": victim.received_snapshots,
                    "snapshot_silence_ms": round(
                        max(0, now - victim.last_received) * 1000,
                        3,
                    ),
                })

                last_frame = now

            time.sleep(0.002)

        timeout_s = (
            disconnected_at - outage_start
            if disconnected_at is not None else None
        )

        recovery_ms = (
            max(0, recovered_at - outage_end) * 1000
            if recovered_at is not None else None
        )

        if scenario == "short_outage":
            passed = (
                disconnected_at is None
                and recovered_at is not None
                and "extrapolating" in modes
                and "holding" in modes
            )
        else:
            passed = (
                timeout_s is not None
                and abs(timeout_s - DISCONNECT_TIMEOUT) <= 0.3
            )

        result = {
            "scenario": scenario,
            "seed": seed,
            "outage_s": outage,
            "disconnected": disconnected_at is not None,
            "disconnect_after_s": timeout_s,
            "recovery_ms": recovery_ms,
            "extrapolation_observed": "extrapolating" in modes,
            "holding_observed": "holding" in modes,
            "passed": passed,
        }

        write_csv(output / "timeline.csv", timeline)
        write_csv(output / "result.csv", [result])

        print(f"[S5] {result}", flush=True)

        return result

    finally:
        for client in clients:
            client.close()

        time.sleep(0.1)

        proxy.running = False
        proxy_thread.join()

        server.running = False
        server_thread.join()


def input_validation(output, seed):
    output.mkdir(parents=True, exist_ok=True)

    random.seed(seed)

    server = GameServer(
        host="127.0.0.1",
        port=0,
        log_path=output / "server.csv",
    )

    rows = []

    def record(test, measured, expected, passed):
        rows.append({
            "test": test,
            "seed": seed,
            "measured": measured,
            "expected": expected,
            "passed": bool(passed),
        })

    try:
        addresses = [
            ("127.0.0.1", 6100 + i)
            for i in range(4)
        ]

        for index, address in enumerate(addresses):
            server.handle_packet(
                encode_join(0, f"Test{index + 1}"),
                address,
                now=100,
            )

        address = addresses[0]
        session = server.sessions[address]
        player = server.game.players[session.player_id]

        player.x = 200
        player.y = 300

        server.handle_packet(
            encode_input(
                1, player.id, 1000, [(1, MOVE_RIGHT)]
            ),
            address,
            now=100,
        )

        # Corrupt a valid movement packet.
        packet = bytearray(
            encode_input(
                2, player.id, 1001, [(2, MOVE_RIGHT)]
            )
        )

        packet[-1] = 255

        before = server.invalid_packets

        server.handle_packet(
            bytes(packet), address, now=100
        )

        rejected = server.invalid_packets - before

        record(
            "invalid_direction",
            rejected,
            1,
            rejected == 1
            and player.direction == MOVE_RIGHT,
        )

        before = server.invalid_packets

        server.handle_packet(
            encode_input(
                3, 99, 1002, [(3, MOVE_LEFT)]
            ),
            address,
            now=100,
        )

        rejected = server.invalid_packets - before

        record(
            "spoofed_player_id",
            rejected,
            1,
            rejected == 1,
        )

        before = session.ignored_inputs

        for sequence in (1, 0):
            server.handle_packet(
                encode_input(
                    4, player.id, 1003,
                    [(sequence, MOVE_LEFT)],
                ),
                address,
                now=100,
            )

        ignored = session.ignored_inputs - before

        record(
            "duplicate_and_stale",
            ignored,
            2,
            ignored == 2
            and player.direction == MOVE_RIGHT,
        )

        x_before = player.x
        y_before = player.y

        for sequence in range(2, 1002):
            server.handle_packet(
                encode_input(
                    sequence,
                    player.id,
                    1004,
                    [(sequence, MOVE_RIGHT)],
                ),
                address,
                now=100,
            )

        displacement = math.hypot(
            player.x - x_before,
            player.y - y_before,
        )

        record(
            "movement_without_tick",
            displacement,
            0,
            displacement == 0,
        )

        server.game.update()

        displacement = math.hypot(
            player.x - x_before,
            player.y - y_before,
        )

        limit = PLAYER_SPEED / TICK_RATE

        record(
            "1000_inputs_single_tick",
            displacement,
            limit,
            displacement <= limit + 0.000001,
        )

        write_csv(output / "result.csv", rows)

        for row in rows:
            print(f"[S6] {row}", flush=True)

        return rows

    finally:
        server.close()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output", default="results/failures"
    )

    args = parser.parse_args()

    if args.repeats < 1:
        parser.error("Repeats must be positive")

    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)

    network_results = []
    validation_results = []

    for repeat in range(1, args.repeats + 1):
        seed = args.seed + repeat - 1

        for scenario, duration in (
            ("abrupt", 5),
            ("short_outage", 1),
            ("long_outage", 5),
        ):
            result = network_failure(
                root / scenario / f"run_{repeat:02d}",
                scenario,
                duration,
                seed,
            )

            network_results.append(result)

        validation_results.extend(
            input_validation(
                root / "input_validation" / f"run_{repeat:02d}",
                seed,
            )
        )

    write_csv(
        root / "network_failure_summary.csv",
        network_results,
    )

    write_csv(
        root / "input_validation_summary.csv",
        validation_results,
    )

    results = network_results + validation_results
    passed = sum(row["passed"] for row in results)

    print(f"[RESULT] Passed: {passed}/{len(results)}")

    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
