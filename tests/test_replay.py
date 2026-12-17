from game import Game
from config import MATCH_DURATION, TICK_RATE
from protocol import (
    encode_ready,
    encode_snapshot,
    decode_packet,
    PacketType,
)


def create_game():
    game = Game()

    for i in range(1, 5):
        game.add_player(i, f"Player{i}")

    game.update()
    return game


def test_replay():
    game = create_game()
    game.finished = True
    game.players[1].score = 10
    previous_round = game.round_id

    for i in range(1, 5):
        game.mark_ready(i)

    game.update()

    assert game.started
    assert not game.finished
    assert game.round_id == previous_round + 1
    assert game.match_tick == 1
    assert not game.ready_players


def test_replay_waits_for_everyone():
    game = create_game()
    game.finished = True

    for i in range(1, 4):
        game.mark_ready(i)

    game.update()

    assert game.finished


def test_empty_server_resets_match():
    game = create_game()
    game.finished = True

    for i in range(1, 5):
        game.remove_player(i)

    assert not game.finished
    assert not game.started
    assert game.match_tick == 0

    for i in range(1, 5):
        game.add_player(i, f"Player{i}")

    game.update()

    assert game.started
    assert not game.finished


def test_duplicate_ready():
    game = create_game()
    game.finished = True

    game.mark_ready(1)
    game.mark_ready(1)

    assert len(game.ready_players) == 1


def test_ready_during_match_ignored():
    game = create_game()
    game.mark_ready(1)

    assert not game.ready_players


def test_ready_packet():
    packet = decode_packet(encode_ready(1, 2))

    assert packet["type"] == PacketType.READY
    assert packet["player_id"] == 2


def test_authoritative_match_state():
    game = create_game()

    phase, round_id, remaining, ready_count = game.match_state()

    assert phase == 1
    assert round_id == 1
    assert remaining == MATCH_DURATION * TICK_RATE - 1
    assert ready_count == 0


def test_snapshot_match_metadata():
    packet = decode_packet(
        encode_snapshot(
            1, 1, 30, 0, 0, [], (400, 300),
            match_state=(2, 3, 0, 4),
        )
    )

    assert packet["phase"] == 2
    assert packet["round_id"] == 3
    assert packet["remaining_ticks"] == 0
    assert packet["ready_count"] == 4
