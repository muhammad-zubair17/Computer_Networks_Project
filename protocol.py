"""Binary UDP protocol shared by the server and clients."""

import struct
from enum import IntEnum

from config import (
    PROTOCOL_MAGIC,
    MAX_NAME_BYTES,
    SEQUENCE_MODULO,
    SEQUENCE_HALF_RANGE,
    INPUT_HISTORY_SIZE,
)


class ProtocolError(ValueError):
    """Raised when a packet is malformed."""


class PacketType(IntEnum):
    JOIN = 1
    WELCOME = 2
    INPUT = 3
    SNAPSHOT = 4
    LEAVE = 5
    FULL = 6
    READY = 7


HEADER = struct.Struct("!2sBH")
WELCOME_BODY = struct.Struct("!BBHH")
INPUT_PREFIX = struct.Struct("!BIB")
INPUT_RECORD = struct.Struct("!HB")
SNAPSHOT_PREFIX = struct.Struct("!HIHIB")
PLAYER_RECORD = struct.Struct("!BHHB")
COIN_RECORD = struct.Struct("!HH")
LEAVE_BODY = struct.Struct("!B")
MATCH_BODY = struct.Struct("!BHHH")


def next_sequence(sequence):
    return (sequence + 1) % SEQUENCE_MODULO


def is_newer(sequence, previous):
    difference = (sequence - previous) % SEQUENCE_MODULO
    return 0 < difference < SEQUENCE_HALF_RANGE


def sequence_gap(sequence, previous):
    if not is_newer(sequence, previous):
        return 0

    return (sequence - previous) % SEQUENCE_MODULO - 1


def encode_header(packet_type, sequence):
    return HEADER.pack(
        PROTOCOL_MAGIC,
        int(packet_type),
        sequence % SEQUENCE_MODULO,
    )


def decode_header(data):
    if len(data) < HEADER.size:
        raise ProtocolError("Packet header is incomplete")

    magic, packet_type, sequence = HEADER.unpack_from(data)

    if magic != PROTOCOL_MAGIC:
        raise ProtocolError("Invalid protocol magic")

    try:
        packet_type = PacketType(packet_type)
    except ValueError as error:
        raise ProtocolError("Unknown packet type") from error

    return packet_type, sequence, data[HEADER.size:]


def encode_join(sequence, name):
    encoded_name = name.encode("utf-8")

    if not 1 <= len(encoded_name) <= MAX_NAME_BYTES:
        raise ProtocolError("Invalid player name length")

    return encode_header(PacketType.JOIN, sequence) + encoded_name


def encode_welcome(sequence, player_id, tick_rate, width, height):
    return (
        encode_header(PacketType.WELCOME, sequence)
        + WELCOME_BODY.pack(player_id, tick_rate, width, height)
    )


def encode_input(sequence, player_id, client_time, records):
    records = list(records)

    if not 1 <= len(records) <= INPUT_HISTORY_SIZE:
        raise ProtocolError("Invalid input record count")

    body = INPUT_PREFIX.pack(
        player_id,
        client_time & 0xFFFFFFFF,
        len(records),
    )

    for input_sequence, direction in records:
        if not 0 <= direction <= 15:
            raise ProtocolError("Invalid movement direction")

        body += INPUT_RECORD.pack(
            input_sequence % SEQUENCE_MODULO,
            direction,
        )

    return encode_header(PacketType.INPUT, sequence) + body


def encode_snapshot(
    sequence,
    snapshot_id,
    server_tick,
    last_input_sequence,
    echoed_client_time,
    players,
    coin,
    match_state=None,
):
    players = list(players)

    body = SNAPSHOT_PREFIX.pack(
        snapshot_id % SEQUENCE_MODULO,
        server_tick & 0xFFFFFFFF,
        last_input_sequence % SEQUENCE_MODULO,
        echoed_client_time & 0xFFFFFFFF,
        len(players),
    )

    for player in players:
        body += PLAYER_RECORD.pack(
            player["id"],
            round(player["x"]),
            round(player["y"]),
            player["score"],
        )

    body += COIN_RECORD.pack(
        round(coin[0]),
        round(coin[1]),
    )

    if match_state is not None:
        body += MATCH_BODY.pack(*match_state)

    return encode_header(PacketType.SNAPSHOT, sequence) + body


def encode_leave(sequence, player_id):
    return (
        encode_header(PacketType.LEAVE, sequence)
        + LEAVE_BODY.pack(player_id)
    )


def encode_ready(sequence, player_id):
    return (
        encode_header(PacketType.READY, sequence)
        + LEAVE_BODY.pack(player_id)
    )


def encode_full(sequence):
    return encode_header(PacketType.FULL, sequence)


def decode_packet(data):
    packet_type, sequence, body = decode_header(data)

    packet = {
        "type": packet_type,
        "sequence": sequence,
    }

    if packet_type == PacketType.JOIN:
        if not 1 <= len(body) <= MAX_NAME_BYTES:
            raise ProtocolError("Invalid JOIN packet length")

        try:
            packet["name"] = body.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ProtocolError("Invalid player name") from error

    elif packet_type == PacketType.WELCOME:
        if len(body) != WELCOME_BODY.size:
            raise ProtocolError("Invalid WELCOME packet length")

        player_id, tick_rate, width, height = WELCOME_BODY.unpack(body)

        packet.update(
            player_id=player_id,
            tick_rate=tick_rate,
            width=width,
            height=height,
        )

    elif packet_type == PacketType.INPUT:
        if len(body) < INPUT_PREFIX.size:
            raise ProtocolError("Incomplete INPUT packet")

        player_id, client_time, count = INPUT_PREFIX.unpack_from(body)

        if not 1 <= count <= INPUT_HISTORY_SIZE:
            raise ProtocolError("Invalid input record count")

        expected_size = INPUT_PREFIX.size + count * INPUT_RECORD.size

        if len(body) != expected_size:
            raise ProtocolError("Invalid INPUT packet length")

        records = []
        offset = INPUT_PREFIX.size

        for _ in range(count):
            input_sequence, direction = INPUT_RECORD.unpack_from(
                body, offset
            )

            if direction > 15:
                raise ProtocolError("Invalid movement direction")

            records.append((input_sequence, direction))
            offset += INPUT_RECORD.size

        packet.update(
            player_id=player_id,
            client_time=client_time,
            records=records,
        )

    elif packet_type == PacketType.SNAPSHOT:
        minimum_size = SNAPSHOT_PREFIX.size + COIN_RECORD.size

        if len(body) < minimum_size:
            raise ProtocolError("Incomplete SNAPSHOT packet")

        (
            snapshot_id,
            server_tick,
            last_input_sequence,
            echoed_client_time,
            count,
        ) = SNAPSHOT_PREFIX.unpack_from(body)

        expected_size = (
            SNAPSHOT_PREFIX.size
            + count * PLAYER_RECORD.size
            + COIN_RECORD.size
        )

        if len(body) not in (
            expected_size,
            expected_size + MATCH_BODY.size,
        ):
            raise ProtocolError("Invalid SNAPSHOT packet length")

        players = []
        offset = SNAPSHOT_PREFIX.size

        for _ in range(count):
            player_id, x, y, score = PLAYER_RECORD.unpack_from(
                body, offset
            )

            players.append({
                "id": player_id,
                "x": x,
                "y": y,
                "score": score,
            })

            offset += PLAYER_RECORD.size

        coin = COIN_RECORD.unpack_from(body, offset)

        if len(body) == expected_size + MATCH_BODY.size:
            phase, round_id, remaining, ready_count = (
                MATCH_BODY.unpack_from(body, expected_size)
            )

            packet.update(
                phase=phase,
                round_id=round_id,
                remaining_ticks=remaining,
                ready_count=ready_count,
            )

        packet.update(
            snapshot_id=snapshot_id,
            server_tick=server_tick,
            last_input_sequence=last_input_sequence,
            echoed_client_time=echoed_client_time,
            players=players,
            coin=coin,
        )

    elif packet_type in (PacketType.LEAVE, PacketType.READY):
        if len(body) != LEAVE_BODY.size:
            raise ProtocolError("Invalid LEAVE packet length")

        packet["player_id"] = LEAVE_BODY.unpack(body)[0]

    elif packet_type == PacketType.FULL:
        if body:
            raise ProtocolError("Invalid FULL packet length")

    return packet
