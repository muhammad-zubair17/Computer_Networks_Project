import socket
import pytest

from proxy import (
    NetworkImpairment,
    NetworkStats,
    UDPProxy,
)


def test_zero_delay():
    impairment = NetworkImpairment()
    assert impairment.get_delay() == 0


def test_fixed_delay():
    impairment = NetworkImpairment(delay_ms=100)
    assert impairment.get_delay() == pytest.approx(0.1)


def test_jitter_bounds():
    impairment = NetworkImpairment(
        delay_ms=100,
        jitter_ms=20,
        seed=42,
    )

    for _ in range(1000):
        assert 0.08 <= impairment.get_delay() <= 0.12


def test_negative_delay_prevented():
    impairment = NetworkImpairment(
        delay_ms=0,
        jitter_ms=100,
        seed=42,
    )

    for _ in range(100):
        assert impairment.get_delay() >= 0


def test_zero_loss():
    impairment = NetworkImpairment(loss=0)

    assert not any(
        impairment.should_drop()
        for _ in range(100)
    )


def test_total_loss():
    impairment = NetworkImpairment(loss=100)

    assert all(
        impairment.should_drop()
        for _ in range(100)
    )


def test_statistical_loss():
    impairment = NetworkImpairment(
        loss=10,
        seed=42,
    )

    dropped = sum(
        impairment.should_drop()
        for _ in range(10000)
    )

    assert 0.08 <= dropped / 10000 <= 0.12


def test_reproducible_seed():
    first = NetworkImpairment(
        delay_ms=100,
        jitter_ms=20,
        loss=10,
        seed=42,
    )

    second = NetworkImpairment(
        delay_ms=100,
        jitter_ms=20,
        loss=10,
        seed=42,
    )

    for _ in range(100):
        assert first.should_drop() == second.should_drop()
        assert first.get_delay() == second.get_delay()


@pytest.mark.parametrize(
    "settings",
    [
        {"delay_ms": -1},
        {"jitter_ms": -1},
        {"loss": -1},
        {"loss": 101},
    ],
)
def test_invalid_configuration(settings):
    with pytest.raises(ValueError):
        NetworkImpairment(**settings)


@pytest.fixture
def proxy():
    instance = UDPProxy(
        listen_host="127.0.0.1",
        listen_port=0,
    )

    yield instance

    instance.close()


def test_unique_client_sockets(proxy):
    first = proxy.get_client_socket(
        ("127.0.0.1", 6001)
    )

    second = proxy.get_client_socket(
        ("127.0.0.1", 6002)
    )

    assert first.getsockname() != second.getsockname()


def test_existing_client_socket_reused(proxy):
    address = ("127.0.0.1", 6001)

    assert (
        proxy.get_client_socket(address)
        is proxy.get_client_socket(address)
    )


def test_packet_forwarding(proxy):
    stats = NetworkStats()

    with socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM,
    ) as receiver:
        receiver.bind(("127.0.0.1", 0))
        receiver.settimeout(1)

        proxy.schedule(
            b"test",
            proxy.listener,
            receiver.getsockname(),
            stats,
        )

        proxy.flush_queue()

        data, _ = receiver.recvfrom(1024)

        assert data == b"test"
        assert stats.received == 1
        assert stats.forwarded == 1


def test_dropped_packet(proxy):
    proxy.impairment.loss = 100

    stats = NetworkStats()

    proxy.schedule(
        b"test",
        proxy.listener,
        ("127.0.0.1", 6001),
        stats,
    )

    assert stats.received == 1
    assert stats.dropped == 1
    assert stats.forwarded == 0
    assert not proxy.queue


def test_bidirectional_forwarding(proxy):
    with socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM,
    ) as server, socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM,
    ) as client:

        server.bind(("127.0.0.1", 0))
        server.settimeout(1)

        client.bind(("127.0.0.1", 0))
        client.settimeout(1)

        proxy.server_address = server.getsockname()

        client.sendto(b"request", proxy.address)

        proxy.receive_client()
        proxy.flush_queue()

        data, address = server.recvfrom(1024)
        assert data == b"request"

        server.sendto(b"response", address)

        proxy.receive_server(
            proxy.clients[client.getsockname()],
            client.getsockname(),
        )

        proxy.flush_queue()

        data, _ = client.recvfrom(1024)
        assert data == b"response"

        assert proxy.upstream.forwarded == 1
        assert proxy.downstream.forwarded == 1
