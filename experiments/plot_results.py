"""Generate experimental graphs for the technical report."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


plt.rcParams.update({
    "figure.figsize": (9, 5),
    "figure.dpi": 150,
    "font.size": 11,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

COLORS = {
    "direct": "#DC2626",
    "interpolation": "#2563EB",
}

LABELS = {
    "direct": "Direct rendering",
    "interpolation": "Interpolation",
}


def save(fig, output, filename):
    fig.tight_layout()

    fig.savefig(
        output / filename,
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    print(f"[GRAPH] {filename}")


def comparison(
    data, output, metric, ylabel, title, filename
):
    if data.empty:
        return

    table = data.pivot_table(
        index="scenario",
        columns="mode",
        values=metric,
        aggfunc="mean",
    )

    colors = [
        COLORS.get(mode, "#64748B")
        for mode in table.columns
    ]

    ax = table.plot(
        kind="bar",
        color=colors,
        width=0.7,
    )

    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=20)

    handles, labels = ax.get_legend_handles_labels()

    ax.legend(
        handles,
        [LABELS.get(label, label) for label in labels],
    )

    save(ax.figure, output, filename)


def line_graph(
    data, output, x, y,
    xlabel, ylabel, title, filename,
    group="mode",
):
    if data.empty:
        return

    fig, ax = plt.subplots()

    for label, subset in data.groupby(group):
        subset = subset.sort_values(x)

        ax.plot(
            subset[x],
            subset[y],
            marker="o",
            linewidth=2,
            label=LABELS.get(label, str(label)),
            color=COLORS.get(label),
        )

    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.legend()

    save(fig, output, filename)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input",
        default="results/analysis/scenario_summary.csv",
    )

    parser.add_argument(
        "--output",
        default="results/graphs",
    )

    args = parser.parse_args()

    data = pd.read_csv(args.input)
    output = Path(args.output)

    output.mkdir(parents=True, exist_ok=True)

    combined = data[
        data["scenario"].str.startswith(
            ("combined", "smoke")
        )
    ]

    delay = data[
        data["scenario"].str.startswith("S2_")
    ]

    loss = data[
        data["scenario"].str.startswith("S3_")
    ]

    load = data[
        data["scenario"].str.startswith("S4_")
    ]

    comparison(
        combined,
        output,
        "correction_px_mean",
        "Mean correction (px)",
        "Correction Magnitude Under Combined Impairment",
        "combined_correction.png",
    )

    comparison(
        combined,
        output,
        "correction_px_p95",
        "P95 correction (px)",
        "95th Percentile Correction Magnitude",
        "combined_correction_p95.png",
    )

    comparison(
        combined,
        output,
        "position_error_px_mean",
        "Mean position error (px)",
        "Authoritative Position Error",
        "combined_position_error.png",
    )

    for jitter in sorted(delay["jitter_ms"].unique()):
        subset = delay[delay["jitter_ms"] == jitter]

        suffix = f"jitter{int(jitter)}"

        line_graph(
            subset, output,
            "delay_ms", "correction_px_mean",
            "One-way delay (ms)",
            "Mean correction (px)",
            f"Correction vs Delay (Jitter: +/-{jitter} ms)",
            f"correction_vs_delay_{suffix}.png",
        )

        line_graph(
            subset, output,
            "delay_ms", "position_error_px_mean",
            "One-way delay (ms)",
            "Mean position error (px)",
            f"Position Error vs Delay (Jitter: +/-{jitter} ms)",
            f"position_error_vs_delay_{suffix}.png",
        )

    line_graph(
        loss, output,
        "loss_pct", "correction_px_mean",
        "Configured packet loss (%)",
        "Mean correction (px)",
        "Correction Magnitude vs Packet Loss",
        "correction_vs_loss.png",
    )

    line_graph(
        loss, output,
        "loss_pct", "position_error_px_mean",
        "Configured packet loss (%)",
        "Mean position error (px)",
        "Position Error vs Packet Loss",
        "position_error_vs_loss.png",
    )

    line_graph(
        loss, output,
        "loss_pct", "stall_pct",
        "Configured packet loss (%)",
        "Stall duration (%)",
        "Rendering Stalls vs Packet Loss",
        "stall_vs_loss.png",
    )

    line_graph(
        load, output,
        "players", "aggregate_kbps",
        "Concurrent players",
        "Aggregate downstream traffic (kbit/s)",
        "Server Bandwidth vs Player Count",
        "bandwidth_vs_players.png",
    )

    line_graph(
        load, output,
        "players", "per_client_kbps",
        "Concurrent players",
        "Downstream traffic per client (kbit/s)",
        "Per-Client Bandwidth vs Player Count",
        "per_client_bandwidth.png",
    )

    line_graph(
        load, output,
        "players", "tick_ms_mean",
        "Concurrent players",
        "Mean simulation tick duration (ms)",
        "Server Tick Duration vs Player Count",
        "tick_duration_vs_players.png",
    )

    line_graph(
        load, output,
        "players", "tick_ms_p95",
        "Concurrent players",
        "P95 simulation tick duration (ms)",
        "P95 Server Tick Duration vs Player Count",
        "tick_p95_vs_players.png",
    )

    print("[GRAPHS] Generation completed.")


if __name__ == "__main__":
    main()
