"""Analyze recorded multiplayer network experiments."""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from metrics import summarize, bandwidth_kbps
from config import TICK_RATE


def add_statistics(result, prefix, values):
    values = pd.Series(values).dropna().tolist()

    for key, value in summarize(values).items():
        result[f"{prefix}_{key}"] = value


def calculate_position_errors(frames, trace):
    errors = []

    for (round_id, player_id), group in frames.groupby(
        ["round_id", "player_id"]
    ):
        reference = trace[
            (trace["round_id"] == round_id)
            & (trace["player_id"] == player_id)
        ].sort_values("server_tick")

        if reference.empty:
            continue

        ticks = reference["server_tick"].to_numpy()
        targets = group["target_tick"].to_numpy()

        valid = (
            (targets >= ticks.min())
            & (targets <= ticks.max())
        )

        if not valid.any():
            continue

        targets = targets[valid]

        expected_x = np.interp(
            targets, ticks, reference["x"]
        )

        expected_y = np.interp(
            targets, ticks, reference["y"]
        )

        actual_x = group["x"].to_numpy()[valid]
        actual_y = group["y"].to_numpy()[valid]

        errors.extend(
            np.hypot(
                actual_x - expected_x,
                actual_y - expected_y,
            ).tolist()
        )

    return errors


def analyze_trial(directory):
    trial = pd.read_csv(directory / "trial.csv").iloc[0]

    server = pd.read_csv(directory / "server.csv")

    trace = pd.read_csv(
        directory / "server_positions.csv"
    )

    files = sorted(directory.glob("*/bot_*.csv"))

    if len(files) != int(trial["players"]):
        raise RuntimeError(
            f"Missing bot telemetry: {directory}"
        )

    clients = []

    for filename in files:
        data = pd.read_csv(filename)

        data = data[data["phase"] == 1].copy()

        if data.empty:
            raise RuntimeError(
                f"No active match records: {filename}"
            )

        clients.append(data)

    start = max(
        data["timestamp"].min()
        for data in clients
    )

    end = min(
        data["timestamp"].max()
        for data in clients
    )

    if end <= start:
        raise RuntimeError(
            f"No common observation window: {directory}"
        )

    data = pd.concat(clients, ignore_index=True)

    data = data[
        data["timestamp"].between(start, end)
    ].copy()

    if data.empty:
        raise RuntimeError("Empty common observation window")

    first_tick = int(data["server_tick"].min())
    last_tick = int(data["server_tick"].max())

    server = server[
        server["tick"].between(first_tick, last_tick)
        & (server["players"] == int(trial["players"]))
    ].copy()

    if len(server) < 2:
        raise RuntimeError("Insufficient server measurements")

    duration = (
        server["timestamp"].iloc[-1]
        - server["timestamp"].iloc[0]
    )

    wire_bytes = (
        server["snapshot_wire_bytes"].iloc[-1]
        - server["snapshot_wire_bytes"].iloc[0]
    )

    packets = (
        server["snapshot_packets"].iloc[-1]
        - server["snapshot_packets"].iloc[0]
    )

    results = []

    for mode, group in data.groupby("mode"):
        snapshots = group[group["event"] == "snapshot"]
        frames = group[group["event"] == "frame"]

        if snapshots.empty or frames.empty:
            raise RuntimeError(
                f"Incomplete measurements for {mode}"
            )

        # Network and frame metrics are repeated per player.
        # Deduplicate to avoid counting the same event repeatedly.
        arrivals = snapshots.drop_duplicates(
            ["client_id", "timestamp"]
        )

        frame_events = frames.drop_duplicates(
            ["client_id", "timestamp"]
        )

        result = trial.to_dict()

        result.update({
            "scenario": directory.parent.name,
            "run": directory.name,
            "mode": mode,
            "observation_s": end - start,
            "server_observation_s": duration,
            "aggregate_kbps": bandwidth_kbps(
                wire_bytes, duration
            ),
            "per_client_kbps": bandwidth_kbps(
                wire_bytes, duration
            ) / trial["players"],
            "snapshot_packets_per_s": packets / duration,
            "tick_overrun_pct": (
                server["tick_duration_ms"]
                > 1000 / TICK_RATE
            ).mean() * 100,
            "mean_snapshot_gap_pct": (
                arrivals["snapshot_gap_pct"].mean()
            ),
            "stall_pct": (
                frame_events["stall_ms"].sum()
                / max(
                    frame_events["frame_interval_ms"].sum(),
                    0.000001,
                ) * 100
            ),
        })

        add_statistics(
            result,
            "tick_ms",
            server["tick_duration_ms"],
        )

        add_statistics(
            result,
            "correction_px",
            snapshots["correction_px"],
        )

        add_statistics(
            result,
            "position_error_px",
            calculate_position_errors(frames, trace),
        )

        add_statistics(
            result,
            "rtt_ms",
            arrivals.loc[
                arrivals["rtt_ms"] > 0,
                "rtt_ms",
            ],
        )

        add_statistics(
            result,
            "arrival_interval_ms",
            arrivals["arrival_interval_ms"],
        )

        results.append(result)

    return results


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input",
        default="results/experiments",
    )

    parser.add_argument(
        "--output",
        default="results/analysis",
    )

    args = parser.parse_args()

    source = Path(args.input)
    output = Path(args.output)

    output.mkdir(parents=True, exist_ok=True)

    trials = sorted(source.rglob("trial.csv"))

    if not trials:
        raise RuntimeError("No experiment trials found")

    results = []

    for trial in trials:
        print(f"[ANALYSIS] {trial.parent}")
        results.extend(analyze_trial(trial.parent))

    summary = pd.DataFrame(results)

    summary.to_csv(
        output / "trial_summary.csv",
        index=False,
    )

    grouped = summary.groupby(
        [
            "scenario",
            "mode",
            "players",
            "delay_ms",
            "jitter_ms",
            "loss_pct",
        ],
        as_index=False,
    ).mean(numeric_only=True)

    grouped.to_csv(
        output / "scenario_summary.csv",
        index=False,
    )

    columns = [
        "scenario",
        "mode",
        "correction_px_mean",
        "correction_px_p95",
        "position_error_px_mean",
        "rtt_ms_mean",
        "per_client_kbps",
        "tick_ms_mean",
        "stall_pct",
    ]

    print(
        grouped[columns].round(4).to_string(index=False)
    )

    print(f"\n[ANALYSIS] Processed {len(trials)} trials")
    print(f"[ANALYSIS] Results saved to {output}")


if __name__ == "__main__":
    main()
