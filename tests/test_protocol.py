import pytest

from protocol import (
    HEADER,
    PacketType,
    ProtocolError,
    next_sequence,
    is_newer,
    sequence_gap,
    encode_join,
    encode_welcome,
    encode_input,
    encode_snapshot,
    encode_leave,
    encode_full,
    decode_packet,
)


def test_header_size():
    assert HEADER.size == 5


def test_join():
    packet = decode_packet(encode_join(10, "Zubair"))

    assert packet["type"] == PacketType.JOIN
    assert packet["sequence"] == 10
    assert packet["name"] == "Zubair"


def test_empty_name():
    with pytest.raises(ProtocolError):
        encode_join(0, "")


def test_long_name():
    with pytest.raises(ProtocolError):
        encode_join(0, "A" * 17)


def test_welcome():
    packet = decode_packet(
        encode_welcome(1, 2, 30, 800, 600)
    )

    assert packet["player_id"] == 2
    assert packet["tick_rate"] == 30
    assert packet["width"] == 800
    assert packet["height"] == 600


def test_input():
    records = [(10, 1), (11, 2), (12, 4), (13, 8)]

    packet = decode_packet(
        encode_input(13, 2, 123456, records)
    )

    assert packet["player_id"] == 2
    assert packet["client_time"] == 123456
    assert packet["records"] == records


def test_input_packet_size():
    records = [(1, 1), (2, 2), (3, 4), (4, 8)]

    assert len(encode_input(4, 1, 100, records)) == 23


def test_invalid_input_direction():
    with pytest.raises(ProtocolError):
        encode_input(1, 1, 100, [(1, 255)])


def test_invalid_input_count():
    with pytest.raises(ProtocolError):
        encode_input(1, 1, 100, [])


def test_snapshot():
    players = [
        {"id": 1, "x": 100, "y": 200, "score": 3},
        {"id": 2, "x": 300, "y": 400, "score": 5},
    ]

    packet = decode_packet(
        encode_snapshot(
            1, 2, 30, 10, 1000, players, (400, 300)
        )
    )

    assert packet["snapshot_id"] == 2
    assert packet["server_tick"] == 30
    assert packet["last_input_sequence"] == 10
    assert packet["echoed_client_time"] == 1000
    assert packet["players"] == players
    assert packet["coin"] == (400, 300)


def test_four_player_snapshot_size():
    players = [
        {"id": i, "x": 100, "y": 100, "score": 0}
        for i in range(1, 5)
    ]

    data = encode_snapshot(
        1, 1, 30, 10, 1000, players, (400, 300)
    )

    assert len(data) == 46


def test_leave():
    packet = decode_packet(encode_leave(5, 2))

    assert packet["type"] == PacketType.LEAVE
    assert packet["player_id"] == 2


def test_full():
    packet = decode_packet(encode_full(5))

    assert packet["type"] == PacketType.FULL


def test_invalid_magic():
    with pytest.raises(ProtocolError):
        decode_packet(b"XX" + encode_full(0)[2:])


def test_short_packet():
    with pytest.raises(ProtocolError):
        decode_packet(b"LG")


def test_unknown_packet_type():
    with pytest.raises(ProtocolError):
        decode_packet(b"LG\xff\x00\x00")


def test_truncated_snapshot():
    data = encode_snapshot(
        1, 1, 30, 10, 1000, [], (400, 300)
    )

    with pytest.raises(ProtocolError):
        decode_packet(data[:-1])


def test_unexpected_payload():
    with pytest.raises(ProtocolError):
        decode_packet(encode_full(0) + b"extra")


def test_sequence_increment():
    assert next_sequence(100) == 101


def test_sequence_wraparound():
    assert next_sequence(65535) == 0
    assert is_newer(0, 65535)
    assert not is_newer(65535, 0)


def test_duplicate_sequence():
    assert not is_newer(100, 100)


def test_stale_sequence():
    assert not is_newer(99, 100)


def test_newer_sequence():
    assert is_newer(101, 100)


def test_sequence_gap():
    assert sequence_gap(105, 100) == 4
    assert sequence_gap(101, 100) == 0
    assert sequence_gap(1, 65534) == 2
    assert sequence_gap(99, 100) == 0
