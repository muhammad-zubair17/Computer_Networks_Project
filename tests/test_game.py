import math
import pytest

from game import Game
from config import (
    ARENA_WIDTH,
    ARENA_HEIGHT,
    PLAYER_RADIUS,
    PLAYER_SPEED,
    TICK_RATE,
    MATCH_DURATION,
    MOVE_UP,
    MOVE_RIGHT,
)


@pytest.fixture
def game():
    game = Game()

    for player_id in range(1, 5):
        game.add_player(player_id, f"Player{player_id}")

    return game


def test_add_player():
    game = Game()
    player = game.add_player(1, "Player1")

    assert player.id == 1
    assert player.name == "Player1"
    assert player.score == 0
    assert len(game.players) == 1


def test_duplicate_player(game):
    game.add_player(1, "Duplicate")
    assert len(game.players) == 4


def test_remove_player(game):
    game.remove_player(1)
    assert 1 not in game.players


def test_four_players(game):
    assert len(game.players) == 4


def test_spawn_boundaries(game):
    for player in game.players.values():
        assert PLAYER_RADIUS <= player.x <= ARENA_WIDTH - PLAYER_RADIUS
        assert PLAYER_RADIUS <= player.y <= ARENA_HEIGHT - PLAYER_RADIUS


def test_horizontal_movement(game):
    player = game.players[1]
    player.x = 400
    player.y = 300

    game.set_direction(1, MOVE_RIGHT)
    game.update()

    assert player.x == pytest.approx(
        400 + PLAYER_SPEED / TICK_RATE
    )
    assert player.y == 300


def test_diagonal_speed(game):
    player = game.players[1]
    player.x = 400
    player.y = 300

    game.set_direction(1, MOVE_UP | MOVE_RIGHT)
    game.update()

    distance = math.hypot(
        player.x - 400,
        player.y - 300,
    )

    assert distance == pytest.approx(
        PLAYER_SPEED / TICK_RATE
    )


def test_wall_collision(game):
    player = game.players[1]
    player.x = ARENA_WIDTH - PLAYER_RADIUS
    player.y = 300

    game.set_direction(1, MOVE_RIGHT)
    game.update()

    assert player.x == ARENA_WIDTH - PLAYER_RADIUS


def test_invalid_direction(game):
    assert not game.set_direction(1, 255)
    assert game.players[1].direction == 0


def test_unknown_player(game):
    assert not game.set_direction(99, MOVE_RIGHT)


def test_coin_collection(game):
    player = game.players[1]
    player.x = 400
    player.y = 300
    game.coin = (400, 300)

    game.update()

    assert player.score == 1


def test_snapshot_state(game):
    players = game.get_players()

    assert len(players) == 4
    assert set(players[0]) == {"id", "x", "y", "score"}


def test_wait_for_four_players():
    game = Game()
    game.add_player(1, "Player1")
    game.update()

    assert not game.started
    assert game.match_tick == 0


def test_match_duration(game):
    for _ in range(MATCH_DURATION * TICK_RATE):
        game.update()

    assert game.finished
    assert game.remaining_time() == 0


def test_finished_match_stops_movement(game):
    game.finished = True
    player = game.players[1]
    original_x = player.x

    game.set_direction(1, MOVE_RIGHT)
    game.update()

    assert player.x == original_x


def test_winner(game):
    game.players[2].score = 10
    assert game.get_winners() == [2]


def test_tied_winners(game):
    game.players[1].score = 10
    game.players[2].score = 10

    assert game.get_winners() == [1, 2]
