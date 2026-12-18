"""Client-side experimental telemetry."""

import csv
from pathlib import Path

from metrics import distance


class ClientTelemetry:
    def __init__(self, filename):
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)

        self.file = path.open(
            "w", newline="", encoding="utf-8"
        )

        self.writer = csv.writer(self.file)

        self.writer.writerow([
            "timestamp",
            "event",
            "client_id",
            "player_id",
            "round_id",
            "phase",
            "mode",
            "render_mode",
            "server_tick",
            "target_tick",
            "snapshot_id",
            "x",
            "y",
            "correction_px",
            "rtt_ms",
            "snapshot_gap_pct",
            "arrival_interval_ms",
            "frame_interval_ms",
            "stall_ms",
            "ignored_snapshots",
        ])

        self.last_frame = None
        self.last_arrival = None

    def record(
        self,
        client,
        now,
        event,
        players,
        target_tick,
        render_mode,
        corrections=None,
        arrival_interval="",
        frame_interval="",
        stall_ms="",
    ):
        corrections = corrections or {}

        for player_id, player in players.items():
            self.writer.writerow([
                round(now, 6),
                event,
                client.player_id,
                player_id,
                client.round_id,
                client.phase,
                client.mode,
                render_mode,
                client.server_tick,
                round(target_tick, 6),
                client.last_snapshot,
                round(player["x"], 6),
                round(player["y"], 6),
                corrections.get(player_id, ""),
                client.rtt,
                round(client.packet_loss(), 6),
                arrival_interval,
                frame_interval,
                stall_ms,
                client.ignored_snapshots,
            ])

    def snapshot(
        self, client, now, before, after,
        target_tick, render_mode
    ):
        interval = (
            (now - self.last_arrival) * 1000
            if self.last_arrival is not None else ""
        )

        self.last_arrival = now

        corrections = {
            player_id: distance(before[player_id], player)
            for player_id, player in after.items()
            if player_id in before
        }

        self.record(
            client,
            now,
            "snapshot",
            after,
            target_tick,
            render_mode,
            corrections=corrections,
            arrival_interval=interval,
        )

    def frame(
        self, client, now, players,
        target_tick, render_mode
    ):
        interval = (
            (now - self.last_frame) * 1000
            if self.last_frame is not None else 0
        )

        self.last_frame = now

        stalled = (
            render_mode == "holding"
            or (
                client.mode == "direct"
                and now - client.last_received >= 0.250
            )
        )

        self.record(
            client,
            now,
            "frame",
            players,
            target_tick,
            render_mode,
            frame_interval=interval,
            stall_ms=interval if stalled else 0,
        )

    def close(self):
        if not self.file.closed:
            self.file.flush()
            self.file.close()
