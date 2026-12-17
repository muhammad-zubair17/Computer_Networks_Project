import pytest

from interpolation import SnapshotInterpolator, lerp

from config import (
    PLAYER_SPEED,
    INTERPOLATION_DELAY,
    MAX_EXTRAPOLATION,
    RECOVERY_BLEND_TIME,
)


def snapshot(tick, x, y=200, round_id=1):
    return {
        "server_tick": tick,
        "round_id": round_id,
        "players": [
            {
                "id": 1,
                "x": x,
                "y": y,
                "score": 0,
            }
        ],
    }


def create_engine():
    engine = SnapshotInterpolator()

    engine.add_snapshot(snapshot(0, 100), 0)
    engine.add_snapshot(snapshot(3, 118), 0.1)
    engine.add_snapshot(snapshot(6, 136), 0.2)

    return engine


def test_lerp():
    assert lerp(100, 200, 0.5) == 150


def test_empty_buffer():
    engine = SnapshotInterpolator()

    players, mode = engine.render(0)

    assert players == {}
    assert mode == "buffering"


def test_snapshot_buffer():
    engine = create_engine()

    assert len(engine.snapshots) == 3


def test_duplicate_snapshot():
    engine = create_engine()

    assert not engine.add_snapshot(
        snapshot(6, 150), 0.3
    )


def test_out_of_order_snapshot():
    engine = create_engine()

    assert not engine.add_snapshot(
        snapshot(3, 150), 0.3
    )


def test_interpolation():
    engine = create_engine()

    players, mode = engine.render(0.25)

    assert mode == "interpolating"
    assert players[1]["x"] == pytest.approx(127)


def test_interpolation_delay():
    engine = create_engine()

    players, mode = engine.render(0.2)

    assert players[1]["x"] == pytest.approx(118)


def test_extrapolation():
    engine = create_engine()

    players, mode = engine.render(0.35)

    assert mode == "extrapolating"
    assert players[1]["x"] == pytest.approx(145)


def test_extrapolation_limit():
    engine = create_engine()

    players, mode = engine.render(1.0)

    assert mode == "holding"

    assert players[1]["x"] == pytest.approx(
        136 + PLAYER_SPEED * MAX_EXTRAPOLATION
    )


def test_position_holds_after_limit():
    engine = create_engine()

    first, _ = engine.render(1.0)
    second, _ = engine.render(2.0)

    assert first == second


def test_round_reset():
    engine = create_engine()

    engine.add_snapshot(
        snapshot(100, 300, round_id=2),
        1.0,
    )

    assert len(engine.snapshots) == 1
    assert engine.round_id == 2


def test_recovery_blending():
    engine = create_engine()

    before, _ = engine.render(0.5)

    engine.add_snapshot(snapshot(15, 150), 0.5)

    after, mode = engine.render(0.5)

    assert mode == "interpolating"

    assert after[1]["x"] == pytest.approx(
        before[1]["x"]
    )

    assert engine.recovery_start is not None
    assert len(engine.correction_samples) == 1

    engine.add_snapshot(snapshot(18, 168), 0.6)

    engine.render(
        0.5 + RECOVERY_BLEND_TIME + 0.001
    )

    assert engine.recovery_start is None
