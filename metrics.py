"""Statistical utilities for network experiments."""

import math
import statistics


def percentile(values, percent):
    if not 0 <= percent <= 100:
        raise ValueError("Percentile must be between 0 and 100")

    if not values:
        return 0.0

    ordered = sorted(values)

    index = (len(ordered) - 1) * percent / 100

    lower = math.floor(index)
    upper = math.ceil(index)

    if lower == upper:
        return float(ordered[lower])

    weight = index - lower

    return (
        ordered[lower] * (1 - weight)
        + ordered[upper] * weight
    )


def summarize(values):
    values = list(values)

    return {
        "count": len(values),
        "mean": statistics.mean(values) if values else 0.0,
        "median": statistics.median(values) if values else 0.0,
        "p95": percentile(values, 95),
        "max": max(values) if values else 0.0,
        "stddev": statistics.pstdev(values) if values else 0.0,
    }


def distance(first, second):
    return math.hypot(
        first["x"] - second["x"],
        first["y"] - second["y"],
    )


def bandwidth_kbps(byte_count, duration):
    if duration <= 0:
        return 0.0

    return byte_count * 8 / duration / 1000


def percentage(part, total):
    return part / total * 100 if total > 0 else 0.0


def improvement_percent(baseline, improved):
    if baseline == 0:
        return None

    return (baseline - improved) / baseline * 100


def position_error(rendered, authoritative):
    errors = []

    for player_id, position in rendered.items():
        if player_id in authoritative:
            errors.append(
                distance(
                    position,
                    authoritative[player_id],
                )
            )

    return errors


def interpolate_position(first, second, alpha):
    alpha = max(0.0, min(1.0, alpha))

    return {
        "x": first["x"] + (second["x"] - first["x"]) * alpha,
        "y": first["y"] + (second["y"] - first["y"]) * alpha,
    }
