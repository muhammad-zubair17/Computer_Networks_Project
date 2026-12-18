"""Snapshot interpolation and extrapolation engine."""

import math
import time
from collections import deque

from config import (
    TICK_RATE,
    INTERPOLATION_DELAY,
    MAX_EXTRAPOLATION,
    RECOVERY_BLEND_TIME,
    PLAYER_SPEED,
    PLAYER_RADIUS,
    ARENA_WIDTH,
    ARENA_HEIGHT,
)


def lerp(start, end, alpha):
    return start + (end - start) * alpha


class SnapshotInterpolator:
    def __init__(self, tick_rate=TICK_RATE):
        self.tick_rate = tick_rate
        self.snapshots = deque(maxlen=120)

        self.last_rendered = {}
        self.last_mode = "buffering"

        self.recovery_start = None
        self.recovery_origin = {}

        self.correction_samples = []
        self.round_id = None

    def reset(self):
        self.snapshots.clear()
        self.last_rendered.clear()
        self.last_mode = "buffering"
        self.recovery_start = None
        self.recovery_origin.clear()

    def add_snapshot(self, packet, received_at=None):
        if received_at is None:
            received_at = time.monotonic()

        round_id = packet.get("round_id")

        if round_id != self.round_id:
            self.reset()
            self.round_id = round_id

        tick = packet["server_tick"]

        if self.snapshots:
            if tick <= self.snapshots[-1]["tick"]:
                return False

        self.snapshots.append({
            "tick": tick,
            "received_at": received_at,
            "players": {
                player["id"]: dict(player)
                for player in packet["players"]
            },
        })

        return True

    def interpolate(self, older, newer, target_tick):
        interval = newer["tick"] - older["tick"]

        alpha = (
            (target_tick - older["tick"]) / interval
            if interval > 0 else 0
        )

        alpha = max(0, min(1, alpha))
        result = {}

        for player_id, current in newer["players"].items():
            previous = older["players"].get(player_id)

            player = dict(current)

            if previous is not None:
                player["x"] = lerp(
                    previous["x"], current["x"], alpha
                )

                player["y"] = lerp(
                    previous["y"], current["y"], alpha
                )

            result[player_id] = player

        return result

    def extrapolate(self, target_tick):
        latest = self.snapshots[-1]

        result = {
            player_id: dict(player)
            for player_id, player in latest["players"].items()
        }

        if len(self.snapshots) < 2:
            return result

        previous = self.snapshots[-2]

        interval = (
            latest["tick"] - previous["tick"]
        ) / self.tick_rate

        if interval <= 0:
            return result

        duration = min(
            MAX_EXTRAPOLATION,
            max(
                0,
                (target_tick - latest["tick"]) / self.tick_rate,
            ),
        )

        for player_id, player in result.items():
            old = previous["players"].get(player_id)

            if old is None:
                continue

            vx = (player["x"] - old["x"]) / interval
            vy = (player["y"] - old["y"]) / interval

            speed = math.hypot(vx, vy)

            if speed > PLAYER_SPEED:
                vx *= PLAYER_SPEED / speed
                vy *= PLAYER_SPEED / speed

            player["x"] = max(
                PLAYER_RADIUS,
                min(
                    ARENA_WIDTH - PLAYER_RADIUS,
                    player["x"] + vx * duration,
                ),
            )

            player["y"] = max(
                PLAYER_RADIUS,
                min(
                    ARENA_HEIGHT - PLAYER_RADIUS,
                    player["y"] + vy * duration,
                ),
            )

        return result

    def target_tick(self, now=None):
        if now is None:
            now = time.monotonic()

        if not self.snapshots:
            return 0.0

        latest = self.snapshots[-1]
        oldest = self.snapshots[0]

        elapsed = max(
            0, now - latest["received_at"]
        )

        target = latest["tick"] + (
            elapsed - INTERPOLATION_DELAY
        ) * self.tick_rate

        return max(
            oldest["tick"],
            min(
                target,
                latest["tick"]
                + MAX_EXTRAPOLATION * self.tick_rate,
            ),
        )

    def preview(self, now=None):
        from copy import copy

        clone = copy(self)
        clone.recovery_origin = dict(self.recovery_origin)
        clone.correction_samples = []

        return clone.render(now)

    def render(self, now=None):
        if now is None:
            now = time.monotonic()

        if not self.snapshots:
            return {}, "buffering"

        latest = self.snapshots[-1]

        elapsed = max(0, now - latest["received_at"])

        target_tick = latest["tick"] + (
            elapsed - INTERPOLATION_DELAY
        ) * self.tick_rate

        oldest = self.snapshots[0]

        if target_tick <= oldest["tick"]:
            result = {
                pid: dict(player)
                for pid, player in oldest["players"].items()
            }

            mode = "buffering"

        elif target_tick > latest["tick"]:
            result = self.extrapolate(target_tick)

            ahead = (
                target_tick - latest["tick"]
            ) / self.tick_rate

            mode = (
                "holding"
                if ahead >= MAX_EXTRAPOLATION
                else "extrapolating"
            )

        else:
            result = {}

            for older, newer in zip(
                self.snapshots,
                list(self.snapshots)[1:],
            ):
                if older["tick"] <= target_tick <= newer["tick"]:
                    result = self.interpolate(
                        older, newer, target_tick
                    )
                    break

            mode = "interpolating"

        if (
            self.last_mode in ("extrapolating", "holding")
            and mode == "interpolating"
        ):
            self.recovery_start = now

            self.recovery_origin = {
                pid: dict(player)
                for pid, player in self.last_rendered.items()
            }

            for pid, player in result.items():
                previous = self.recovery_origin.get(pid)

                if previous is not None:
                    correction = math.hypot(
                        player["x"] - previous["x"],
                        player["y"] - previous["y"],
                    )

                    self.correction_samples.append(correction)

        if self.recovery_start is not None:
            alpha = min(
                1,
                max(
                    0,
                    (now - self.recovery_start)
                    / RECOVERY_BLEND_TIME,
                ),
            )

            for pid, player in result.items():
                origin = self.recovery_origin.get(pid)

                if origin is not None:
                    player["x"] = lerp(
                        origin["x"], player["x"], alpha
                    )

                    player["y"] = lerp(
                        origin["y"], player["y"], alpha
                    )

            if alpha >= 1:
                self.recovery_start = None
                self.recovery_origin.clear()

        self.last_rendered = {
            pid: dict(player)
            for pid, player in result.items()
        }

        self.last_mode = mode

        return result, mode
