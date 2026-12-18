"""Generate network failure and recovery graphs."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input", default="results/failures"
    )

    parser.add_argument(
        "--output", default="results/graphs"
    )

    args = parser.parse_args()

    source = Path(args.input)
    output = Path(args.output)

    output.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update({
        "figure.figsize": (10, 5),
        "figure.dpi": 150,
        "font.size": 11,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    timeline = pd.read_csv(
        source / "short_outage/run_01/timeline.csv"
    )

    modes = {
        "buffering": 0,
        "interpolating": 1,
        "extrapolating": 2,
        "holding": 3,
        "direct": 4,
    }

    fig, ax = plt.subplots()

    ax.step(
        timeline["elapsed_s"],
        timeline["render_mode"].map(modes),
        where="post",
        color="#2563EB",
        linewidth=2,
        label="Rendering mode",
    )

    ax.axvspan(
        2, 3,
        color="#DC2626",
        alpha=0.15,
        label="Network outage",
    )

    ax.set_yticks(
        list(modes.values()),
        list(modes.keys()),
    )

    ax.set_xlabel("Elapsed time (seconds)")
    ax.set_ylabel("Rendering state")
    ax.set_title("Rendering Recovery During a One-Second Outage")
    ax.legend()

    fig.tight_layout()

    fig.savefig(
        output / "outage_recovery_timeline.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    fig, ax = plt.subplots()

    for scenario, label, color in (
        ("abrupt", "Abrupt termination", "#DC2626"),
        ("long_outage", "Five-second outage", "#2563EB"),
        ("short_outage", "One-second outage", "#16A34A"),
    ):
        data = pd.read_csv(
            source / scenario / "run_01/timeline.csv"
        )

        ax.step(
            data["elapsed_s"],
            data["server_players"],
            where="post",
            label=label,
            color=color,
            linewidth=2,
        )

    ax.axvline(
        2,
        color="#64748B",
        linestyle="--",
        label="Interruption begins",
    )

    ax.axvline(
        5,
        color="#DC2626",
        linestyle=":",
        label="Expected timeout",
    )

    ax.set_xlabel("Elapsed time (seconds)")
    ax.set_ylabel("Connected players")
    ax.set_title("Server Session Handling During Network Failures")
    ax.set_yticks([0, 1, 2, 3, 4])
    ax.set_ylim(0, 4.5)
    ax.legend()

    fig.tight_layout()

    fig.savefig(
        output / "disconnect_timeline.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    print("[GRAPH] outage_recovery_timeline.png")
    print("[GRAPH] disconnect_timeline.png")
    print("[GRAPHS] Failure graphs completed.")


if __name__ == "__main__":
    main()
