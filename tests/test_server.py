import socket
import pytest

from server import GameServer

from config import (
    MOVE_RIGHT,
    MOVE_LEFT,
    DISCONNECT_TIMEOUT,
)

from protocol import (
    PacketType,
    encode_join,
    encode_input,
    encode_leave,
    decode_packet,
)


@pytest.fixture
def server(tmp_path):
    server = GameServer(
        host="127.0.0.1",
        port=0,
        max_players=8,
        log_path=tmp_path / "metrics.csv",
    )

    yield server

    server.close()


def join(server, port=6001, name="Player"):
    address = ("127.0.0.1", port)

    server.handle_packet(
        encode_join(0, name),
        address,
        now=100,
    )

    return address


def test_join(server):
    address = join(server)

    assert address in server.sessions
    assert len(server.game.players) == 1


def test_duplicate_join(server):
    address = join(server)
    player_id = server.sessions[address].player_id

    join(server)

    assert len(server.sessions) == 1
    assert server.sessions[address].player_id == player_id


def test_four_clients(server):
    for port in range(6001, 6005):
        join(server, port)

    assert len(server.sessions) == 4
    assert len(server.game.players) == 4


def test_server_capacity(server):
    for port in range(6001, 6010):
        join(server, port)

    assert len(server.sessions) == 8


def test_valid_input(server):
    address = join(server)
    session = server.sessions[address]

    server.handle_packet(
        encode_input(
            1,
            session.player_id,
            1000,
            [(1, MOVE_RIGHT)],
        ),
        address,
        now=101,
    )

    player = server.game.players[session.player_id]

    assert player.direction == MOVE_RIGHT
    assert session.last_input_sequence == 1
    assert session.client_time == 1000


def test_duplicate_input(server):
    address = join(server)
    session = server.sessions[address]

    server.handle_packet(
        encode_input(
            1, session.player_id, 1000,
            [(1, MOVE_RIGHT)],
        ),
        address,
    )

    server.handle_packet(
        encode_input(
            2, session.player_id, 1001,
            [(1, MOVE_LEFT)],
        ),
        address,
    )

    assert session.ignored_inputs == 1
    assert (
        server.game.players[session.player_id].direction
        == MOVE_RIGHT
    )


def test_stale_input(server):
    address = join(server)
    session = server.sessions[address]

    for sequence, direction in [
        (10, MOVE_RIGHT),
        (9, MOVE_LEFT),
    ]:
        server.handle_packet(
            encode_input(
                sequence,
                session.player_id,
                1000,
                [(sequence, direction)],
            ),
            address,
        )

    assert session.last_input_sequence == 10
    assert (
        server.game.players[session.player_id].direction
        == MOVE_RIGHT
    )


def test_redundant_inputs(server):
    address = join(server)
    session = server.sessions[address]

    server.handle_packet(
        encode_input(
            4,
            session.player_id,
            1000,
            [(1, 0), (2, 0), (3, 0), (4, MOVE_RIGHT)],
        ),
        address,
    )

    assert session.last_input_sequence == 4
    assert session.input_gaps == 0


def test_input_gap(server):
    address = join(server)
    session = server.sessions[address]

    for sequence in [1, 5]:
        server.handle_packet(
            encode_input(
                sequence,
                session.player_id,
                1000,
                [(sequence, MOVE_RIGHT)],
            ),
            address,
        )

    assert session.input_gaps == 3


def test_wrong_player_id(server):
    address = join(server)

    server.handle_packet(
        encode_input(1, 99, 1000, [(1, MOVE_RIGHT)]),
        address,
    )

    assert server.invalid_packets == 1


def test_malformed_packet(server):
    server.handle_packet(
        b"invalid",
        ("127.0.0.1", 6001),
    )

    assert server.invalid_packets == 1


def test_clean_leave(server):
    address = join(server)
    player_id = server.sessions[address].player_id

    server.handle_packet(
        encode_leave(1, player_id),
        address,
    )

    assert address not in server.sessions
    assert player_id not in server.game.players


def test_disconnect_timeout(server):
    address = join(server)

    server.check_disconnects(
        100 + DISCONNECT_TIMEOUT + 0.1
    )

    assert address not in server.sessions


def test_active_client_not_removed(server):
    address = join(server)

    server.check_disconnects(
        100 + DISCONNECT_TIMEOUT - 0.1
    )

    assert address in server.sessions


def test_real_udp_communication(server):
    with socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM,
    ) as client:
        client.settimeout(2)

        client.sendto(
            encode_join(0, "UDPTest"),
            server.address,
        )

        server.receive_packets()

        data, _ = client.recvfrom(4096)
        welcome = decode_packet(data)

        assert welcome["type"] == PacketType.WELCOME

        server.broadcast_snapshot()

        data, _ = client.recvfrom(4096)
        snapshot = decode_packet(data)

        assert snapshot["type"] == PacketType.SNAPSHOT
        assert len(snapshot["players"]) == 1

        assert (
            snapshot["players"][0]["id"]
            == welcome["player_id"]
        )
