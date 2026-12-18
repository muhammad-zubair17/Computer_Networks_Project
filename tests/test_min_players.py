import pytest

from config import MIN_PLAYERS, MATCH_DURATION, TICK_RATE
from game import Game
from server import GameServer


def add_players(game, count):
    for player_id in range(1, count + 1):
        game.add_player(player_id, f"Player{player_id}")


def test_default_minimum_is_four():
    assert MIN_PLAYERS == 4
    assert Game().min_players == 4


@pytest.mark.parametrize("minimum", [2, 3, 4])
def test_waits_below_minimum(minimum):
    game = Game(min_players=minimum)
    add_players(game, minimum - 1)

    game.update()

    assert not game.started
    assert game.match_state()[0] == 0


@pytest.mark.parametrize("minimum", [2, 3, 4])
def test_starts_at_minimum(minimum):
    game = Game(min_players=minimum)
    add_players(game, minimum)

    game.update()

    assert game.started
    assert not game.finished
    assert game.match_state()[0] == 1


@pytest.mark.parametrize("minimum", [2, 3, 4])
def test_replay_at_configured_minimum(minimum):
    game = Game(min_players=minimum)
    add_players(game, minimum)

    game.update()

    for _ in range(MATCH_DURATION * TICK_RATE):
        game.update()

    assert game.finished

    previous_round = game.round_id

    for player_id in game.players:
        game.mark_ready(player_id)

    game.update()
    game.update()

    assert game.started
    assert not game.finished
    assert game.round_id == previous_round + 1


@pytest.mark.parametrize("minimum", [2, 3, 4])
def test_replay_waits_below_minimum(minimum):
    game = Game(min_players=minimum)
    add_players(game, minimum)

    game.update()

    for _ in range(MATCH_DURATION * TICK_RATE):
        game.update()

    assert game.finished

    game.remove_player(minimum)

    for player_id in game.players:
        game.mark_ready(player_id)

    game.update()

    assert game.finished


@pytest.mark.parametrize("minimum", [-1, 0, 1, 5, 12])
def test_invalid_game_minimum(minimum):
    with pytest.raises(ValueError):
        Game(min_players=minimum)


@pytest.mark.parametrize("minimum", [2, 3, 4])
def test_server_passes_minimum_to_game(minimum, tmp_path):
    server = GameServer(
        host="127.0.0.1",
        port=0,
        min_players=minimum,
        max_players=minimum,
        log_path=str(tmp_path / "server.csv"),
    )

    try:
        assert server.min_players == minimum
        assert server.game.min_players == minimum
        assert server.max_players == minimum
    finally:
        server.close()


@pytest.mark.parametrize(
    "minimum,maximum",
    [(2, 1), (3, 2), (4, 3), (1, 8), (5, 8), (4, 256)],
)
def test_invalid_server_configuration(minimum, maximum, tmp_path):
    with pytest.raises(ValueError):
        GameServer(
            host="127.0.0.1",
            port=0,
            min_players=minimum,
            max_players=maximum,
            log_path=str(tmp_path / "server.csv"),
        )
