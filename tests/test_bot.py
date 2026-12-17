import pytest

from bot import Bot

from config import (
    MOVE_UP,
    MOVE_DOWN,
    MOVE_LEFT,
    MOVE_RIGHT,
)


@pytest.fixture
def bot():
    instance = Bot(
        "127.0.0.1",
        5000,
        "TestBot",
        seed=42,
    )

    yield instance

    instance.close()


def test_valid_direction(bot):
    for now in range(100):
        assert 0 <= bot.choose_direction(now) <= 15


def test_direction_persistence(bot):
    first = bot.choose_direction(0)
    second = bot.choose_direction(0.1)

    assert first == second


def test_reproducible_movement(bot):
    other = Bot(
        "127.0.0.1",
        5000,
        "OtherBot",
        seed=42,
    )

    try:
        for now in range(100):
            assert (
                bot.choose_direction(now)
                == other.choose_direction(now)
            )
    finally:
        other.close()


@pytest.mark.parametrize(
    "coin,expected",
    [
        ((200, 100), MOVE_RIGHT),
        ((50, 100), MOVE_LEFT),
        ((100, 50), MOVE_UP),
        ((100, 200), MOVE_DOWN),
        ((200, 200), MOVE_RIGHT | MOVE_DOWN),
        ((100, 100), 0),
    ],
)
def test_coin_strategy(bot, coin, expected):
    bot.strategy = "coin"
    bot.player_id = 1

    bot.players = {
        1: {"id": 1, "x": 100, "y": 100, "score": 0}
    }

    bot.coin = coin

    assert bot.choose_direction(0) == expected


def test_coin_strategy_without_snapshot(bot):
    bot.strategy = "coin"

    assert bot.choose_direction(0) == 0


def test_rendering_mode(bot):
    assert bot.mode == "interpolation"
